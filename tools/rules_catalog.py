#!/usr/bin/env python3
"""rules-catalog - read and validate the code rules in rules/.

    rules_catalog.py                          the full text of every live rule
    rules_catalog.py --category SEC REL       the full text of the live rules in these categories
    rules_catalog.py --id SEC-INJ-1           the full text of these rules
    rules_catalog.py --list [--category ...]  one line per live rule: id, severity, title
    rules_catalog.py --check                  validate the catalogue and print nothing else

The catalogue is validated before anything is printed, and an invalid catalogue prints its
errors and nothing else. A rule file that does not parse must be an error, not a rule that
quietly drops out of what the writer and the reviewer read.

A retired rule keeps its identifier reserved and is never printed (rules/README.md,
"Identifiers").

Exit codes: 0 valid, 1 the catalogue is invalid, 2 a category or id that does not exist or is
retired.

Standard library only, like the rest of the plugin (README, "Requirements").
"""
import argparse
import os
import re
import sys

#: Every category a rule file may be named for. rules/README.md explains each one.
CATEGORIES = ("SEC", "REL", "DES", "TST", "OPS")

#: The tool checks a rule may name. rules/README.md, "The shape of a rule".
TOOL_CHECKS = ("typecheck", "format", "lint", "coverage", "deps-vuln", "secrets", "sast")

SEVERITIES = ("Critical", "High", "Medium", "Low")

REQUIRED_FIELDS = ("Severity", "Source", "Check", "Applies")
RETIRED_FIELD = "Retired"
KNOWN_FIELDS = REQUIRED_FIELDS + (RETIRED_FIELD,)

#: Topics that would read as a spec identifier inside a rule id: tools/repo_scan.py matches
#: `\bINV-\d+\b`, so `SEC-INV-1` would be reported as a citation of an invariant.
RESERVED_TOPICS = ("RULE", "INV", "PHASE", "NR")

#: A well-formed identifier: category, a topic word of at least two characters, a number that
#: does not start with zero.
RULE_ID = re.compile(r"^(?:%s)-(?P<topic>[A-Z][A-Z0-9]+)-[1-9][0-9]*$" % "|".join(CATEGORIES))

#: An identifier cited anywhere in prose. Looser than RULE_ID on purpose, so that a malformed
#: citation (SEC-INJ-01) is still found and reported as dangling instead of being invisible.
CITED_ID = re.compile(r"\b(?:%s)-[A-Z][A-Z0-9]*-[0-9]+\b" % "|".join(CATEGORIES))

RULE_HEADING = re.compile(r"^## (?P<id>\S+) - (?P<title>\S.*?)\s*$")
ANY_H2 = re.compile(r"^## ")
#: A heading below level 2 that starts like a rule: it would silently not be a rule.
DEEP_RULE_HEADING = re.compile(r"^#{3,6} (?:%s)-" % "|".join(CATEGORIES))
STRUCK = re.compile(r"^~~\S.*\S~~$|^~~\S~~$")
RETIRED_VALUE = re.compile(r"^\d{4}-\d{2}-\d{2} - \S")
FIELD = re.compile(r"^- \*\*(?P<name>[A-Za-z ]+):\*\* (?P<value>\S.*?)\s*$")
EXAMPLE = re.compile(r"^(?P<label>Bad|Good):\s*\n+\s*```", re.M)

README = "README.md"


class Rule:
    def __init__(self, rule_id, title, path, line, text):
        self.id = rule_id
        self.title = title
        self.path = path
        self.line = line
        self.text = text
        self.fields = {}

    @property
    def category(self):
        return self.id.split("-", 1)[0]

    @property
    def severity(self):
        return self.fields.get("Severity", "")

    @property
    def retired(self):
        return RETIRED_FIELD in self.fields


def default_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rule_files(rules_dir):
    if not os.path.isdir(rules_dir):
        return []
    return sorted(
        name for name in os.listdir(rules_dir)
        if name.endswith(".md") and name != README
    )


def parse_file(path, errors):
    """Split one category file into rules, and return them with the file's text outside any
    rule (its preamble), whose citations are checked too. Problems go to `errors`; parsing
    carries on."""
    name = os.path.basename(path)
    category = name[:-len(".md")]
    if category not in CATEGORIES:
        errors.append(f"{name}: not a category file - expected one of "
                      f"{', '.join(c + '.md' for c in CATEGORIES)}")
        return [], ""

    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()

    rules, current, body, preamble = [], None, [], []

    def close():
        if current is not None:
            current.text = "\n".join(body).rstrip() + "\n"
            rules.append(current)

    for number, line in enumerate(lines, 1):
        if DEEP_RULE_HEADING.match(line):
            errors.append(f"{name}:{number}: a rule heading is level 2 ('## '), "
                          f"not '{line.split(' ', 1)[0]}'")
        if not ANY_H2.match(line):
            (body if current is not None else preamble).append(line)
            continue
        close()
        heading = RULE_HEADING.match(line)
        if not heading:
            errors.append(f"{name}:{number}: a level-2 heading must be '## <ID> - <title>'")
            current, body = None, []
            continue
        rule_id = heading.group("id")
        valid_id = RULE_ID.match(rule_id)
        if not valid_id:
            errors.append(f"{name}:{number}: '{rule_id}' is not <CATEGORY>-<TOPIC>-<n>")
        elif valid_id.group("topic") in RESERVED_TOPICS:
            errors.append(f"{name}:{number}: {rule_id} uses the topic "
                          f"'{valid_id.group('topic')}', reserved for spec identifiers")
        elif rule_id.split("-", 1)[0] != category:
            errors.append(f"{name}:{number}: {rule_id} belongs in "
                          f"{rule_id.split('-', 1)[0]}.md, not {name}")
        current, body = Rule(rule_id, heading.group("title"), name, number, ""), [line]
    close()

    if not rules:
        errors.append(f"{name}: a category file with no rules - a category exists once it "
                      f"has rules")
    for rule in rules:
        check_rule(rule, errors)
    return rules, "\n".join(preamble)


def check_rule(rule, errors):
    where = f"{rule.path}:{rule.line}: {rule.id}"
    for line in rule.text.splitlines():
        field = FIELD.match(line)
        if not field:
            continue
        key, value = field.group("name"), field.group("value")
        if key not in KNOWN_FIELDS:
            errors.append(f"{where}: unknown field '{key}'")
        elif key in rule.fields:
            errors.append(f"{where}: field '{key}' appears twice")
        else:
            rule.fields[key] = value

    struck = STRUCK.match(rule.title) is not None
    if rule.retired:
        if not RETIRED_VALUE.match(rule.fields[RETIRED_FIELD]):
            errors.append(f"{where}: 'Retired' must be '<YYYY-MM-DD> - <reason>'")
        if not struck:
            errors.append(f"{where}: a retired rule's title is struck through (~~title~~)")
        # The rest of a retired rule is history: kept as it stood, checked no further.
        return
    if struck:
        errors.append(f"{where}: a struck-through title needs a 'Retired' field")

    for key in REQUIRED_FIELDS:
        if key not in rule.fields:
            errors.append(f"{where}: missing field '{key}'")

    severity = rule.fields.get("Severity")
    if severity is not None and severity not in SEVERITIES:
        errors.append(f"{where}: severity '{severity}' is not one of {', '.join(SEVERITIES)}")

    check = rule.fields.get("Check")
    if check is not None:
        methods = [m.strip() for m in check.split(";")]
        if len(set(methods)) != len(methods):
            errors.append(f"{where}: a check method is named twice")
        for method in methods:
            if method == "agent":
                continue
            kind, _, tool = method.partition(":")
            if kind != "tool" or tool not in TOOL_CHECKS:
                errors.append(f"{where}: check '{method}' is not 'agent' or "
                              f"'tool:<{'|'.join(TOOL_CHECKS)}>'")

    labels = [m.group("label") for m in EXAMPLE.finditer(rule.text)]
    if labels != ["Bad", "Good"]:
        errors.append(f"{where}: needs exactly one 'Bad:' example followed by one 'Good:' "
                      f"example, each a fenced block (found: {labels or 'none'})")


def check_citations(text, where, defined, errors):
    # An id resolves to the first rule defined under it, which for a rule citing its own id is
    # the rule itself. When a second rule reuses an id, the duplicate is reported by load() and
    # its citations are checked against the first rule.
    for cited in sorted(set(CITED_ID.findall(text))):
        rule = defined.get(cited)
        if rule is None:
            errors.append(f"{where} cites {cited}, which is not defined")
        elif rule.retired:
            errors.append(f"{where} cites {cited}, which is retired")


def load(root):
    """Return (rules, errors) for the catalogue under `root`/rules. Retired rules are among the
    rules returned; `live()` filters them."""
    rules_dir = os.path.join(root, "rules")
    errors, rules, preambles = [], [], []
    files = rule_files(rules_dir)
    if not files:
        errors.append(f"{rules_dir}: no rule files - an empty catalogue checks nothing")
    for name in files:
        found, preamble = parse_file(os.path.join(rules_dir, name), errors)
        rules.extend(found)
        preambles.append((name, preamble))

    defined = {}
    for rule in rules:
        if rule.id in defined:
            other = defined[rule.id]
            errors.append(f"{rule.path}:{rule.line}: {rule.id} is already defined at "
                          f"{other.path}:{other.line}")
        else:
            defined[rule.id] = rule

    for rule in rules:
        if not rule.retired:
            check_citations(rule.text, f"{rule.path}:{rule.line}: {rule.id}", defined, errors)
    for name, preamble in preambles:
        check_citations(preamble, f"{name} (before the first rule)", defined, errors)
    return rules, errors


def live(rules):
    return [rule for rule in rules if not rule.retired]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read and validate the code rules in rules/.")
    parser.add_argument("--root", default=default_root(),
                        help="the plugin root that holds rules/ (default: this plugin)")
    parser.add_argument("--category", nargs="+", metavar="CATEGORY",
                        help=f"only these categories: {', '.join(CATEGORIES)}")
    parser.add_argument("--id", nargs="+", metavar="ID", dest="ids", help="only these rules")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="one line per rule")
    mode.add_argument("--check", action="store_true", help="validate only")
    args = parser.parse_args(argv)

    rules, errors = load(args.root)
    if errors:
        for error in errors:
            print(f"rules-catalog: {error}", file=sys.stderr)
        print(f"rules-catalog: the catalogue is invalid ({len(errors)} problem(s)); "
              f"nothing printed", file=sys.stderr)
        return 1
    if args.check:
        print(f"rules-catalog: {len(live(rules))} live rules, "
              f"{len(rules) - len(live(rules))} retired, valid")
        return 0

    selected = live(rules)
    if args.category:
        unknown = [c for c in args.category if c not in CATEGORIES]
        if unknown:
            print(f"rules-catalog: unknown category {', '.join(unknown)}; "
                  f"categories are {', '.join(CATEGORIES)}", file=sys.stderr)
            return 2
        selected = [r for r in selected if r.category in args.category]
    if args.ids:
        by_id = {r.id: r for r in rules}
        unknown = [i for i in args.ids if i not in by_id]
        retired = [i for i in args.ids if i in by_id and by_id[i].retired]
        if unknown or retired:
            if unknown:
                print(f"rules-catalog: no rule {', '.join(unknown)}", file=sys.stderr)
            if retired:
                print(f"rules-catalog: retired {', '.join(retired)}", file=sys.stderr)
            return 2
        selected = [r for r in selected if r.id in args.ids]

    if args.list:
        for rule in selected:
            print(f"{rule.id}\t{rule.severity}\t{rule.title}")
    else:
        print("\n".join(rule.text for rule in selected), end="")
    if not selected:
        print("rules-catalog: no rules match (a category with no rules yet has nothing to "
              "apply - not a pass)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
