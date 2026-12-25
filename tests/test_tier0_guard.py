"""Tier 0 air-gap and adapter binary guards."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.tier0_guard import check_adapter_binaries, check_tier0  # noqa: E402


class Tier0Guard(unittest.TestCase):
    def test_tier0_airgap(self):
        report = check_tier0()
        self.assertTrue(report["ok"], report)
        names = {check["name"] for check in report["checks"]}
        self.assertIn("root_manifest_has_no_tier1_deps", names)
        self.assertIn("tier0_crates_have_no_tier1_deps", names)

    def test_adapter_binaries_present(self):
        report = check_adapter_binaries()
        self.assertEqual(
            {check["name"] for check in report["checks"]},
            {"logis-center", "louis-vision"},
        )
        if not report["ok"]:
            self.skipTest("not built: " + ", ".join(check["path"] for check in report["checks"] if not check["ok"]))


if __name__ == "__main__":
    unittest.main()