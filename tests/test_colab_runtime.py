"""Colab runtime orchestration helpers (staging, env plan, phase barrier)."""

import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.runtime import (  # noqa: E402
    BROWSER_FLAGS,
    eval_worker_plan,
    phase_barrier,
    stage_from_vault,
    staging_plan,
)


class FakeProcess:
    def __init__(self, name, *, ok=True):
        self.name = name
        self.ok = ok
        self.calls = []
        self.closed = False

    def call(self, cmd, args):
        self.calls.append((cmd, args))
        return {"ok": self.ok, "result": {"status": "shutdown"}}

    def close(self):
        self.closed = True


class ColabRuntime(unittest.TestCase):
    def test_staging_plan_uses_work_for_runtime_paths(self):
        plan = staging_plan("/content/work", "/content/drive/MyDrive/vault")
        self.assertEqual(plan["env"]["PD_DATA_DIR"], str(Path("/content/work/pd_data")))
        self.assertEqual(plan["env"]["PD_MODEL_DIR"], str(Path("/content/work/models")))
        self.assertIn(str(Path("/content/work/models")), [item["to"] for item in plan["copy"]])

    def test_stage_from_vault_copies_items(self):
        base = Path(tempfile.mkdtemp(prefix="bench_stage_"))
        try:
            vault = base / "vault"
            work = base / "work"
            (vault / "models").mkdir(parents=True)
            (vault / "models" / "w.txt").write_text("weights", encoding="utf-8")
            (vault / "sccache").mkdir()
            result = stage_from_vault(vault, work, items=("models", "sccache", "eval_vault"))
            self.assertEqual(result["staged"], ["models", "sccache"])
            self.assertEqual(result["missing"], ["eval_vault"])
            self.assertTrue((work / "models" / "w.txt").is_file())
            self.assertTrue((work / "sccache").is_dir())
        finally:
            shutil.rmtree(base, ignore_errors=True)

    def test_eval_worker_plan(self):
        plan = eval_worker_plan("/content/work")
        self.assertEqual(plan["python"], "3.11")
        self.assertEqual(plan["venv"], str(Path("/content/work/.venv-eval")))
        self.assertEqual(plan["browser_flags"], list(BROWSER_FLAGS))
        self.assertIn("--no-sandbox", plan["browser_flags"])
        self.assertIn("libasound2t64", plan["commands"][1])

    def test_phase_barrier_sends_shutdown_then_runs_phase_b(self):
        events = []
        a = FakeProcess("a")
        b = FakeProcess("b")

        def phase_b():
            events.append("phase_b")
            return "judge-loaded"

        result = phase_barrier([a, b], phase_b)
        self.assertTrue(result["all_shutdown_ok"])
        self.assertEqual(result["phase_b"], "judge-loaded")
        self.assertEqual(a.calls, [("cmd_shutdown", {})])
        self.assertTrue(a.closed and b.closed)
        self.assertEqual(events, ["phase_b"])

    def test_phase_barrier_blocks_phase_b_on_failed_shutdown(self):
        called = []

        def phase_b():
            called.append(True)
            return "should-not-run"

        result = phase_barrier([FakeProcess("a", ok=False)], phase_b)
        self.assertFalse(result["all_shutdown_ok"])
        self.assertIsNone(result["phase_b"])
        self.assertFalse(called)

    def test_colab_notebooks_valid_json_no_outputs_no_secrets_defaults(self):
        expected = [
            "00_preflight.ipynb",
            "01_bootstrap.ipynb",
            "02_mind2web2_shard.ipynb",
            "03_online_mind2web_shard.ipynb",
            "04_aggregate.ipynb",
            "05_candle_gpu_backend.ipynb",
        ]
        secret_patterns = [
            re.compile(r"sk-[A-Za-z0-9_\-]{12,}"),
            re.compile(r"hf_[A-Za-z0-9]{12,}"),
        ]
        texts = {}
        for filename in expected:
            path = ROOT / "notebooks" / filename
            self.assertTrue(path.is_file(), filename)
            notebook = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(notebook["nbformat"], 4)
            self.assertTrue(notebook["cells"], filename)
            cell_text = []
            for cell in notebook["cells"]:
                self.assertIn(cell["cell_type"], {"markdown", "code"})
                if cell["cell_type"] == "code":
                    self.assertEqual(cell.get("outputs"), [], filename)
                    self.assertIsNone(cell.get("execution_count"), filename)
                source = "".join(cell.get("source", []))
                for pattern in secret_patterns:
                    self.assertIsNone(pattern.search(source), filename)
                cell_text.append(source)
            texts[filename] = "\n".join(cell_text)

        self.assertIn("L4", texts["00_preflight.ipynb"])
        self.assertIn("A100-40GB", texts["00_preflight.ipynb"])
        self.assertIn("A100-80GB", texts["00_preflight.ipynb"])
        self.assertIn("Pro+ H100", texts["00_preflight.ipynb"])
        self.assertIn("standard_runtime", texts["00_preflight.ipynb"])

        self.assertIn("EXECUTE = False", texts["01_bootstrap.ipynb"])
        self.assertIn("execute=EXECUTE", texts["01_bootstrap.ipynb"])
        self.assertNotIn("execute=True", texts["01_bootstrap.ipynb"])
        self.assertIn("patches=PATCHES", texts["01_bootstrap.ipynb"])

        self.assertIn("run_scorer_shard", texts["02_mind2web2_shard.ipynb"])
        self.assertIn("execute=False", texts["02_mind2web2_shard.ipynb"])
        self.assertIn("build_write_interception_config", texts["03_online_mind2web_shard.ipynb"])
        self.assertIn("validate_online_mind2web_artifact", texts["03_online_mind2web_shard.ipynb"])
        self.assertIn("execute=False", texts["03_online_mind2web_shard.ipynb"])
        self.assertIn("promote_run_checkpoint", texts["04_aggregate.ipynb"])
        self.assertIn("package_submission_zip", texts["04_aggregate.ipynb"])
        self.assertIn("package_verified_submission", texts["04_aggregate.ipynb"])
        self.assertIn("run_candle_accel_check", texts["05_candle_gpu_backend.ipynb"])


if __name__ == "__main__":
    unittest.main()
