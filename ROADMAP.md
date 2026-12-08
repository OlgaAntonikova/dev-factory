# Roadmap

## v1.0 — the process, portable

| # | Piece | State |
|---|---|---|
| 1 | `CONTRACT.md` + rule identifiers | done |
| 2 | `.dev-factory.json` + stack-independent hooks | done — every guard proven by mutation |
| 3 | `spec-doctor` | done |
| 4 | Migrate the original project onto the contract | done — spec-doctor green, reviewed to APPROVE after one BLOCK |
| 5 | Move the skills and agents in | done — three skills, three agents, all stack-independent |
| 6 | `mutate.py` and `ship.py` | done — the plugin's own guards mutation-proven with `mutate.py` |
| 7 | Slash commands - `init`, `spec`, `phase`, `review`, `ship`, `gate`, `doctor` | done - every plugin path (`${CLAUDE_PLUGIN_ROOT}/...`), agent, skill, command and script flag they name is checked by `tests/test_commands.py`; cited section names are not |

215 tests at the close of v1.0. Step 4 was not optional, and it earned its cost: the review of that
migration found five defects, three of which are recorded below because they change what the
plugin should do.

**Where the next mistakes get found.** On new applications: the plugin is exercised on each new
project, and what they break is what gets fixed.

---

## Lessons learned from the first migration

Three things the migration taught, at the cost of one BLOCK verdict. They are here rather than
in a commit message because each one changes what the plugin should do.

**A scan that reports completeness must say what it could not see.** The migration's own scan
matched `\brule \d\b` — case-sensitively, and in English. It therefore never saw `Rule 5` at
the start of a sentence, nor twenty-four rule citations in a part of the specification written
in another language, ten of which were live normative text. The decision record then stated a count and the
word "all". Both were wrong. Search case-insensitively, in every language the document uses, and
report the pattern alongside the number.

**`spec-doctor` cannot check prose, and should not pretend to.** It resolves dangling
*identifiers*: `D-999` cited and defined nowhere. It is blind to "the eight rules" after a split,
and to "forty-nine citations" after a miscount. That is a structural limit, not a gap to fill —
a checker that tried to validate claims in prose would be guessing. The answer is that
`RULE-REVIEW` is core: this class is caught by a reviewer or not at all.

**An instruction file that summarises the spec goes stale silently.** The reviewer agent opened
with "§2 (the eight rules)" and stayed true for nine phases. The migration made it false, and
nothing failed — a reviewer would simply have read the spec through a wrong map. The plugin's
agents now state no counts and quote no rules: they point at the spec and tell the reader to
count for themselves.

---

## v1.1 — the project grid

A persistent index of the repository, so that answering "where does X live" costs a lookup
instead of a sweep, and a review reads the three files that matter rather than the forty that
might.

### What it is

| Layer | Built by | Cost |
|---|---|---|
| Files, symbols, imports, **content hashes** | script, deterministic | ~free |
| One line of "what this file is for" | the model, only for files with no entry or a changed hash | amortised |
| Where every `RULE-*`, `INV-n`, `L-n`, `D-nnn` is defined and referenced | the same scan `spec-doctor` already needs | free |

If the model read every file to build the index, the first build would cost exactly what the
index is meant to save. The split above is what makes it economical.

### The two rules it cannot break

**An index is a cache of the code, and a stale cache is a lie about the code.** A reviewer
working from a lie approves broken things confidently. So every entry carries the hash of the
file it describes, and a consumer verifies the hash before trusting the entry. Staleness
becomes impossible to consume silently rather than merely unlikely.

**The grid is for navigation, never for judgment.** Finding *where* to look: the grid. Deciding
*whether the code is right*: the actual lines.

Not one real defect in the original project was visible at the level of "class X has method
Y" — not the test whose input never reached the branch it was named for, not a value drawn from
a constant while every caller used a different one, not the keyboard shortcut sitting
unreachable behind an earlier switch case. A review conducted over summaries finds only the defects a summary can express.

### When

After step 4, not before. The grid changes *how* review works, and changing the review at the
same time as migrating the project the review is being tested on puts two unknowns in one
equation.

`spec-doctor` (step 3) needs a full-repository scan anyway. That scanner is written to be the
grid's scanner too, so that it is not rewritten in two months.

### The condition it ships under

The entire justification is cost. So it is **measured, not assumed**: the token cost of one
review of the same diff, before the grid and after. Adding machinery on faith is the same
mistake as shipping a guard nobody has watched fail.

If the measurement does not show a saving, the grid does not ship.

---

## Code audit - the rules before the code, the checks after it

Everything above governs *how* a project is built: branches, reviews, gates. None of it says
what the code itself must not do - build a query by concatenation, trust a token it has not
verified, call a service with no timeout. The reviewer caught such things when it happened to
look. This milestone gives the code a rule catalogue of its own, read by the writer before the
code exists and by the reviewer and an audit after.

It was first planned as a separate plugin. It is built here instead: a separate auditor would
have duplicated the reviewer, the verifier, the declared build and test commands, the gates and
`mutate.py`, and added a versioned contract between two plugins to keep in step. The price is
that the audit must also run on a repository with no contract at all - old or foreign code -
read-only and with no build unless asked.

| # | Piece | State |
|---|---|---|
| 1 | The rule catalogue, read before code is written | done - `rules/` (`SEC`, `REL`, `OPS`), `tools/rules_catalog.py`, step 0 of `build-loop`, the threat model in `spec-writing`, item 7b of `review-checklist` |
| 2 | Mechanical checks | planned - a `checks` section in `.dev-factory.json` (lint, format, typecheck, coverage, vulnerable dependencies, secrets, static analysis), stack profiles as templates for `init`, `tools/run_checks.py`, the findings schema |
| 3 | The audit command and its first agent | planned - `/dev-factory:audit` (`--diff`, `--full`, `--category`, `--no-build`), a `security` agent, the verifier re-checking findings, a report, a first golden set of planted defects |
| 4 | Gates | planned - a core rule that every pull request passes the audit of its diff; `ship.py` and `/dev-factory:gate` check the findings against the head commit |
| 5 | The other categories | planned - `reliability`, `tests`, `ops` agents; `DES` rules; the full golden set |

Steps 1 and 2 come before v1.2: its CI step reuses the checks of step 2 rather than writing a
second secret scan.

**Decisions taken with the plan:**

- **Identifiers** are `<CATEGORY>-<TOPIC>-<n>` (`SEC-INJ-1`). Standards go in the rule's `Source`,
  because one rule maps to several CWEs and some rules map to none.
- **Severity is fixed by the rule.** A finding may be downgraded with a reason, never upgraded;
  a category's verdict follows from the severities by rule, not by judgement.
- **Targets, provisional until measured** on the golden set in step 3: recall of at least 90%
  for `SEC` and 70% for the other categories, false positives at most 15%, and every defect
  planted for a tool caught by that tool. A target is relaxed only with the measurement that
  justifies it recorded beside it.
- **An unchecked category is not a pass.** Where a security check could not run - a missing
  scanner, no network, an unconfirmed `High` finding - shipping stops until the owner accepts
  the risk for that commit. An unchecked category of another kind does not stop shipping, but is
  listed in the pull request.
- **A recovered failure is a `WARNING`.** `RULE-LOGGING` used to require `ERROR` for every
  caught failure. `OPS-LOG-2` now allows `WARNING` for an expected condition the code recovered
  from - a timeout answered from a cache, a retry that succeeded - because an `ERROR` is meant to
  reach a human, and paging someone for every survived timeout teaches them to ignore pages.
  An unrecovered failure is still an `ERROR`, and bare output instead of the logger
  (`OPS-LOG-1`) is still a `BLOCK`, as it was under the old wording.
- **Design is the reviewer's on a diff.** `DES` rules are checked by the reviewer on every pull
  request; a separate `design` agent runs only on a full audit, where no reviewer runs or the
  diff is too large for one review.

---

## v1.2 - a second line that a session cannot skip

Every rule the plugin enforces today is enforced inside a Claude Code session - by its hooks, or
by tools the session runs. A push from a plain terminal, another agent, or a session without the
plugin installed passes none of it, and the review stamp is a local file that `review_gate.py`
itself says it cannot attribute.

v1.2 adds a second line on the server: CI checks and a review status posted under an identity
of its own. It does not replace the first. Who is bound by a server status depends on where the
merge happens:

- **A merge made in a session** - by hand or through `tools/ship.py` - is already bound on every
  plan. Before any `gh pr merge` the guard reads the pull request's checks and commit statuses
  and refuses while any of them is red or pending, or when there is none at all (`RULE-GIT`;
  `CONTRACT.md`, "Why the merge is checked by the guard and not left to branch protection").
  A server status added by v1.2 is therefore enforced in a session the moment it reports. What
  the guard does not know is which statuses must *exist*: a status that was never posted is not
  red, so a missing one is not refused until the guard is told its name.
- **A merge made outside a session** - a plain terminal, the web interface, another agent - is
  bound only by branch protection, which is not available on every plan for private
  repositories. There the status is binding where protection exists (a public repository, or a
  private one on a plan that offers it) and advisory everywhere else: visible on the pull
  request, blocking nothing.

The setup instructions say which case a repository is in rather than letting a visible status
be mistaken for an enforced one.

Each step is at least one work branch, reviewed and shipped like any other change, and bumps
the version. The slash commands that came before it are v1.0 step 7. v1.2 does not wait for
v1.1: the project grid ships only on a measured saving, and no step below depends on it.

| # | Piece | State |
|---|---|---|
| 1 | Server-side review gate | planned |
| 2 | The checks in CI | planned |
| 3 | Task briefs and GitHub issues | planned |
| 4 | Several writer agents with disjoint scopes | planned |
| 5 | Session resume | planned |
| 6 | Plugin version 1.0.0, and listings | planned |

### 1. Server-side review gate

The reviewer gets an identity of its own: a GitHub App. Each review round is one pull request
comment headed `## Review round N`, carrying the reviewed head SHA and the verdict on two
machine-read lines. A workflow turns the latest such comment into a `review-gate` commit status,
accepted only from that App's `app_id`. A comment from any other account, or for another head,
counts as no review.

**What the App proves, and what it does not.** It proves that the comment was posted by whoever
holds the App's private key, and that it names the head commit being merged. It does not prove
which role wrote it. If the key, or a token minted from it, is readable by the implementing
session, the implementer can post as the App as easily as the reviewer - the same limit
`review_gate.py` states about its local stamp. Keeping the key outside the repository is not
enough; it has to be outside the implementer's reach. The step decides where it lives - for
example, as a secret of a workflow on the server that runs the review itself - and records
what that placement does and does not prove. Until then the status attests to the key, not to
the reviewer.

The two gates guard different points. `review_gate.py` gates the *commit*: no commit without a
verdict stamped against the staged diff. The `review-gate` status gates the *merge*. The step
also teaches the guard to require that status by name in repositories that declare it, so that
a pull request with no review at all is refused in a session rather than passing as "no red
checks". Where branch protection exists, `dev` requires `review-gate` for merges made outside a
session too; where it does not, those merges are not gated by it. Installing the App and
switching protection on are the owner's (`RULE-GIT`): the plugin ships the workflow, the comment
format, and the ready-to-run setup commands, and says plainly which case applies.

Open: minting an App token needs an RS256 signature, which the Python standard library cannot
produce. Either way the README's "Requirements", which today list only `python3`, gain an
entry. `openssl` is the smaller one: it ships with Git for Windows, though only on `PATH` when
Git's Unix tools are, and with most Linux and macOS systems. A Python package is the fallback
only if `openssl` proves unworkable. The choice and its reason are recorded in this file when
the step starts.

### 2. The checks in CI

A reusable workflow, run on every pull request into `dev`:

- **Existing code, reused:** the project's declared `build` and full `test` - what `spec-doctor`
  runs, and deliberately more than `stop_gate.py`, which runs `fastTest` instead of `test` when
  a project declares one - and `spec-doctor` itself. Its English-only check covers the required
  documents only; everywhere else `RULE-ENGLISH-ONLY` stays the reviewer's (`CONTRACT.md` lists
  it as "doctor + skill"), and the workflow does not claim more.
- **New checks:** the path scope chosen by branch prefix (needed by step 4), a secret scan, and
  the dependency rule seen from the diff - a changed declared dependency file must be named in
  the pull request. `guard_bash.py` judges commands, and CI has no commands to judge, so this is
  new code rather than the hook rerun.

Each new check is written once, as a module that a hook and the workflow both import, so a rule
is never transcribed into a second definition.

### 3. Task briefs and GitHub issues

A task entry inside a `PHASE-n` block is a self-contained brief for an agent that starts cold:
`T-n`, agent, depends on, branch, read first, goal, acceptance (observable outcomes, not
instructions). `T-n` is a new identifier family: `CONTRACT.md` and `spec-doctor` gain it in this
step. `/dev-factory:phase` opens one issue per task; the task's pull request closes it. Five
review rounds is the limit on one brief: a review that does not converge means the brief is
wrong, so the task is re-specified under a new id.

### 4. Several writer agents with disjoint scopes

The project declares in `.dev-factory.json` which branch prefix maps to which paths, so the
plugin stays stack-independent. Each writer commits as itself and never merges; the orchestrator
dispatches and merges and never does the work inline - work done inline is bounded by nobody and
attributable to nobody. The scope is checked twice: by a hook in the session, and by the CI
check from step 2, binding where branch protection exists.

Order: 1 and 2 come before 4, because a scope with no check outside the session is as easy to
bypass as the hooks are today.

### 5. Session resume

A second `SessionStart` hook, beside `cache_parity.py`, which stays a single-purpose tripwire.
It reports where the work stands: the open phase, its open tasks and issues, the current branch,
the last review verdict.

### 6. Plugin version 1.0.0, and listings

The whole of v1.2 is exercised on one real project and what it breaks is fixed; the version that
survives that is 1.0.0. Then the skills are offered as standalone listings in skill
marketplaces.
