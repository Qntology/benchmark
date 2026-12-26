"""Documentation SSOT index checks and auto-sync."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import docs_ssot  # noqa: E402
from benchloop.docs_ssot import _auto_index_paths, lint_docs, sync_indexes  # noqa: E402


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

    def test_auto_index_discovers_new_disk_document_without_existing_link(self):
        sync_indexes(self.root)
        gamma = self.root / "docs" / "gamma.md"
        gamma.write_text("# gamma\n", encoding="utf-8")

        disk_paths = _auto_index_paths(
            (self.root / "docs" / "README.md").read_text(encoding="utf-8"),
            self.root / "docs",
            self.root,
        )
        self.assertIn(gamma.resolve(), [path.resolve() for path in disk_paths])

        report = sync_indexes(self.root)
        self.assertTrue(report["ok"])
        self.assertIn(
            "docs/gamma.md",
            (self.root / "README.md").read_text(encoding="utf-8"),
        )
        self.assertIn(
            "gamma.md",
            (self.root / "docs" / "README.md").read_text(encoding="utf-8"),
        )

    def test_historical_snapshot_is_not_part_of_active_index(self):
        archive = self.root / "docs" / "archive"
        archive.mkdir(parents=True)
        snapshot = archive / "OLD.md"
        snapshot.write_text(
            "---\n"
            "doc_id: old\n"
            "title: Old\n"
            "doc_type: archive_log\n"
            "status: historical_baseline\n"
            "authority: historical_snapshot\n"
            "---\n\n# Old\n",
            encoding="utf-8",
        )
        report = sync_indexes(self.root)
        self.assertTrue(report["ok"], report)
        self.assertNotIn("OLD.md", (self.root / "README.md").read_text(encoding="utf-8"))
        self.assertEqual(lint_docs(self.root, strict=True)["frontmatter_errors"], [])

        snapshot.write_text("# Old without authority\n", encoding="utf-8")
        errors = lint_docs(self.root, strict=True)["frontmatter_errors"]
        self.assertTrue(any(item["path"] == "docs/archive/OLD.md" for item in errors))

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

    def test_a_list_below_its_key_is_read(self):
        """It was read as an empty text, so a contract that is not there was never missed."""
        meta = docs_ssot._frontmatter("---\ndoc_id: a\ncontracts_bound:\n  - contracts/one.json\n  - \"contracts/two.json\"\nauthors: [x, y]\nempty:\ntitle: T\n---\n")
        self.assertEqual(meta, {"doc_id": "a", "contracts_bound": ["contracts/one.json", "contracts/two.json"], "authors": ["x", "y"], "empty": "", "title": "T"})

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

    def test_date_suffixed_doc_outside_archive_requires_active_normative(self):
        report_doc = self.root / "docs" / "REPORT_2026-12-22.md"
        report_doc.write_text("# Report\n", encoding="utf-8")
        sync_indexes(self.root)
        report = lint_docs(self.root)
        self.assertFalse(report["ok"])
        self.assertEqual(
            [item["path"] for item in report["date_report_errors"]],
            ["docs/REPORT_2026-12-22.md"],
        )

        report_doc.write_text(
            "---\n"
            "doc_id: report-2026-12-22\n"
            "title: Report\n"
            "doc_type: reference\n"
            "status: active\n"
            "authority: normative\n"
            "---\n\n# Report\n",
            encoding="utf-8",
        )
        report = lint_docs(self.root)
        self.assertEqual(report["date_report_errors"], [])
        self.assertTrue(report["ok"], report)

        report_doc.write_text(
            "---\n"
            "doc_id: report-2026-12-22\n"
            "title: Report\n"
            "doc_type: reference\n"
            "status: historical_baseline\n"
            "authority: non_normative\n"
            "---\n\n# Report\n",
            encoding="utf-8",
        )
        report = lint_docs(self.root)
        self.assertFalse(report["ok"])
        errors = report["date_report_errors"]
        self.assertEqual({item["path"] for item in errors}, {"docs/REPORT_2026-12-22.md"})
        self.assertTrue(any("authority" in item["error"] for item in errors))
        self.assertTrue(any("status" in item["error"] for item in errors))

        report_doc.write_text(
            "---\n"
            "doc_id: report-2026-12-22\n"
            "title: Report\n"
            "doc_type: reference\n"
            "status: active\n"
            "authority: normative\n"
            "---\n\n# Report\n",
            encoding="utf-8",
        )
        archive = self.root / "docs" / "archive" / "runs_2026_12"
        archive.mkdir(parents=True)
        (archive / "OLD_RUN_2026-12-22.md").write_text("# old\n", encoding="utf-8")
        sync_indexes(self.root)
        report = lint_docs(self.root)
        self.assertEqual(report["date_report_errors"], [])
        self.assertTrue(report["ok"], report)

    def test_adapter_symmetry_requires_colab_entrypoint(self):
        adapters = self.root / "contracts" / "adapters"
        adapters.mkdir(parents=True)
        adapter = adapters / "demo_v1.json"
        adapter.write_text(
            json.dumps({"binary_default": "../demo/target/release/demo.exe"}),
            encoding="utf-8",
        )
        sync_indexes(self.root)
        report = lint_docs(self.root)
        self.assertFalse(report["ok"])
        self.assertEqual(
            [item["path"] for item in report["adapter_symmetry_errors"]],
            ["contracts/adapters/demo_v1.json"],
        )

        adapter.write_text(
            json.dumps(
                {
                    "binary_default": "../demo/target/release/demo.exe",
                    "platform_entrypoints": {
                        "windows_host_wddm_4g": "../demo/target/release/demo.exe",
                        "colab_linux_x86_64_cuda": {
                            "path": "../demo/target/release/demo",
                            "status": "planned",
                        },
                    },
                }
            ),
            encoding="utf-8",
        )
        report = lint_docs(self.root)
        self.assertEqual(report["adapter_symmetry_errors"], [])
        self.assertTrue(report["ok"], report)

    def test_runbook_windows_reference_requires_nearby_colab_or_linux(self):
        runbooks = self.root / "docs" / "runbooks"
        runbooks.mkdir(parents=True)
        runbook = runbooks / "SETUP.md"
        runbook.write_text(
            "# Setup\n\nRun scripts/setup.ps1 on the host.\n", encoding="utf-8"
        )
        sync_indexes(self.root)
        report = lint_docs(self.root)
        self.assertFalse(report["ok"])
        self.assertTrue(
            any(
                item["path"] == "docs/runbooks/SETUP.md"
                for item in report["adapter_symmetry_errors"]
            )
        )

        runbook.write_text(
            "# Setup\n\n"
            "Windows host: run scripts/setup.ps1.\n\n"
            "Colab Linux: run scripts/setup.sh instead.\n",
            encoding="utf-8",
        )
        report = lint_docs(self.root)
        self.assertEqual(report["adapter_symmetry_errors"], [])
        self.assertTrue(report["ok"], report)


if __name__ == "__main__":
    unittest.main()
