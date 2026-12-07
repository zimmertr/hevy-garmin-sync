"""NOTICES.md credits every package the image installs directly, at its pinned version."""

import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# A row of the "Bundled in the image" table: | [name](url) | version | license |
ROW = re.compile(r"^\| \[([^\]]+)\]\([^)]*\) \| (\S+) \| [^|]+ \|$", re.M)


def pins() -> dict[str, str]:
    found = {}
    for line in (REPO / "requirements.in").read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line and not line.startswith("-"):
            name, _, version = line.partition("==")
            found[name.split("[", 1)[0].lower()] = version
    return found


class NoticesTest(unittest.TestCase):
    def test_the_table_matches_requirements_in(self) -> None:
        text = (REPO / "NOTICES.md").read_text()
        bundled = text.split("## Bundled in the image", 1)
        self.assertEqual(len(bundled), 2, "NOTICES.md has no 'Bundled in the image' section")
        rows = {name.lower(): version for name, version in ROW.findall(bundled[1])}
        expected = pins()
        self.assertTrue(expected, "requirements.in names no pins; the parser stopped matching")
        self.assertEqual(rows, expected)

    def test_renovate_moves_every_row_with_its_pin(self) -> None:
        # Renovate's pip-compile manager moves the pin and both locks and knows
        # nothing of this table, so the test above failed its PR until a rule
        # read the rows too (record 0014). The rule must read each row under the
        # pin's own name, or its edit lands on a branch of its own.
        config = json.loads((REPO / ".github" / "renovate.json").read_text())
        managers = [
            manager
            for manager in config["customManagers"]
            if any(re.compile(p.strip("/")).search("NOTICES.md") for p in manager["managerFilePatterns"])
        ]
        self.assertEqual(len(managers), 1, "one Renovate rule reads NOTICES.md")
        self.assertEqual(managers[0]["datasourceTemplate"], "pypi")
        # Renovate writes a named group as (?<name>...), Python as (?P<name>...).
        (pattern,) = (re.compile(s.replace("(?<", "(?P<")) for s in managers[0]["matchStrings"])
        # Renovate matches over the whole file, not only the table's section.
        text = (REPO / "NOTICES.md").read_text()
        read = {found.group("depName"): found.group("currentValue") for found in pattern.finditer(text)}
        self.assertEqual(read, pins())


if __name__ == "__main__":
    unittest.main()
