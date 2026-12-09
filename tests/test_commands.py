#!/usr/bin/env python3
"""Tests for the slash commands in commands/.

A command is an instruction file, so nothing executes it until a user types it. These tests are
what fails instead: a command without a description is invisible in the command list, and a
command that names a plugin file that is not there sends the agent to run something that does
not exist - the same class of error spec-doctor's check 7 exists for.
"""
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMANDS = os.path.join(REPO, "commands")

#: Every path a command names under the plugin root.
PLUGIN_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([A-Za-z0-9_./-]+)")
#: Every other command a command file points the user at.
COMMAND_REF = re.compile(r"/dev-factory:([a-z][a-z0-9-]*)")
#: Agents a command starts by name.
AGENT_REF = re.compile(r"`([a-z][a-z0-9-]*)` agent")
#: A command-line flag, as a quoted literal in the script that must accept it.
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")
#: Skills a command tells the agent to read.
SKILL_REF = re.compile(r"`([a-z][a-z0-9-]*)` skill")


def command_files():
    return sorted(
        name for name in os.listdir(COMMANDS) if name.endswith(".md")
    )


def read(name):
    with open(os.path.join(COMMANDS, name), encoding="utf-8") as handle:
        return handle.read()


def script_text(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as handle:
        return handle.read()


def accepts(rel, flag):
    """The script names the flag as a whole quoted literal - "--no" does not pass for --no-run.

    Known limit: a quoted flag anywhere in the script counts, a help string included. This
    catches a renamed or removed flag, not a parser that stopped accepting one it still mentions.
    """
    return re.search(r"[\"']" + re.escape(flag) + r"[\"']", script_text(rel)) is not None


def frontmatter(text):
    match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not match:
        return None
    fields = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    return fields


class CommandFiles(unittest.TestCase):

    def test_there_are_commands(self):
        # The loops below pass vacuously over an empty directory.
        self.assertTrue(command_files())

    def test_every_command_has_a_description(self):
        for name in command_files():
            fields = frontmatter(read(name))
            self.assertIsNotNone(fields, f"{name}: no frontmatter")
            self.assertTrue(fields.get("description"), f"{name}: no description")

    def test_every_plugin_path_a_command_names_exists(self):
        seen = 0
        for name in command_files():
            for rel in PLUGIN_PATH.findall(read(name)):
                seen += 1
                self.assertTrue(
                    os.path.exists(os.path.join(REPO, rel)),
                    f"{name} names ${{CLAUDE_PLUGIN_ROOT}}/{rel}, which does not exist",
                )
        self.assertTrue(seen, "the pattern matched no path in any command")

    def test_every_command_a_command_points_to_exists(self):
        existing = {name[:-3] for name in command_files()}
        seen = 0
        for name in command_files():
            for ref in COMMAND_REF.findall(read(name)):
                seen += 1
                self.assertIn(ref, existing, f"{name} points to /dev-factory:{ref}")
        self.assertTrue(seen, "the pattern matched no command reference")

    def test_every_agent_a_command_starts_exists(self):
        seen = 0
        for name in command_files():
            for agent in AGENT_REF.findall(read(name)):
                seen += 1
                self.assertTrue(
                    os.path.isfile(os.path.join(REPO, "agents", agent + ".md")),
                    f"{name} starts the {agent} agent, which does not exist",
                )
        self.assertTrue(seen, "the pattern matched no agent reference")

    def test_every_skill_a_command_reads_exists(self):
        seen = 0
        for name in command_files():
            for skill in SKILL_REF.findall(read(name)):
                seen += 1
                self.assertTrue(
                    os.path.isfile(os.path.join(REPO, "skills", skill, "SKILL.md")),
                    f"{name} reads the {skill} skill, which does not exist",
                )
        self.assertTrue(seen, "the pattern matched no skill reference")

    def test_every_flag_a_command_passes_to_a_plugin_script_exists(self):
        # A renamed flag leaves every path in place and the command broken. A flag is checked
        # on the line that invokes the script, and in the argument hint, which is passed
        # through as $ARGUMENTS to the scripts the command invokes.
        seen = 0
        for name in command_files():
            text = read(name)
            scripts = set()
            for line in text.splitlines():
                rels = [rel for rel in PLUGIN_PATH.findall(line) if rel.endswith(".py")]
                for rel in rels:
                    scripts.add(rel)
                    rest = line.split(rel, 1)[1]
                    for flag in FLAG.findall(rest):
                        seen += 1
                        self.assertTrue(
                            accepts(rel, flag),
                            f"{name} passes {flag} to {rel}, which does not accept it",
                        )
            hint = (frontmatter(text) or {}).get("argument-hint", "")
            for flag in FLAG.findall(hint):
                seen += 1
                self.assertTrue(
                    any(accepts(rel, flag) for rel in scripts),
                    f"{name} hints {flag}, which none of its scripts accepts",
                )
        self.assertTrue(seen, "the pattern matched no flag in any command")

    def test_commands_are_english_only(self):
        # RULE-ENGLISH-ONLY: every repository artifact. ASCII is stricter than English, and
        # that is the point - it is checkable.
        for name in command_files():
            for number, line in enumerate(read(name).splitlines(), 1):
                self.assertTrue(line.isascii(), f"{name}:{number} is not ASCII")


def instruction_files():
    """Skills, agents and the rule catalogue's README: instruction files that, like commands,
    send the agent to run plugin scripts - from inside the project's repository, where only a
    full plugin path resolves."""
    found = [os.path.join(REPO, "rules", "README.md")]
    for base, _, names in os.walk(os.path.join(REPO, "skills")):
        found.extend(os.path.join(base, n) for n in names if n == "SKILL.md")
    agents = os.path.join(REPO, "agents")
    found.extend(os.path.join(agents, n) for n in os.listdir(agents) if n.endswith(".md"))
    return sorted(found)


def markdown_files():
    """Every markdown file an agent reads as instructions: the instruction files, the commands,
    the rule categories rules_catalog.py prints, and the contract."""
    rules = os.path.join(REPO, "rules")
    return sorted(set(
        instruction_files()
        + [os.path.join(COMMANDS, n) for n in os.listdir(COMMANDS) if n.endswith(".md")]
        + [os.path.join(rules, n) for n in os.listdir(rules) if n.endswith(".md")]
        + [os.path.join(REPO, "CONTRACT.md")]))


ORDERED_ITEM = re.compile(r"^\d+\. ")
LETTERED_ITEM = re.compile(r"^\s*\d+[a-z]\. ")
LIST_MARKER = re.compile(r"^(?:\d+\. |[-*+] )")
BLOCK_END = re.compile(r"^(?:#{1,6} |```|~~~|(?:-{3,}|\*{3,}|_{3,})\s*$)")
FENCE = re.compile(r"^\s*(?:```|~~~)")


def numbered_item_problems(lines):
    """Top-level `N.` items that CommonMark would not render as list items, and lettered `7a.`
    items anywhere.

    "7a." is no list marker at all, and an item numbered other than 1 cannot interrupt a
    paragraph: either way the text folds into the paragraph above and the item disappears. It
    happened in review-checklist, twice. Fenced code is skipped.

    Deliberately not covered, none of it used in this repository: `N)` markers, numbered items
    nested inside another item, and the lazy-continuation and indented-paragraph corner cases of
    CommonMark. A new form of list in these files needs a case here first."""
    problems, fenced = [], False
    for number, line in enumerate(lines):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        if LETTERED_ITEM.match(line):
            problems.append(f"{number + 1}: '{line.split()[0]}' is not a list marker; "
                            f"make it a nested item that names it")
        elif ORDERED_ITEM.match(line) and not line.startswith("1. ") and number:
            above = number - 1
            while above > 0 and lines[above][:1].isspace() and lines[above].strip():
                above -= 1  # the indented lines continue an item; find the item's first line
            previous = lines[above]
            if previous.strip() and not (LIST_MARKER.match(previous) or BLOCK_END.match(previous)):
                problems.append(f"{number + 1}: a numbered item directly under a paragraph "
                                f"line; add a blank line")
    return problems


def plugin_scripts():
    return sorted(
        name for folder in ("tools", "hooks")
        for name in os.listdir(os.path.join(REPO, folder)) if name.endswith(".py")
    )


class NumberedItemProblems(unittest.TestCase):

    def test_an_item_after_a_blank_line_or_another_item_is_fine(self):
        self.assertEqual(numbered_item_problems(
            ["Intro.", "", "1. one", "2. two", "   more of two", "   - nested", "3. three"]), [])

    def test_an_item_after_a_heading_or_a_fence_is_fine(self):
        self.assertEqual(numbered_item_problems(["## Level 2", "8. eight"]), [])
        self.assertEqual(numbered_item_problems(["```", "code", "```", "8. eight"]), [])

    def test_an_item_after_a_bullet_is_fine(self):
        self.assertEqual(numbered_item_problems(["- a bullet", "8. eight"]), [])

    def test_an_item_under_a_paragraph_line_is_found(self):
        self.assertEqual(len(numbered_item_problems(["A sentence.", "15. fifteen"])), 1)

    def test_an_item_under_bold_or_a_quote_is_found(self):
        self.assertEqual(len(numbered_item_problems(["**Bold** text.", "8. eight"])), 1)
        self.assertEqual(len(numbered_item_problems(["> quoted", "8. eight"])), 1)

    def test_an_item_under_an_indented_paragraph_line_is_found(self):
        self.assertEqual(len(numbered_item_problems(["A sentence", "  wrapped.", "8. eight"])), 1)

    def test_one_may_interrupt_a_paragraph(self):
        self.assertEqual(numbered_item_problems(["A sentence.", "1. one"]), [])

    def test_the_first_line_is_not_compared_with_anything(self):
        # Compared with lines[-1], the first line would meet the trailing sentence.
        self.assertEqual(numbered_item_problems(["8. eight", "A trailing line."]), [])

    def test_an_item_under_a_paragraph_under_a_heading_is_found(self):
        self.assertEqual(len(numbered_item_problems(["## Heading", "Para.", "8. eight"])), 1)

    def test_the_walk_up_stops_at_the_first_line(self):
        self.assertEqual(len(numbered_item_problems(["   indented para", "8. eight"])), 1)

    def test_a_whitespace_only_line_is_blank(self):
        self.assertEqual(numbered_item_problems(["Para.", "   ", "8. eight"]), [])

    def test_an_item_after_a_tilde_fence_or_a_thematic_break_is_fine(self):
        self.assertEqual(numbered_item_problems(["~~~", "code", "~~~", "8. eight"]), [])
        self.assertEqual(numbered_item_problems(["---", "8. eight"]), [])

    def test_a_hash_without_a_space_is_no_heading(self):
        self.assertEqual(len(numbered_item_problems(["#hashtag text", "8. eight"])), 1)

    def test_a_lettered_item_is_found(self):
        self.assertEqual(len(numbered_item_problems(["7. seven", "7a. seven a"])), 1)
        self.assertEqual(len(numbered_item_problems(["7. seven", "", "7b. seven b"])), 1)

    def test_an_indented_lettered_item_is_found(self):
        self.assertEqual(len(numbered_item_problems(["7. seven", "   7a. seven a"])), 1)

    def test_a_line_opening_with_a_lettered_file_name_is_fine(self):
        self.assertEqual(numbered_item_problems(["Intro.", "", "3a.json is the fixture."]), [])

    def test_an_item_continued_from_the_first_line_is_fine(self):
        self.assertEqual(numbered_item_problems(["1. one", "   more of one", "2. two"]), [])

    def test_the_commands_rules_and_contract_are_scanned(self):
        scanned = markdown_files()
        self.assertIn(os.path.join(COMMANDS, "review.md"), scanned)
        self.assertIn(os.path.join(REPO, "rules", "SEC.md"), scanned)
        self.assertIn(os.path.join(REPO, "CONTRACT.md"), scanned)

    def test_a_lettered_name_inside_a_nested_item_is_fine(self):
        self.assertEqual(numbered_item_problems(["7. seven", "   - **7a. Seven a**"]), [])

    def test_fenced_code_is_skipped(self):
        self.assertEqual(numbered_item_problems(["```", "A sentence.", "8. eight", "```"]), [])
        self.assertEqual(numbered_item_problems(["~~~", "7a. x", "~~~"]), [])


class SkillAndAgentFiles(unittest.TestCase):

    def test_there_are_instruction_files(self):
        self.assertTrue(instruction_files())

    def test_every_plugin_path_exists_and_every_flag_is_accepted(self):
        seen = 0
        for path in instruction_files():
            rel_name = os.path.relpath(path, REPO)
            with open(path, encoding="utf-8") as handle:
                for line in handle:
                    for rel in PLUGIN_PATH.findall(line):
                        seen += 1
                        rel = rel.rstrip("/.")
                        self.assertTrue(os.path.exists(os.path.join(REPO, rel)),
                                        f"{rel_name} names ${{CLAUDE_PLUGIN_ROOT}}/{rel}, "
                                        f"which does not exist")
                        if rel.endswith(".py"):
                            for flag in FLAG.findall(line.split(rel, 1)[1]):
                                self.assertTrue(accepts(rel, flag),
                                                f"{rel_name} passes {flag} to {rel}, "
                                                f"which does not accept it")
        self.assertTrue(seen, "the pattern matched no plugin path in any skill or agent")

    def test_numbered_items_render_as_list_items(self):
        judged = 0
        for path in markdown_files():
            with open(path, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
            judged += sum(1 for line in lines
                          if ORDERED_ITEM.match(line) and not line.startswith("1. "))
            self.assertEqual(numbered_item_problems(lines), [], os.path.relpath(path, REPO))
        self.assertTrue(judged, "no numbered item past the first was found in any file")

    def test_a_plugin_script_is_never_named_without_its_plugin_path(self):
        # A bare `rules_catalog.py --category ...` resolves to nothing in a project's
        # repository, so the agent told to run it reads nothing. Shipped once in
        # review-checklist; this is what fails instead.
        scripts = plugin_scripts()
        self.assertIn("rules_catalog.py", scripts)
        for path in instruction_files():
            rel_name = os.path.relpath(path, REPO)
            with open(path, encoding="utf-8") as handle:
                for number, line in enumerate(handle, 1):
                    for script in scripts:
                        for match in re.finditer(r"(?<![\w.])" + re.escape(script), line):
                            before = line[:match.start()]
                            self.assertTrue(
                                re.search(r"\$\{CLAUDE_PLUGIN_ROOT\}/(?:tools|hooks)/$", before),
                                f"{rel_name}:{number} names {script} without "
                                f"${{CLAUDE_PLUGIN_ROOT}}/",
                            )


if __name__ == "__main__":
    unittest.main()
