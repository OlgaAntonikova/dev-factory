---
name: build-loop
description: The test-first implementation cycle for executing a phase of a specced project - how to turn spec sections and gate criteria into tests, implement against them, and close a phase. Use this skill whenever implementing features from a written spec or plan, executing a project phase, when the user says "start the phase", "implement from the spec", "begin implementation", or whenever writing production code in a repo that has PLAN.md / spec documents. Also use it to decide what kinds of tests a given piece of code needs.
---

# Build Loop

The unit of work is a **phase** (from the spec). The unit of iteration is a **task** within a phase. Both follow the same shape: red → green → verify → record.

## Phase opening

1. Read the phase's **Gate** criteria first — the gate defines done; work backwards from it.
2. Read the referenced spec sections fully. If the spec says "implement §6 verbatim", the spec text is the test oracle.
3. Post a short plan: files to create/modify, order, open questions. Wait for go-ahead if the protocol requires it.
4. **Environment gate — before any code.** Project dependencies are yours to install (`RULE-INSTALLS`, `RULE-DEPENDENCIES`): into the project's own environment, through its one declared package manager, with the exact version pinned in the declared dependency file in the same change, and listed in the pull request ("package + version + why"). Anything machine-level - a system program, SDK, toolchain, workload, template or global tool - is the owner's: the first output is a checklist (program + exact version + install command), and you wait for confirmation. Before adding an explicit reference to a package that already arrives transitively, discover the transitive version (`dotnet list package --include-transitive` or the ecosystem's equivalent) and pin exactly that version — never force a newer major over a transitive dependency.

## Per-task cycle

### 0. Rules — read the code rules the task touches, before anything else

The plugin's catalogue of code rules (`${CLAUDE_PLUGIN_ROOT}/rules/`) is what the reviewer will
hold the code to. Read the relevant part of it before writing a test, not after a `BLOCK`.

1. Name the categories the task touches. It touches `SEC` if it handles input from outside the
   process, decides who may do what, authenticates, stores or sends secrets or personal data,
   builds a query or a command, touches files by a given name, calls out to a URL, or adds a
   dependency. It touches `REL` if it calls across a process boundary, catches errors, holds a
   resource, retries, writes more than once per operation, shares state, or loops over data
   that grows. It touches `OPS` if it logs or fails - which is almost always.
2. Print those categories and read every rule whose `Applies` line holds for the task:
   `python3 ${CLAUDE_PLUGIN_ROOT}/tools/rules_catalog.py --category SEC REL OPS` (or
   `--list` first, then `--id` for the ones that apply).
3. Each applicable rule shapes the tests in step 1 (see "Security has tests of its own" below)
   and the code in step 2. A rule you decide does not apply when its `Applies` line suggests it
   might is a decision: one line in `DECISIONS.md` with the rule's id and why.

The rules are cited by identifier - in a test name, a code comment, a decision - and never
paraphrased into the spec or the code: a paraphrase does not change when the rule does.

### 1. Red — derive tests from the spec, before implementation

- **Spec matrices become `[Theory]`/parameterized tests, row by row.** If the spec contains a table of input → expected verdict, every row is a test case with inline data. Add the standard edge rows the spec authors always forget: empty input, whitespace-only, oversized input, mixed encodings/scripts.
- **Test-first is mandatory only for the named hard classes** (the spec names them). For those, target branch coverage explicitly. For everything else, tests accompany the code but need not precede it.
- **Every validator gets a negative test**: prove the check *rejects* a deliberately broken input. A validate step that has never failed is not known to work.
- **Every guard is mutation-proven** (`RULE-MUTATION-PROOF`) with `python3 ${CLAUDE_PLUGIN_ROOT}/tools/mutate.py --root <repo> --file <path> --find <line> --replace <broken line> -- <the tests that guard it>`. One `--find`/`--replace` pair per mutant; the tool restores the file's bytes and verifies them by hash, stamps the mutant and the restored file so timestamp-driven builds (make, MSBuild, bytecode caches) rebuild each; if a restore ever fails it stops and prints where the original copy is. Quote its `KILLED` lines in the pull request; a `SURVIVED` mutant means the test does not observe what it is named for.

### 2. Green — implement the minimum that passes

- Respect the spec's architectural bans (no forbidden packages — including transitively; no banned patterns). If tempted to add a dependency, re-read the contract first.
- **Log as you write, not afterwards** (`RULE-LOGGING`; the `OPS-LOG-*` rules). The logger and its redaction exist from Phase 0 - a feature is never built on an application that cannot yet report its own failures.
- **Write to the rules read in step 0.** A violation of a `Critical` or `High` rule is a `BLOCK` at review; finding it yourself now is cheaper than finding it there.
- Any decision the spec does not cover: make it, record it in `DECISIONS.md`, move on. Any *domain fact* the spec does not state: do not invent it — mark `TODO(expert)` and add to `NEEDS_REVIEW.md`.

### 3. Verify — the test taxonomy

Choose by layer; a class typically needs one or two of these, not all:

| Layer | Test kind | Bar |
|---|---|---|
| Value objects / parsers | Exhaustive unit tests | All enum branches; the type everything depends on is tested first |
| Pure algorithms | Property-based + golden-file | Invariants as properties ("stability never decreases on Good"); one pinned snapshot sequence for regression |
| Converters / round-trips | Property-based round-trip over the *full* dataset | `decode(encode(x)) == x` for every record, not a sample |
| Persistence / external systems | Integration on the **real** system (Testcontainers or equivalent), migrations applied, fixture seeded | **No mocks of the real system anywhere** |
| UI components (only if the spec includes UI in the automated-test boundary) | Component tests (bUnit, Avalonia.Headless, or equivalent) for the 1–2 interaction-critical components | Re-render correctness, not pixel perfection |
| Performance-critical paths | Benchmarks **as gates** | Explicit numbers from the spec: "zero allocations on the happy path", "< 1 µs" |

**Logging has tests of its own, whatever the stack** (`RULE-LOGGING`):

- **Redaction** — feed the logger a record carrying each secret on the spec's redaction list, and assert none of them comes out. This is a negative test in the `RULE-NEGATIVE-TEST` sense, and it is mutation-proven like any guard: disable the filter and watch the test fail.
- **Failure paths** — for each kind of handled failure (invalid input, external call down, unhandled exception reaching the top-level handler), one test triggers it and asserts the record `OPS-LOG-2` requires: `ERROR` with the operation name and the stack trace, or `WARNING` where the code recovered from an expected condition (a retry that succeeded, a fallback that served the request). A failure path whose log line nobody has seen is not known to log.
- **Startup** — one test asserts the startup record carries the version and the effective configuration, and contains no secret.

**Security has tests of its own, wherever the rule applies.** Each is a negative test in the
`RULE-NEGATIVE-TEST` sense - it proves the code refuses - and is named for the rule it guards:

- **`SEC-AUTHZ-1`** — for every operation on a resource identified by the caller: a second user
  asks for the first user's resource and is refused, for reading as well as writing.
- **`SEC-AUTHZ-2`** — a new entry point called without credentials is refused.
- **`SEC-AUTHN-2`** — a token that is expired, unsigned, signed with another key, or issued for
  another audience is refused, each as its own case.
- **`SEC-INJ-1`, `SEC-INJ-2`** — a value carrying the target's metacharacters (a quote for SQL, a
  `;` for a shell, `<script>` for HTML) is stored or rendered as data and changes nothing else.
- **`SEC-PATH-1`** — a name containing `..` or an absolute path is refused.
- **`SEC-INPUT-1`** — the boundary rows the spec authors forget: empty, oversized, negative,
  wrong type.

**The spec's testing boundary overrides this table.** If the spec excludes a layer from automated testing ("UI is not auto-tested"), do not invent tests for it, and skip rows whose subject does not exist in the project (no database → no persistence row). Concentrate effort where the spec names the hard classes.

Determinism rule for any tooling you build along the way: pinned model/tool versions, sorted output, idempotent re-runs, transactional imports. A pipeline that produces different bytes on re-run is broken even if each run is individually correct.

### 4. Record

**Every task is a work branch and a pull request** (`RULE-GIT`, "The branch model" in `CONTRACT.md`):

1. Start from a fresh `dev`: `git switch dev && git pull`, then `git switch -c feature/<n>-<slug>` (or `fix/`, `chore/`, `docs/`, `refactor/`, `test/`, `ci/`). One task per branch; a phase is several of them.
2. One logical change per commit, Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`, `ci:`). Every commit is preceded by the clean-context review and its `review_gate` stamp (`RULE-REVIEW`).
3. Local CI parity before every push: build → test → format/lint verify. If CI runs it, you run it locally first.
4. `git push -u origin <branch>`, then `gh pr create --base dev` with a body that states what changed, how it was verified (commands and their results), the `INV-n` / `PHASE-n` it serves, any dependency added ("package + version + why"), and the reviewer's verdict.
5. `gh pr checks --watch`. Red: read the failing run (`gh run view --log-failed`), fix on the same branch, push again. Never merge around a red check.
6. Green and `APPROVE`: `gh pr merge --squash --delete-branch`, then switch back to `dev` and pull. The guard refuses a merge into anything but `dev`, or with any check red, pending or missing.
7. `main`/`master` is never touched. The release pull request from `dev` is the owner's.

Steps 4 to 6 are one command once the reviewed commit is made: `python3 ${CLAUDE_PLUGIN_ROOT}/tools/ship.py --root <repo> --title <title> --body-file <file>` (`--no-merge` stops at green). It shows every command to the guard before running it (pass `--anchor <dir>` when the session is anchored outside the repository, so the guard applies that directory's rules too), merges only the commit it pushed (`--match-head-commit`), reopens a pull request whose CI never started, and stops on red without merging; after a fix, commit and run it again - the open pull request is reused. Step 3 (local CI parity) and the commit itself stay yours.

## Phase closing (gate protocol)

1. Run the gate criteria literally — including the physical-device / real-environment steps if the gate names them.
2. Post: summary + `git diff --stat` + **what is now demonstrable** + open questions + `DECISIONS.md` delta.
3. STOP and wait for confirmation. Never chain into the next phase.
4. On an environment blocker at any point: stop and report. **Never change the architecture to route around a broken environment.**

## Smells that mean the loop is broken

- A test written after the implementation for one of the named hard classes.
- A validator with no failing-input test.
- An integration test mocking the database.
- A benchmark that prints numbers but gates nothing.
- A `catch`/`except` that neither logs nor re-raises, or a failure that is only visible to the user.
- A `print` or `console.log` where the logger belongs.
- A handler that loads a resource by a caller-supplied id, with no test that another user is refused.
- Code written before its task's categories were named and their rules read.
- `DECISIONS.md` empty after a phase that involved any ambiguity.
