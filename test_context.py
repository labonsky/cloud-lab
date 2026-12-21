"""Check the handover using repository files only."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent


class ContextTests(unittest.TestCase):
    def test_milestone_status_matches_evidence_page(self):
        state = (ROOT / "STATE.md").read_text()
        rows = re.findall(
            r"^\| \[M(\d\d)\]\((docs/[^)]+)\) \| (Unverified|Pass|Fail|Blocked) \|",
            state, re.MULTILINE,
        )
        self.assertEqual([row[0] for row in rows], [f"{i:02}" for i in range(1, 7)])
        for number, path, status in rows:
            with self.subTest(page=path):
                self.assertTrue(path.startswith(f"docs/{number}-"))
                page = (ROOT / path).read_text()
                record = page.split("## Completion record")[-1]
                self.assertEqual(re.findall(r"^- Status — (.+)$", record, re.MULTILINE), [status])

    def test_context_links_and_decision_index(self):
        for name in ("README", "AGENTS", "STATE", "PROJECT", "ARCHITECTURE", "BACKLOG", "DECISIONS"):
            page = (ROOT / f"{name}.md").read_text()
            for url in re.findall(r"\]\(([^)]+)\)", page):
                if url.startswith(("https://", "http://", "#")):
                    continue
                path = url.split("#")[0]
                self.assertTrue((ROOT / path).is_file(), f"{name} links to missing {path}")
        index = (ROOT / "DECISIONS.md").read_text()
        for path in (ROOT / "decisions").glob("[0-9]*.md"):
            self.assertIn(f"({path.relative_to(ROOT).as_posix()})", index)
