"""Documentation SSOT index checks and auto-sync."""

import json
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
        self.assertEqual(report["pin_errors"], [])

    def test_duplicate_auto_index_entries_are_reported(self):
        sync_indexes(self.root)
        for readme in (self.root / "docs" / "README.md", self.root / "README.md"):
            text = readme.read_text(encoding="utf-8")
            line = next(
                item
                for item in text.splitlines()
                if item.startswith("- [") and "alpha.md" in item
            )
            readme.write_text(text.replace(line, line + "\n" + line, 1), encoding="utf-8")
        report = lint_docs(self.root)
        self.assertFalse(report["ok"])
        self.assertIn("docs/alpha.md", report["duplicate_docs_readme"])
        self.assertIn("docs/alpha.md", report["duplicate_root_readme"])

    def test_generated_view_hash_mismatch_and_missing(self):
        ledger = self.root / "ledger"
        ledger.mkdir()
        (ledger / "loop_cards.jsonl").write_text(
            json.dumps({"ledger_hash": "abc123"}) + "\n", encoding="utf-8"
        )
        generated = self.root / "docs" / "generated"
        generated.mkdir()
        (generated / "README.md").write_text("# generated\n", encoding="utf-8")
        view = generated / "STATUS_AND_WIP.md"
        view.write_text("# view\n", encoding="utf-8")
        report = lint_docs(self.root)
        errors = {item["path"]: item["error"] for item in report["generated_view_errors"]}
        self.assertIn("missing source_ledger_tip_sha256", errors["docs/generated/STATUS_AND_WIP.md"])

        view.write_text("# view\nsource_ledger_tip_sha256: deadbeef\n", encoding="utf-8")
        report = lint_docs(self.root)
        self.assertTrue(
            any(
                "mismatch" in item["error"]
                for item in report["generated_view_errors"]
            )
        )

        sync_indexes(self.root)
        view.write_text("# view\nsource_ledger_tip_sha256: abc123\n", encoding="utf-8")
        report = lint_docs(self.root)
        self.assertEqual(report["generated_view_errors"], [])

    def test_generated_view_genesis_when_ledger_empty(self):
        generated = self.root / "docs" / "generated"
        generated.mkdir()
        view = generated / "LEDGER_RUN_SUMMARY.md"
        view.write_text("# view\nsource_ledger_tip_sha256: GENESIS\n", encoding="utf-8")
        report = lint_docs(self.root)
        self.assertEqual(report["generated_view_errors"], [])

    def test_dimensional_confusion_gate(self):
        contracts = self.root / "contracts"
        contracts.mkdir()
        contract = contracts / "local_scoring_bad.json"
        contract.write_text(
            json.dumps(
                {
                    "schema": "benchmark_local_scoring_v1",
                    "leaderboard_comparison_allowed": True,
                    "gate_rule": "qualified = local_qualification_score >= target_value",
                    "suites": {"x": {"target_value": 30.0}},
                }
            ),
            encoding="utf-8",
        )
        sync_indexes(self.root)
        report = lint_docs(self.root)
        self.assertFalse(report["ok"])
        self.assertTrue(report["dimensional_confusion_errors"])

        contract.write_text(
            json.dumps(
                {
                    "schema": "benchmark_local_scoring_v1",
                    "leaderboard_comparison_allowed": False,
                    "gate_rule": (
                        "L0_PRECOND: precondition_complete = "
                        "(local_qualification_score >= 100.0); "
                        "leaderboard comparison is forbidden"
                    ),
                    "suites": {"x": {"target_value": None, "target_metric": None}},
                }
            ),
            encoding="utf-8",
        )
        report = lint_docs(self.root)
        self.assertEqual(report["dimensional_confusion_errors"], [])
        self.assertTrue(report["ok"])


if __name__ == "__main__":
    unittest.main()