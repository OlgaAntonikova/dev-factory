---
name: review-checklist
description: Adversarial code-review procedure for changes produced against a written spec - what to check, in what order, and the verdict format. Use this skill whenever reviewing a diff, a pull request, a completed task or phase, when the user says "do a code review", "check this code", "review this", or before any merge to the mainline. The reviewer does not trust the author's claims; every claim is re-verified against the spec and the actual diff.
---

# Review Checklist

Stance: **do not trust the author's summary.** Review the diff against the spec, not against the author's description of the diff. Work top-down; stop early and BLOCK if a level-1 item fails (in item 7b, a `Medium` or `Low` rule is a `nit:`, not a failure).

Applicability rule: skip items whose subject does not exist in the project (no database → skip the query-plan item). Never invent findings to satisfy a checklist row — an inapplicable item is silently skipped, not reported.

## Level 1 — Contract violations (any hit = BLOCK; in 7b, a `Medium` or `Low` rule is a `nit:`)

1. **Forbidden dependencies** — none of the banned packages present, *including transitively* (check the lock/props files, not just direct references). Versions match the central version file; no version drifted. Explicit references to packages that also arrive transitively pin **exactly** the transitive version — no forced major bump over a transitive dependency.
2. **Architectural bans respected** — no banned patterns (e.g. generic repository, ORM where forbidden, a mutation bypassing a spec-mandated single pathway such as a command stack or an append-only log). If the spec has an ADR for it, the diff conforms to the ADR.
3. **Domain-fact hygiene** — every domain claim (grammar fact, formula, business rule, magic constant) either traces to the spec / an imported dataset, or is marked `TODO(expert)` and listed in `NEEDS_REVIEW.md`. An unverified domain fact silently shipped is the project's named worst failure mode.
4. **Generated content gate** — nothing generated (content, config variations, migrations produced by tooling) enters the mainline without an explicit accept artifact. No auto-merge.
5. **Reserved actions untouched** — nothing in the change touches `main`/`master` or lands on `dev` other than through this pull request; no machine-level install (system program, SDK, global tool) was performed instead of being put on the owner's checklist; any added dependency is pinned exactly in the declared file and named in the pull request body. Anything else the project protocol reserves to the owner (deploys, releases, settings) was handed over as ready-to-run commands.
6. **Build hygiene intact** — warnings-as-errors and nullable settings untouched; no suppressions added without an ADR-grade justification in the diff.
7. **English only (`RULE-ENGLISH-ONLY`)** — no non-English text introduced anywhere in the diff: docs, code comments, docstrings, commit messages, config comments, test names. The sole exception is user-facing localized content shipped as data (l10n resource files, seeded content). `spec-doctor` scans only the required documents, so the reviewer is the enforcement for everything else.
   - **7a. Logging (`RULE-LOGGING`)** — `spec-doctor` only checks that the rule is declared. The code is checked in 7b against the `OPS-LOG-*` rules like any other category, with their own severities; almost every diff touches `OPS`. What 7b cannot see without the spec is checked here: the spec's redaction list against what the diff logs (a secret it does not list is a violation of `OPS-LOG-3`), and a top-level handler or redaction test weakened or removed anywhere in the repository (`OPS-LOG-4`, `OPS-LOG-3`), whether or not the diff's own code logs.
   - **7b. Code rules** — name the categories the diff touches, by the same test as step 0 of the `build-loop` skill, print their rules (`python3 ${CLAUDE_PLUGIN_ROOT}/tools/rules_catalog.py --category SEC REL OPS`, naming the categories the diff touches), and check the diff against every rule whose `Applies` line holds. Severity is the rule's, not yours: a violation of a `Critical` or `High` rule is a BLOCK, one of a `Medium` or `Low` rule a `nit:`, each citing the rule's id. Downgrade only with a stated reason (the path is unreachable, the data is not sensitive here); never upgrade. A rule the writer recorded in `DECISIONS.md` as not applying is checked against the recorded reason, not skipped. Never restate a rule in a finding - cite it.

## Level 2 — Spec conformance

8. The change implements the referenced spec section **as written**. Deviations are either (a) recorded in `DECISIONS.md`, or (b) a question that should have been asked. Silent defaults on ambiguous spec points are findings.
9. **Tests match the spec's matrices** — every row of the relevant input/verdict table is present as a test case; the standard edge rows (empty, whitespace, oversized, mixed-script) exist.
10. **Negative tests exist for validators** — the diff proves each new check can fail on a deliberately broken input.
11. **Named hard classes** meet their coverage bar; performance-critical paths keep their benchmark gates green (the numbers, not just "it ran").

## Level 3 — Data and correctness properties

12. **Non-trivial queries carry their plan** (projects with a database) — `EXPLAIN (ANALYZE, BUFFERS)` output in a comment above the query; the plan actually uses the intended index.
13. **Idempotency** (`REL-IDEM-1`) where the spec requires it, and a test that replays the operation shows it.
14. **Transactionality** (`REL-TXN-1`), with a test that fails midway and finds no partial state.

Items 13 and 14 apply where the spec requires the property; a miss there is a deviation from the spec and a BLOCK under item 8, whatever the rule's own severity. Elsewhere 7b decides.

15. **Determinism of tooling** — pinned versions, sorted output; re-running produces identical bytes.
16. **Unit and coordinate discipline** — the internal model uses the spec's canonical units (mm, cents, seconds); conversion to display/output units happens in exactly one designated place; no magic constants scattered through the code.

## Level 4 — Process and presentation

17. Commits and pull request: Conventional Commits, one logical change each; no drive-by refactors buried in a feature commit. The branch follows the naming scheme, the pull request targets `dev`, and its body says what changed, how it was verified, and which `INV-n` / `PHASE-n` it serves.
18. `DECISIONS.md` updated for every choice the spec did not dictate; `NEEDS_REVIEW.md` current.
19. If UI is touched — verify against the spec's UI constraint list. Mobile-first projects: tap targets ≥ 44 px, safe-area insets respected, keyboard does not cover inputs. Desktop canvas apps: zoom anchored to the cursor, correct DPI scaling, state changes re-render without recreating the document. Both: theming via variables, not hardcoded colors.
20. Docs that the spec designates as deliverables (ADRs, README sections, honest-limitations table) exist and are updated by the same diff, not "later".

## Verdict format

End every review with exactly one of:

- **APPROVE** — optionally with non-blocking nits, each tagged `nit:`.
- **BLOCK** — a numbered list of findings; each finding cites the checklist item number, the file/line, and the rule or invariant identifier it violates. No vague findings: "step 4 query has no EXPLAIN comment (item 12, `WordFormRepository.cs:41`, PLAN §7)" — not "SQL could be better documented".

A review that ends in prose without a verdict is not a review.
