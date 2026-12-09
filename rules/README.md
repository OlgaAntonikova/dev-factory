# Code rules

The rules a piece of code is held to, whatever its language. `CONTRACT.md` says how a project
is run - branches, reviews, gates. This catalogue says what the code itself must and must not
do.

It is read twice: **before** code is written, by the agent writing it (the `build-loop` skill),
and **after**, by whoever reviews or audits it (the `review-checklist` skill). The same text in
both places is the point: a writer who never saw the rule the reviewer blocks on was set up to
fail.

## Categories

One file per category. A category file exists once it has rules.

| Prefix | File | Covers |
|---|---|---|
| `SEC` | [`SEC.md`](SEC.md) | Security: access control, authentication, injection, secrets, cryptography, dependencies, data exposure |
| `REL` | [`REL.md`](REL.md) | Reliability and performance: error handling, resources, timeouts, retries, atomicity, concurrency, bounded work |
| `OPS` | [`OPS.md`](OPS.md) | Operations: logging, and later configuration, metrics and API compatibility |
| `DES` | - | Design and maintainability (planned) |
| `TST` | - | Tests (planned) |

## Identifiers

`<CATEGORY>-<TOPIC>-<n>`: `SEC-INJ-1`, `REL-TIMEOUT-1`, `OPS-LOG-3`.

- The category is the file the rule lives in.
- The topic is one word of at least two characters: upper-case ASCII letters and digits,
  starting with a letter (`AUTHZ`, `X509`).
- The topic is never `RULE`, `INV`, `PHASE` or `NR`: inside an identifier they would read as a
  citation of the spec's own families.
- The number counts up within the topic and is **never reused**. A rule that stops applying is
  retired where it stands: its title is struck through, and a `Retired` field gives the date
  and the reason. Its other fields may stay as history; the tool keeps the identifier reserved,
  never prints the rule, and refuses any citation of it.

```markdown
## SEC-<TOPIC>-<n> - ~~What the rule used to require~~

- **Retired:** 2027-01-10 - merged into SEC-INJ-1
```

- Standards (CWE, OWASP) go in `Source`, not in the identifier: one rule often maps to several,
  and some rules map to none.

Cite a rule by its identifier everywhere else - in a skill, a review finding, a commit message,
a decision record - and **never restate it**. A paraphrase in a second place goes stale the day
the rule changes, and nothing checks a paraphrase.

## The shape of a rule

```markdown
## SEC-INJ-1 - Untrusted data never becomes code or a command by concatenation

- **Severity:** Critical
- **Source:** CWE-89; CWE-78; OWASP Top 10:2025 A05
- **Check:** agent; tool:sast
- **Applies:** The code builds a database query, a shell command, ...

One or two paragraphs: what the rule requires, stated as a principle that holds in any language.

Bad:

    (a fenced block of language-neutral pseudocode)

Good:

    (a fenced block of language-neutral pseudocode)
```

| Field | Meaning |
|---|---|
| `Severity` | `Critical`, `High`, `Medium` or `Low`. **Fixed by the rule, not by whoever finds the violation.** A finding may be downgraded with a stated reason (the code is unreachable, the data is not sensitive here), never upgraded. A violation of a `Critical` or `High` rule blocks a review |
| `Source` | The standards the rule comes from, separated by `;`, each with its version where it has one (`OWASP Top 10:2025 A05`, `ISO/IEC 25010:2023`; CWE identifiers are stable and carry none). A rule whose CWEs fall under more than one OWASP category lists each |
| `Check` | How a violation is found, separated by `;`: `agent` (a reader judges the code), or `tool:<check>` where `<check>` is one of `typecheck`, `format`, `lint`, `coverage`, `deps-vuln`, `secrets`, `sast`. The tool checks are the ones a project will declare in `.dev-factory.json`; until then they name the kind of tool that finds this rule |
| `Applies` | When the rule is relevant. A rule whose `Applies` does not hold for the code at hand is skipped, never reported |

## Reading the catalogue

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/tools/rules_catalog.py --category SEC REL  # two categories
python3 ${CLAUDE_PLUGIN_ROOT}/tools/rules_catalog.py --id SEC-INJ-1      # one rule
python3 ${CLAUDE_PLUGIN_ROOT}/tools/rules_catalog.py --list              # one line per rule
python3 ${CLAUDE_PLUGIN_ROOT}/tools/rules_catalog.py --check             # validate
```

The tool refuses to print anything from a catalogue that does not validate, so a broken rule
file is an error rather than a rule that silently disappears from what a writer reads.
