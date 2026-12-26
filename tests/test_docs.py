"""The documents: every link between them leads somewhere, and the guide's calendar says what the rules do."""

from collections import Counter
from pathlib import Path
import re
import unittest

from branch import Branch


ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = [path for folder in (ROOT, ROOT / "docs", ROOT / "integration") for path in sorted(folder.glob("*.md"))]


def prose(path):
    """The text without its fenced code, in which a bracket is no link and a # no heading."""
    return re.sub(r"(?ms)^ *```.*?^ *```$", "", path.read_text(encoding="utf-8"))


def headings(path):
    """The names under which GitHub finds the headings of a document. The second of the same name gets a -1."""
    found, seen = [], Counter()
    for title in re.findall(r"(?m)^#+ +(.+?) *$", prose(path)):
        title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title).lower()
        name = re.sub(r"[^\w\- ]", "", title).replace(" ", "-")
        found.append(f"{name}-{seen[name]}" if seen[name] else name)
        seen[name] += 1
    return found


def table(path, title):
    """The rows of the first table below a heading, each as a list of cells."""
    part = re.split(r"(?m)^#+ ", prose(path).split(f"\n## {title}\n", 1)[1])[0]
    lines = [line.strip() for line in part.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in line[1:-1].split("|")] for line in lines[2:]]


class DocumentTests(unittest.TestCase):
    def test_every_link_between_the_documents_leads_somewhere(self):
        for path in DOCUMENTS:
            for target in re.findall(r"\]\(([^)\s]+)\)", prose(path)):
                if re.match("[a-z]+:", target):
                    continue  # A page on the web
                with self.subTest(path.name, target=target):
                    name, _, part = target.partition("#")
                    to = (path.parent / name).resolve() if name else path
                    self.assertTrue(to.is_file())
                    if part:
                        self.assertIn(part, headings(to))

    def test_the_calendar_of_a_full_robbery_is_that_of_the_rules(self):
        rows = table(ROOT / "docs" / "BRANCH.md", "After a full robbery")
        town = Branch()
        town.take(town.vault)
        for day, sword, _, rack, late, inn, _ in rows[1:]:  # The first row is the evening before
            with self.subTest(day=day):
                town.advance_to(24 * (int(day) - 1) + 11)
                self.assertEqual([sword, rack, late], [f"{town.sword_at}%", str(town.forge_sword), str(town.backlog)])
                town.advance_to(24 * (int(day) - 1) + 20)
                self.assertEqual(inn, str(town.inn))
        self.assertEqual(rows[-1][1], "100%")


if __name__ == "__main__":
    unittest.main()
