#!/usr/bin/env python3
"""Tests for the code-rule catalogue (rules/) and tools/rules_catalog.py.

The catalogue is read by the writer before code exists and by the reviewer after, so a rule that
silently fails to parse drops out of both. Every check the validator makes has a test here that
feeds it a broken catalogue and watches it refuse (RULE-NEGATIVE-TEST).
"""
import io
import os
import re
import shutil
import sys
import tempfile
import textwrap
import unittest
from contextlib import redirect_stderr, redirect_stdout

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))

import rules_catalog as rc  # noqa: E402

GOOD_RULE = textwrap.dedent("""\
    ## SEC-INJ-1 - Untrusted data never becomes a command

    - **Severity:** Critical
    - **Source:** CWE-89
    - **Check:** agent; tool:sast
    - **Applies:** The code builds a query.

    Use parameters.

    Bad:

    ```text
    q = "a" + x
    ```

    Good:

    ```text
    q = query("a ?", [x])
    ```
    """)


def with_field(rule, field, value):
    """`rule` with one field line replaced, or removed when `value` is None."""
    pattern = re.compile(r"^- \*\*%s:\*\* .*\n" % re.escape(field), re.M)
    replacement = "" if value is None else f"- **{field}:** {value}\n"
    changed = pattern.sub(replacement, rule, count=1)
    assert changed != rule, f"field {field} not found in the fixture"
    return changed


class Catalogue:
    """A throwaway plugin root holding a rules/ directory with the given files."""

    def __init__(self, files):
        self.root = tempfile.mkdtemp(prefix="rules-catalog-")
        os.makedirs(os.path.join(self.root, "rules"))
        for name, text in files.items():
            with open(os.path.join(self.root, "rules", name), "w", encoding="utf-8") as handle:
                handle.write(text)

    def load(self):
        return rc.load(self.root)

    def errors(self):
        return self.load()[1]

    def run(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = rc.main(["--root", self.root, *argv])
        return code, out.getvalue(), err.getvalue()

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


class CatalogueTestCase(unittest.TestCase):
    def catalogue(self, files):
        cat = Catalogue(files)
        self.addCleanup(cat.close)
        return cat

    def assertRejects(self, files, fragment):
        errors = self.catalogue(files).errors()
        self.assertTrue(any(fragment in e for e in errors),
                        f"expected an error containing {fragment!r}, got {errors}")


class TheRealCatalogue(unittest.TestCase):
    """The catalogue shipped with the plugin validates, and is not trivially empty."""

    def setUp(self):
        self.rules, self.errors = rc.load(REPO)

    def test_it_validates(self):
        self.assertEqual(self.errors, [])

    def test_every_shipped_file_has_rules(self):
        files = rc.rule_files(os.path.join(REPO, "rules"))
        self.assertTrue(files, "rules/ holds no rule files")
        for name in files:
            self.assertTrue([r for r in self.rules if r.path == name], f"{name} has no rules")

    def test_the_check_command_passes(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(rc.main(["--check"]), 0)
        self.assertIn("valid", out.getvalue())


class TheValidatorAcceptsAWellFormedRule(CatalogueTestCase):
    """The positive control: without it, every rejection below could be a parser that rejects
    everything."""

    def test_good_rule(self):
        rules, errors = self.catalogue({"SEC.md": "# SEC\n\n" + GOOD_RULE}).load()
        self.assertEqual(errors, [])
        self.assertEqual([r.id for r in rules], ["SEC-INJ-1"])
        self.assertEqual(rules[0].severity, "Critical")
        self.assertEqual(rules[0].title, "Untrusted data never becomes a command")

    def test_a_topic_with_digits(self):
        # rules/README.md allows digits after the first letter of a topic (X509).
        citing = GOOD_RULE.replace("Use parameters.", "Use parameters; see SEC-X509-1.")
        x509 = GOOD_RULE.replace("SEC-INJ-1", "SEC-X509-1")
        rules, errors = self.catalogue({"SEC.md": citing + "\n" + x509}).load()
        self.assertEqual(errors, [])
        self.assertEqual([r.id for r in rules], ["SEC-INJ-1", "SEC-X509-1"])


class TheValidatorRejects(CatalogueTestCase):
    def test_an_empty_catalogue(self):
        self.assertRejects({}, "no rule files")

    def test_a_missing_rules_directory(self):
        root = tempfile.mkdtemp(prefix="rules-catalog-")
        self.addCleanup(shutil.rmtree, root, True)
        rules, errors = rc.load(root)
        self.assertEqual(rules, [])
        self.assertTrue(any("no rule files" in e for e in errors), errors)

    def test_a_file_that_is_not_a_category(self):
        self.assertRejects({"SECURITY.md": GOOD_RULE}, "not a category file")

    def test_a_heading_that_is_not_a_rule(self):
        self.assertRejects({"SEC.md": "## Injection rules\n\n" + GOOD_RULE},
                           "must be '## <ID> - <title>'")

    def test_a_malformed_identifier(self):
        for bad in ("SEC-INJ-01", "SEC-I-1", "SEC-inj-1", "SEC-INJ", "SECINJ-1"):
            with self.subTest(bad=bad):
                self.assertRejects({"SEC.md": GOOD_RULE.replace("SEC-INJ-1", bad)},
                                   "is not <CATEGORY>-<TOPIC>-<n>")

    def test_a_rule_in_the_wrong_file(self):
        self.assertRejects({"REL.md": GOOD_RULE}, "belongs in SEC.md")

    def test_a_duplicate_identifier(self):
        # Two files can never share an id - the prefix names the file - so a duplicate is
        # always within one file.
        self.assertRejects({"SEC.md": GOOD_RULE + "\n" + GOOD_RULE}, "is already defined")

    def test_each_missing_required_field(self):
        for field in rc.REQUIRED_FIELDS:
            with self.subTest(field=field):
                self.assertRejects({"SEC.md": with_field(GOOD_RULE, field, None)},
                                   f"missing field '{field}'")

    def test_an_unknown_field(self):
        broken = GOOD_RULE.replace("- **Applies:**", "- **Owner:** Olga\n- **Applies:**")
        self.assertRejects({"SEC.md": broken}, "unknown field 'Owner'")

    def test_a_field_given_twice(self):
        broken = GOOD_RULE.replace("- **Applies:**", "- **Severity:** Low\n- **Applies:**")
        self.assertRejects({"SEC.md": broken}, "field 'Severity' appears twice")

    def test_a_severity_outside_the_scale(self):
        for bad in ("Severe", "high", "Info"):
            with self.subTest(bad=bad):
                self.assertRejects({"SEC.md": with_field(GOOD_RULE, "Severity", bad)},
                                   f"severity '{bad}' is not one of")

    def test_a_check_that_is_not_agent_or_a_known_tool(self):
        # Each arm of the check on its own: an unknown tool under the right prefix, a known
        # tool under the wrong prefix, and words that merely start like "agent".
        for bad in ("human", "tool:eslint", "tool:", "agent; manual",
                    "lint:sast", "tools:lint", "agents", "agent:sast"):
            with self.subTest(bad=bad):
                self.assertRejects({"SEC.md": with_field(GOOD_RULE, "Check", bad)},
                                   "is not 'agent' or 'tool:<")

    def test_a_check_named_twice(self):
        self.assertRejects({"SEC.md": with_field(GOOD_RULE, "Check", "agent; agent")},
                           "a check method is named twice")

    def test_a_missing_bad_example(self):
        broken = GOOD_RULE.replace("Bad:\n", "Wrong:\n")
        self.assertRejects({"SEC.md": broken}, "needs exactly one 'Bad:' example")

    def test_a_missing_good_example(self):
        broken = GOOD_RULE.replace("Good:\n", "Right:\n")
        self.assertRejects({"SEC.md": broken}, "needs exactly one 'Bad:' example")

    def test_an_example_label_without_a_fenced_block(self):
        broken = GOOD_RULE.replace("Good:\n\n```text\nq = query", "Good:\n\nq = query")
        self.assertRejects({"SEC.md": broken}, "needs exactly one 'Bad:' example")

    def test_examples_in_the_wrong_order(self):
        broken = GOOD_RULE.replace("Bad:\n", "@@\n").replace("Good:\n", "Bad:\n").replace("@@\n", "Good:\n")
        self.assertRejects({"SEC.md": broken}, "needs exactly one 'Bad:' example")

    def test_a_citation_of_a_rule_that_does_not_exist(self):
        broken = GOOD_RULE.replace("Use parameters.", "Use parameters; see REL-NOPE-1.")
        self.assertRejects({"SEC.md": broken}, "cites REL-NOPE-1, which is not defined")

    def test_a_malformed_citation(self):
        # The citation pattern is looser than an identifier on purpose: a malformed citation
        # must be reported, not invisible.
        # A malformed number, a one-letter topic, and a well-formed id with a digit in its topic
        # that is simply not defined - the last one is seen only if the pattern allows digits.
        for bad in ("SEC-INJ-01", "SEC-I-1", "SEC-X509-2"):
            with self.subTest(bad=bad):
                broken = GOOD_RULE.replace("Use parameters.", f"Use parameters; see {bad}.")
                self.assertRejects({"SEC.md": broken}, f"cites {bad}, which is not defined")

    def test_a_dangling_citation_before_the_first_rule(self):
        self.assertRejects({"SEC.md": "# SEC\n\nSee REL-NOPE-1.\n\n" + GOOD_RULE},
                           "(before the first rule) cites REL-NOPE-1")

    def test_a_rule_heading_below_level_two(self):
        deep = GOOD_RULE.replace("## SEC-INJ-1", "### SEC-INJ-2")
        self.assertRejects({"SEC.md": GOOD_RULE + "\n" + deep}, "a rule heading is level 2")

    def test_a_category_file_with_no_rules(self):
        self.assertRejects({"SEC.md": GOOD_RULE, "REL.md": "# REL\n\nNothing yet.\n"},
                           "REL.md: a category file with no rules")

    def test_a_topic_reserved_for_spec_identifiers(self):
        # Written out, not read from the implementation: a test that loops over the code's own
        # tuple passes whatever the tuple holds. rules/README.md promises these four.
        for topic in ("RULE", "INV", "PHASE", "NR"):
            with self.subTest(topic=topic):
                self.assertRejects({"SEC.md": GOOD_RULE.replace("SEC-INJ-1", f"SEC-{topic}-1")},
                                   "reserved for spec identifiers")


RETIRED_RULE = textwrap.dedent("""    ## SEC-OLD-1 - ~~Something no longer required~~

    - **Retired:** 2027-01-10 - merged into SEC-INJ-1
    """)


class RetiredRules(CatalogueTestCase):
    def test_a_retired_rule_is_valid_without_the_live_fields(self):
        rules, errors = self.catalogue({"SEC.md": GOOD_RULE + "\n" + RETIRED_RULE}).load()
        self.assertEqual(errors, [])
        self.assertEqual([r.id for r in rc.live(rules)], ["SEC-INJ-1"])

    def test_a_retired_rule_is_history_and_its_citations_are_not_checked(self):
        # What a retired rule says may point at rules that have since gone; it is kept as it
        # stood, not rewritten to satisfy today's catalogue.
        history = RETIRED_RULE.replace("merged into SEC-INJ-1", "merged into SEC-GONE-1")
        errors = self.catalogue({"SEC.md": GOOD_RULE + "\n" + history}).errors()
        self.assertEqual(errors, [])

    def test_a_retired_rule_is_never_printed(self):
        cat = self.catalogue({"SEC.md": GOOD_RULE + "\n" + RETIRED_RULE})
        code, out, _ = cat.run("--list")
        self.assertEqual(code, 0)
        self.assertNotIn("SEC-OLD-1", out)
        code, out, _ = cat.run()
        self.assertNotIn("SEC-OLD-1", out)

    def test_asking_for_a_retired_rule_is_refused(self):
        cat = self.catalogue({"SEC.md": GOOD_RULE + "\n" + RETIRED_RULE})
        code, out, err = cat.run("--id", "SEC-OLD-1")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("retired SEC-OLD-1", err)

    def test_its_id_stays_reserved(self):
        reuse = GOOD_RULE.replace("SEC-INJ-1", "SEC-OLD-1")
        self.assertRejects({"SEC.md": RETIRED_RULE + "\n" + reuse}, "is already defined")

    def test_citing_a_retired_rule_is_refused(self):
        citing = GOOD_RULE.replace("Use parameters.", "Use parameters; see SEC-OLD-1.")
        self.assertRejects({"SEC.md": citing + "\n" + RETIRED_RULE},
                           "cites SEC-OLD-1, which is retired")

    def test_retired_without_a_struck_title(self):
        for title in ("Something no longer required",      # not struck at all
                      "~~Something no longer required",    # opened, never closed
                      "Something no longer required~~",    # closed, never opened
                      "~~Something~~ no longer required"):  # only part of it struck
            with self.subTest(title=title):
                broken = RETIRED_RULE.replace("~~Something no longer required~~", title)
                self.assertRejects({"SEC.md": GOOD_RULE + "\n" + broken},
                                   "title is struck through")

    def test_a_struck_title_without_retired(self):
        broken = GOOD_RULE.replace("Untrusted data never becomes a command",
                                   "~~Untrusted data never becomes a command~~")
        self.assertRejects({"SEC.md": broken}, "needs a 'Retired' field")

    def test_retired_without_a_date_and_reason(self):
        for bad in ("yesterday", "2027-01-10", "2027-01-10 merged"):
            with self.subTest(bad=bad):
                broken = RETIRED_RULE.replace("2027-01-10 - merged into SEC-INJ-1", bad)
                self.assertRejects({"SEC.md": GOOD_RULE + "\n" + broken},
                                   "'Retired' must be '<YYYY-MM-DD> - <reason>'")


class TheCommandLine(CatalogueTestCase):
    def setUp(self):
        rel = GOOD_RULE.replace("SEC-INJ-1", "REL-TIMEOUT-1").replace("Critical", "High")
        self.cat = self.catalogue({"SEC.md": GOOD_RULE, "REL.md": rel})

    def test_category_selects_only_that_category(self):
        code, out, _ = self.cat.run("--category", "REL")
        self.assertEqual(code, 0)
        self.assertIn("REL-TIMEOUT-1", out)
        self.assertNotIn("SEC-INJ-1", out)

    def test_list_prints_one_line_per_rule(self):
        code, out, _ = self.cat.run("--list")
        self.assertEqual(code, 0)
        # Files are read in sorted order, so REL.md comes before SEC.md.
        self.assertEqual(out.splitlines(), [
            "REL-TIMEOUT-1\tHigh\tUntrusted data never becomes a command",
            "SEC-INJ-1\tCritical\tUntrusted data never becomes a command",
        ])

    def test_id_selects_one_rule(self):
        code, out, _ = self.cat.run("--id", "SEC-INJ-1")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("## SEC-INJ-1 - "))
        self.assertNotIn("REL-TIMEOUT-1", out)

    def test_an_unknown_category_is_refused(self):
        code, out, err = self.cat.run("--category", "XYZ")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("unknown category XYZ", err)

    def test_an_unknown_id_is_refused(self):
        code, out, err = self.cat.run("--id", "SEC-INJ-9")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("no rule SEC-INJ-9", err)

    def test_a_category_with_no_rules_says_so(self):
        code, out, err = self.cat.run("--category", "TST")
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertIn("not a pass", err)

    def test_an_invalid_catalogue_prints_no_rules(self):
        broken = self.catalogue({"SEC.md": GOOD_RULE,
                                 "REL.md": with_field(GOOD_RULE.replace("SEC-INJ-1", "REL-X-1"),
                                                      "Severity", "Severe")})
        code, out, err = broken.run("--category", "SEC")
        self.assertEqual(code, 1)
        self.assertEqual(out, "", "a broken catalogue must not hand out its other rules")
        self.assertIn("the catalogue is invalid", err)


class CitationsElsewhereResolve(unittest.TestCase):
    """Every rule identifier the plugin cites outside rules/ exists - the catalogue's version of
    spec-doctor's check 7. A skill that points the writer at a rule that is not there sends it
    to read nothing, and nothing else would notice."""

    SCANNED = ("skills", "agents", "commands", "hooks", "tools")
    SCANNED_FILES = ("CONTRACT.md", "README.md", "ROADMAP.md", "STACK.md",
                     os.path.join("rules", "README.md"))
    #: Files that name example or malformed ids on purpose.
    EXEMPT = (os.path.join("tools", "rules_catalog.py"),)

    def cited(self):
        """Every cited id, with every place it is cited."""
        found = {}
        paths = [os.path.join(REPO, name) for name in self.SCANNED_FILES]
        for folder in self.SCANNED:
            for base, _, names in os.walk(os.path.join(REPO, folder)):
                paths.extend(os.path.join(base, n) for n in names if n.endswith((".md", ".py")))
        for path in paths:
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as handle:
                for number, line in enumerate(handle, 1):
                    for rule_id in rc.CITED_ID.findall(line):
                        found.setdefault(rule_id, []).append(
                            f"{os.path.relpath(path, REPO)}:{number}")
        return found

    def test_every_citation_is_defined(self):
        defined = {r.id for r in rc.live(rc.load(REPO)[0])}
        cited = self.cited()
        dangling = {i: [w for w in where if not w.startswith(self.EXEMPT)]
                    for i, where in cited.items() if i not in defined}
        dangling = {i: where for i, where in dangling.items() if where}
        self.assertEqual(dangling, {})

    def test_the_scan_sees_citations(self):
        """A scan that matches nothing would pass the test above vacuously."""
        self.assertIn("SEC-INJ-1", self.cited())


if __name__ == "__main__":
    unittest.main()
