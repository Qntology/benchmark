"""Documentation SSOT index checks and auto-sync."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.docs_ssot import lint_docs, sync_indexes  # noqa: E402


class DocsSSOT(unittest.TestCase):
    def setUp(self):
        base = ROOT / "ledger" / "evidence"
        base.mkdir(parents=True, exist_ok=True)
        self.root = Path(tempfile.mkdtemp(prefix="_test_docs_", dir=base))
        (self.root / "docs").mkdir()
        (self.root / "docs" / "README.md").write_text("# docs\n", encoding="utf-8")
        (self.root / "README.md").write_text("# root\n", encoding="utf-8")
        (self.root / "docs" / "alpha.md").write_text("# alpha\n", encoding="utf-8")
        (self.root / "docs" / "beta.md").write_text("# beta\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_lint_reports_missing_and_sync_fixes(self):
        report = lint_docs(self.root)
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["missing_docs_readme"]), 2)
        self.assertEqual(len(report["missing_root_readme"]), 2)
        fixed = sync_indexes(self.root)
        self.assertTrue(fixed["ok"])
        self.assertIn("alpha.md", (self.root / "docs" / "README.md").read_text(encoding="utf-8"))
        self.assertIn("docs/alpha.md", (self.root / "README.md").read_text(encoding="utf-8"))
        self.assertTrue(lint_docs(self.root)["ok"])

    def test_sync_is_idempotent(self):
        sync_indexes(self.root)
        first_docs = (self.root / "docs" / "README.md").read_text(encoding="utf-8")
        first_root = (self.root / "README.md").read_text(encoding="utf-8")
        sync_indexes(self.root)
        self.assertEqual(
            first_docs, (self.root / "docs" / "README.md").read_text(encoding="utf-8")
        )
        self.assertEqual(
            first_root, (self.root / "README.md").read_text(encoding="utf-8")
        )

    def test_strict_frontmatter_validation(self):
        adr = self.root / "docs" / "adr"
        adr.mkdir()
        (adr / "ADR-TEST.md").write_text("# no frontmatter\n", encoding="utf-8")
        report = lint_docs(self.root, strict=True)
        self.assertFalse(report["ok"])
        self.assertTrue(report["frontmatter_errors"])
        (adr / "ADR-TEST.md").write_text(
            "---\n"
            "doc_id: adr-test\n"
            "title: Test\n"
            "doc_type: decision\n"
            "status: active\n"
            "authority: normative\n"
            "contracts_bound: [docs/alpha.md]\n"
            "rust_crates_bound: []\n"
            "---\n\n# Test\n",
            encoding="utf-8",
        )
        sync_indexes(self.root)
        report = lint_docs(self.root, strict=True)
        self.assertTrue(report["ok"], report["frontmatter_errors"])


if __name__ == "__main__":
    unittest.main()