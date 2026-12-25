from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.bridge.premium_discount import PremiumDiscountBridge, make_runnable_copy  # noqa: E402
from benchloop.bridge.logis_center import LogisCenterBridge  # noqa: E402
from benchloop.bridge.louis_vision import LouisVisionBridge  # noqa: E402
from benchloop.bridge.process import BridgeTimeout, JsonLineProcess  # noqa: E402
from benchloop.bridge.routing import find_routes, load_routing, suite_routes, validate_routing  # noqa: E402
from benchloop.bridge.specs import ADAPTER_FILES, load_adapter_spec, validate_adapter_spec  # noqa: E402
from benchloop.capabilities import (  # noqa: E402
    load_capability_taxonomy,
    routes_for_task,
    task_capability_tags,
)
from benchloop.ledger import append_card, read_cards, verify_chain  # noqa: E402
from benchloop.loop_plan import build_loop_plan  # noqa: E402
from benchloop.loop_record import build_loop_card, evaluate_gate  # noqa: E402
from benchloop.results import append_result, read_results  # noqa: E402
from benchloop.scorer import load_scorer_registry, missing_requirements, render_scorer_command  # noqa: E402
from benchloop.loopcard import validate_loop_card  # noqa: E402
from benchloop.leaderboard import (  # noqa: E402
    _best_official,
    leaderboard_report,
    load_targets,
    read_leaderboard_loops,
)
from benchloop.local_scoring import (  # noqa: E402
    local_qualification_report,
    read_local_qualifications,
)
from benchloop.conversation_judge import (  # noqa: E402
    conversation_judge_summary,
    read_judgments,
    score_tree,
    tree_leaf_stats,
)
from benchloop.local_deterministic import (  # noqa: E402
    deterministic_report,
    read_deterministic_scores,
)
from benchloop.task_list import (  # noqa: E402
    read_task_list_coverage,
    task_list_coverage,
    task_list_items,
)
from benchloop.manifest import load_manifests, suite_status, validate_manifest  # noqa: E402
from benchloop.nn_scenarios import (  # noqa: E402
    expand_not_claimed,
    load_registry,
    verify_registry,
)
from benchloop.procedure import (  # noqa: E402
    PROCEDURE_ORDER,
    read_procedure_runs,
    run_suite,
)
from benchloop.scenarios import load_scenarios  # noqa: E402
from benchloop.tasks import catalog_counts, load_catalog  # noqa: E402


def sample_card(**overrides):
    card = {
        "loop_id": "TEST-L01",
        "suite": "mind2web2",
        "validation_track": "D",
        "owner_layer": "SCORE",
        "situation_topology": "test_topology",
        "hypothesis": "test hypothesis",
        "lever_ids": ["LE-09"],
        "changed_component": "test component",
        "eval_slice": {"name": "dev10"},
        "primary_metric": "official_final_score",
        "scoring_mode": "native_official",
        "gate": {"result": "pending"},
        "ledger_prev": "GENESIS",
        "ledger_hash": "",
    }
    card.update(overrides)
    return card
from benchloop.task_list import MIND2WEB2_REPO  # noqa: E402
from benchloop.tier0_guard import check_adapter_binaries  # noqa: E402

# What some tests need besides this repository. Without it they are skipped with the reason, so that a red test always means a fault.
needs_adapters = unittest.skipUnless(check_adapter_binaries()["ok"], "the bench adapters of logis-center and louis-vision are not built in the checkouts next to this one")
needs_mind2web2 = unittest.skipUnless(MIND2WEB2_REPO.is_dir(), f"the public Mind2Web-2 checkout is not at {MIND2WEB2_REPO} (BENCHLOOP_MIND2WEB2_ROOT)")


def not_on_this_machine(row):
    """Files outside this repository that the failed checks of a suite looked for. Any other failure stays a failure."""
    failed = [check["evidence"] for check in row["checks"] if not check["passed"]]
    paths = [Path(str(evidence.get("script") or evidence.get("dir") or ROOT)) for evidence in failed]
    return sorted(map(str, paths)) if paths and all(not path.exists() and ROOT not in path.parents for path in paths) else []



class TestManifests(unittest.TestCase):
    def test_load_and_validate(self):
        manifests = load_manifests()
        self.assertIn("mind2web2", manifests)
        self.assertIn("osworld-local", manifests)
        self.assertEqual(len(manifests), 5)
        for name, manifest in manifests.items():
            self.assertEqual(validate_manifest(manifest), [], name)

    def test_suite_status(self):
        rows = suite_status()
        self.assertEqual(rows[0]["suite"], "mind2web2")
        self.assertTrue(any(r["suite"] == "osworld-local" and r["official"] is False for r in rows))

    def test_scenarios(self):
        scenarios = load_scenarios()
        self.assertEqual(len(scenarios), 7)
        self.assertEqual(scenarios[0]["id"], "OSWL-01")

    def test_task_catalogs(self):
        self.assertEqual(
            catalog_counts(),
            {"mind2web2": 10, "online-mind2web": 300, "osworld-v2.1": 108, "minecraft": 12},
        )
        osworld = load_catalog("osworld-v2.1")
        self.assertEqual(osworld["task_count"], 108)
        self.assertEqual(osworld["offline_count"], 82)
        self.assertEqual(len(osworld.get("offline_tasks", [])), 82)


class TestLoopCard(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate_loop_card(sample_card()), [])

    def test_scoring_mode_consistency(self):
        card = sample_card(suite="osworld-local", scoring_mode="native_official")
        self.assertTrue(any("internal_scenario" in error for error in validate_loop_card(card)))

    def test_one_lever(self):
        card = sample_card(lever_ids=["LE-09", "LE-05"])
        self.assertTrue(any("exactly one lever" in error for error in validate_loop_card(card)))


class TestLedger(unittest.TestCase):
    def test_append_and_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "loop_cards.jsonl"
            first = append_card(sample_card(loop_id="TEST-L01"), path)
            second = append_card(sample_card(loop_id="TEST-L02", gate={"result": "promoted"}), path)
            self.assertEqual(first["ledger_prev"], "GENESIS")
            self.assertEqual(second["ledger_prev"], first["ledger_hash"])
            cards = read_cards(path)
            self.assertEqual(len(cards), 2)
            self.assertEqual(verify_chain(cards), [])
            cards[0]["hypothesis"] = "tampered"
            self.assertTrue(verify_chain(cards))


class TestBridge(unittest.TestCase):
    def test_jsonl_roundtrip(self):
        fixture = Path(__file__).with_name("fake_jsonl_child.py")
        proc = JsonLineProcess([sys.executable, "-u", str(fixture)], default_timeout=10)
        proc.start()
        try:
            response = proc.call("echo", {"x": 1})
            self.assertTrue(response["ok"])
            self.assertEqual(response["result"], {"x": 1})
            failure = proc.call("fail")
            self.assertFalse(failure["ok"])
            self.assertEqual(failure["error"]["kind"], "test")
        finally:
            proc.close()

    def test_timeout(self):
        fixture = Path(__file__).with_name("fake_jsonl_child.py")
        proc = JsonLineProcess([sys.executable, "-u", str(fixture)], default_timeout=10)
        proc.start()
        try:
            with self.assertRaises(BridgeTimeout):
                proc.call("sleep", {"seconds": 1.0}, timeout=0.05)
        finally:
            proc.close()

    def test_premium_discount_env(self):
        bridge = PremiumDiscountBridge(binary="fake.exe", model_dir="model", data_dir="data", device="cuda")
        self.assertEqual(bridge.env["PD_MODEL_DIR"], "model")
        self.assertEqual(bridge.env["PD_DATA_DIR"], "data")
        self.assertEqual(bridge.env["PD_SERVER_URL"], "http://127.0.0.1:18787")
        self.assertEqual(bridge.env["PD_DEVICE"], "cuda")

    def test_routing_matrix(self):
        routing = load_routing()
        self.assertEqual(validate_routing(routing), [])
        self.assertEqual(set(routing["suites"]), set(load_manifests()))
        oswl = suite_routes("osworld-local")
        self.assertTrue(
            any(route["project"] == "premium-discount" and route["interface"] == "jsonl_stdin" for route in oswl)
        )
        self.assertTrue(find_routes("osworld-local", lever="LE-04"))

    def test_adapter_specs(self):
        for project in ADAPTER_FILES:
            spec = load_adapter_spec(project)
            self.assertEqual(validate_adapter_spec(spec), [], project)
            self.assertEqual(spec["project"], project)

    def test_planned_adapter_clients(self):
        fixture = Path(__file__).with_name("fake_jsonl_child.py")
        logis = LogisCenterBridge(
            binary=sys.executable, extra_args=("-u", str(fixture)), default_timeout=10
        )
        logis.start()
        try:
            response = logis.search_scope("query", top_k=3)
            self.assertEqual(response["result"], {"query": "query", "top_k": 3})
            response = logis.perforate_text("hello")
            self.assertEqual(response["result"], {"text": "hello", "max_ratio": 0.65})
        finally:
            logis.close()

        vision = LouisVisionBridge(
            binary=sys.executable, extra_args=("-u", str(fixture)), default_timeout=10
        )
        vision.start()
        try:
            response = vision.embed_text("hello")
            self.assertEqual(response["result"], {"text": "hello", "role": "document"})
            response = vision.perforate_text("hello")
            self.assertEqual(response["result"], {"text": "hello", "max_ratio": 0.65})
        finally:
            vision.close()

    def test_capability_matching(self):
        self.assertIn("vision", load_capability_taxonomy()["capabilities"])
        self.assertEqual(task_capability_tags("mind2web2", "ad_patent"), ["nl_search", "doc_preprocess"])
        ids = {route["id"] for route in routes_for_task("mind2web2", "ad_patent")}
        self.assertTrue({"MW2-RUST-01", "MW2-RUST-02"} <= ids)
        oswl_ids = {route["id"] for route in routes_for_task("osworld-local", "OSWL-03")}
        self.assertIn("OSWL-RUST-02", oswl_ids)

    def test_loop_plan(self):
        plan = build_loop_plan("mind2web2", "ad_patent")
        self.assertIn("LE-04", plan["levers"])
        self.assertIn("LE-03", plan["levers"])
        self.assertEqual(plan["owner_layers"], ["OBS"])

    def test_results_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "task_results.jsonl"
            append_result({"run_id": "r1", "status": "passed"}, path)
            append_result({"run_id": "r2", "status": "failed"}, path)
            self.assertEqual([row["run_id"] for row in read_results(path)], ["r1", "r2"])

    def test_make_runnable_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "fake.exe"
            src.write_bytes(b"exe")
            dst = make_runnable_copy(src, dest_dir=Path(tmp) / "bin")
            self.assertTrue(dst.exists())
            self.assertEqual(dst.read_bytes(), b"exe")

    def test_scorer_registry(self):
        registry = load_scorer_registry()
        self.assertEqual(set(registry["suites"]), set(load_manifests()))
        command = render_scorer_command(
            "mind2web2",
            agent_name="pd_local",
            task_id="ad_patent",
            env={},
        )
        self.assertEqual(
            command[:8],
            ["uv", "run", "python", "run_eval.py", "--agent_name", "pd_local", "--task_id", "ad_patent"],
        )
        for flag in (
            "--answer_folder",
            "--eval_scripts_root",
            "--eval_results_root",
            "--cache_root",
            "--eval_version",
        ):
            self.assertIn(flag, command)
        self.assertEqual(command[command.index("--eval_version") + 1], "2025_10_23")
        mind2web2 = registry["suites"]["mind2web2"]
        if os.name == "nt":
            self.assertEqual(mind2web2["cwd"], "C:\\Users\\HP\\bench\\Mind2Web-2")
        self.assertIn("OPENAI_API_KEY", missing_requirements("mind2web2", env={}))
        online = render_scorer_command(
            "online-mind2web",
            agent_name="pd_local",
            task_id="b7258ee0",
            context={"api_key": "test-key"},
        )
        self.assertTrue(online[0].endswith("python.exe"))
        self.assertIn("Online-Mind2Web", online[0])
        self.assertIn("WebJudge_Online_Mind2Web_eval", online)
        self.assertIn("gpt-6-luna", online)
        self.assertIn("OPENAI_API_KEY", missing_requirements("online-mind2web", env={}))

    def test_loop_record(self):
        result = {
            "run_id": "oswl01-test",
            "suite": "osworld-local",
            "task_id": "OSWL-01",
            "route_id": "OSWL-RUST-01",
            "project": "premium-discount",
            "lever_ids": ["LE-13"],
            "owner_layer": "HARNESS",
            "status": "passed",
            "score": 1.0,
            "metric": "internal_scenario_pass",
            "scoring_mode": "internal_scenario",
        }
        card = build_loop_card(
            result,
            loop_id="TEST-L01",
            hypothesis="h",
            changed_component="c",
            situation_topology="t",
            gate_result="promoted",
        )
        self.assertEqual(validate_loop_card(card), [])
        self.assertEqual(card["project"], "premium-discount")
        self.assertEqual(evaluate_gate(0.0, 0.0), "rejected")
        self.assertEqual(evaluate_gate(0.0, 0.5), "promoted")


class TestNNScenarios(unittest.TestCase):
    def test_registry_families(self):
        registry = load_registry()
        by_id = {family["id"]: family for family in registry["families"]}
        self.assertEqual(
            list(by_id),
            ["CNN", "CL-SD", "CL-OVF", "CN3", "AC", "MC", "LV-VNN", "SD-NN"],
        )
        self.assertEqual(by_id["CNN"]["cases_total"], 48)
        self.assertEqual(by_id["CNN"]["cases_claimed"], 4)
        self.assertEqual(by_id["MC"]["cases_claimed"], 0)
        self.assertEqual(by_id["MC"]["cases_total"], 12)
        self.assertEqual(by_id["LV-VNN"]["cases_claimed"], 18)
        self.assertEqual(by_id["SD-NN"]["cases_claimed"], 12)

    def test_expand_not_claimed(self):
        self.assertEqual(
            expand_not_claimed(["CNN-01..CNN-03"], "CNN"),
            ["CNN-01", "CNN-02", "CNN-03"],
        )
        expanded = expand_not_claimed(
            ["CNN-01..CNN-35", "CNN-37..CNN-42", "CNN-45..CNN-47"], "CNN"
        )
        self.assertEqual(len(expanded), 44)

    def test_verify_registry(self):
        report = verify_registry()
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(len(report["families"]), 8)
        # known owner path drift (CN3-TEAM-05/07) is recorded, not silently ignored
        self.assertEqual(len(report["warnings"]), 2)

    def test_verify_detects_drift(self):
        registry = load_registry()
        broken = json.loads(json.dumps(registry))
        broken["families"][0]["cases_claimed"] = 99
        self.assertFalse(verify_registry(broken)["ok"])


class TestProcedure(unittest.TestCase):
    def test_order(self):
        self.assertEqual(
            PROCEDURE_ORDER,
            ["mind2web2", "online-mind2web", "osworld-v2.1", "osworld-local", "minecraft"],
        )

    @needs_adapters
    def test_blocked_and_design_only(self):
        osw = run_suite("osworld-v2.1")
        self.assertEqual(osw["outcome"], "local_scenarios_executed")
        self.assertIsNone(osw["blocked_reason"])
        local_step = [
            s for s in osw["steps"] if s["name"] == "local_public_showcase_scenarios"
        ][0]
        self.assertEqual(local_step["status"], "passed")
        self.assertFalse(local_step["detail"]["official"])
        self.assertIsNone(local_step["detail"]["official_score"])
        minecraft = run_suite("minecraft")
        self.assertEqual(minecraft["outcome"], "local_sim_executed")
        self.assertNotIn("score", minecraft)
        baseline = [s for s in minecraft["steps"] if s["name"] == "minecraft_like_local_sim_baseline"][0]
        self.assertEqual(baseline["status"], "passed")
        self.assertFalse(baseline["detail"]["official"])
        self.assertIsNone(baseline["detail"]["official_score"])

    def test_procedure_record(self):
        runs = read_procedure_runs()
        self.assertTrue(runs)
        last = runs[-1]
        self.assertEqual(last["order"], PROCEDURE_ORDER)
        self.assertTrue(last["nn_registry_ok"])
        self.assertEqual([s["suite"] for s in last["suites"]], PROCEDURE_ORDER)
        self.assertTrue(last["all_local_tracks_passed"])
        self.assertTrue(all(s["local_track_passed"] for s in last["suites"]))

    @needs_adapters
    def test_online_mind2web_scorer_registered(self):
        suite = run_suite("online-mind2web")
        preflight = [s for s in suite["steps"] if s["name"] == "official_scorer_preflight"][0]
        self.assertTrue(preflight["detail"]["script_exists"])
        self.assertEqual(preflight["detail"]["judge_model"], "gpt-6-luna")
        self.assertEqual(suite["outcome"], "local_scenarios_executed")
        local_step = [s for s in suite["steps"] if s["name"] == "local_reference_replay"][0]
        self.assertEqual(local_step["status"], "passed")
        self.assertEqual(local_step["detail"]["passed"], 158)
        self.assertFalse(local_step["detail"]["official"])

    @needs_adapters
    def test_mind2web2_local_subset_track(self):
        suite = run_suite("mind2web2")
        self.assertEqual(suite["outcome"], "local_subset_target_met")
        local_step = [s for s in suite["steps"] if s["name"] == "local_calibrated_dev4"][0]
        self.assertEqual(local_step["status"], "passed")
        self.assertEqual(local_step["detail"]["metrics"]["pass3"], 1.0)


class TestLeaderboard(unittest.TestCase):
    def test_targets(self):
        targets = load_targets()["suites"]
        self.assertEqual(
            set(targets),
            {"mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"},
        )
        self.assertEqual(targets["mind2web2"]["leader"]["value"], 0.305)
        self.assertEqual(targets["online-mind2web"]["leader"]["value"], 75.3)
        self.assertEqual(targets["osworld-v2.1"]["leader"]["value"], 44.33)
        self.assertEqual(targets["minecraft"]["leader"]["value"], 30.0)

    def test_report_without_official_score(self):
        rows = leaderboard_report()
        self.assertEqual(
            [row["suite"] for row in rows],
            ["mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"],
        )
        for row in rows:
            self.assertIsNone(row["our_best"])
            self.assertIsNone(row["gap"])
            self.assertEqual(row["state"], "no_official_score")

    def test_best_official_ignores_non_official(self):
        rows = [
            {"suite": "mind2web2", "official": False, "score": 0.9, "run_id": "x"},
            {"suite": "mind2web2", "official": True, "score": 0.31, "run_id": "y", "task_id": "t"},
        ]
        best = _best_official("mind2web2", rows)
        self.assertEqual(best["score"], 0.31)
        self.assertEqual(best["run_id"], "y")

    def test_leaderboard_loop_ledger(self):
        loops = read_leaderboard_loops()
        self.assertEqual(len(loops), 4)
        self.assertEqual(loops[0]["loop_id"], "LB-01-mind2web2")
        self.assertEqual(loops[-1]["loop_id"], "LB-04-minecraft")


class TestLocalQualification(unittest.TestCase):
    def test_all_suites_precondition_complete(self):
        rows = local_qualification_report()
        self.assertEqual(
            [row["suite"] for row in rows],
            ["mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"],
        )
        for row in rows:
            with self.subTest(row["suite"]):
                if gone := not_on_this_machine(row):
                    self.skipTest("needs public checkouts that are not here: " + ", ".join(gone))
                self.assertEqual(row["local_qualification_score"], 100.0, row["suite"])
                self.assertEqual(row["scoring_tier"], "L0_PRECOND", row["suite"])
                self.assertTrue(row["precondition_complete"], row["suite"])
                self.assertFalse(row["leaderboard_comparison_allowed"], row["suite"])
                self.assertNotIn("qualified", row)
                self.assertEqual(row["checks_passed"], row["checks_total"])
                self.assertFalse(row["official_leaderboard"])
                self.assertIsNone(row["official_score"])
                self.assertTrue(row["official_blockers"])

    def test_targets_are_not_compared(self):
        rows = {row["suite"]: row for row in local_qualification_report()}
        for row in rows.values():
            self.assertIsNone(row["target_value"])
            self.assertIsNone(row["target_metric"])
            self.assertFalse(row["leaderboard_comparison_allowed"])

    def test_local_qualification_ledger(self):
        rows = read_local_qualifications()[-4:]
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["loop_id"], "LQ-01-mind2web2")
        self.assertEqual(rows[-1]["loop_id"], "LQ-04-minecraft")
        self.assertTrue(
            all(row.get("precondition_complete", row.get("qualified")) for row in rows)
        )
        self.assertTrue(all(row["official_leaderboard"] is False for row in rows))


class TestTaskListCoverage(unittest.TestCase):
    @needs_mind2web2
    def test_totals(self):
        record = task_list_coverage()
        totals = record["totals"]
        self.assertEqual(totals["tasks"], 430)
        self.assertEqual(totals["instruction_available"], 310)
        self.assertEqual(totals["rubric_available"], 10)
        self.assertEqual(totals["locally_runnable"], 0)
        self.assertEqual(totals["rubric_nodes_total"], 134)

    @needs_mind2web2
    def test_per_suite_counts(self):
        by_suite = {row["suite"]: row for row in task_list_coverage()["suites"]}
        self.assertEqual(by_suite["mind2web2"]["task_count"], 10)
        self.assertEqual(by_suite["mind2web2"]["rubric_available"], 10)
        self.assertEqual(by_suite["online-mind2web"]["task_count"], 300)
        self.assertEqual(by_suite["online-mind2web"]["instruction_available"], 300)
        self.assertEqual(by_suite["osworld-v2.1"]["task_count"], 108)
        self.assertEqual(by_suite["osworld-v2.1"]["instruction_available"], 0)
        self.assertEqual(by_suite["minecraft"]["task_count"], 12)
        self.assertEqual(by_suite["minecraft"]["rubric_available"], 0)

    @needs_mind2web2
    def test_items_cover_all_tasks(self):
        items = task_list_items()
        self.assertEqual(len(items), 430)
        self.assertEqual(items[0]["suite"], "mind2web2")
        self.assertTrue(items[0]["rubric_available"])
        self.assertEqual(items[0]["local_status"], "blocked_llm_judge")
        self.assertEqual(sum(1 for row in items if row.get("rubric_nodes", 0) > 0), 10)

    def test_ledger_record(self):
        rows = read_task_list_coverage()
        self.assertTrue(rows)
        self.assertEqual(rows[-1]["totals"]["tasks"], 430)
        self.assertIsNone(rows[-1]["official_score"])


class TestLocalDeterministicScoring(unittest.TestCase):
    def test_all_suites_schema_complete(self):
        rows = deterministic_report()
        self.assertEqual(
            [row["suite"] for row in rows],
            ["mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"],
        )
        for row in rows:
            with self.subTest(row["suite"]):
                if row["suite"] == "mind2web2" and not MIND2WEB2_REPO.is_dir():
                    self.skipTest(f"no Mind2Web-2 checkout at {MIND2WEB2_REPO}")
                self.assertEqual(row["local_deterministic_score"], 100.0, row["suite"])
                self.assertEqual(row["scoring_tier"], "L1_SCHEMA_DET", row["suite"])
                self.assertTrue(row["schema_complete"], row["suite"])
                self.assertFalse(row["leaderboard_comparison_allowed"], row["suite"])
                self.assertNotIn("qualified", row)
                self.assertFalse(row["official_leaderboard"])
                self.assertIsNone(row["official_score"])

    def test_checkpoint_totals(self):
        rows = {row["suite"]: row for row in deterministic_report()}
        self.assertEqual(rows["mind2web2"]["checkpoints_total"], 40)
        self.assertEqual(rows["online-mind2web"]["checkpoints_total"], 600)
        self.assertEqual(rows["osworld-v2.1"]["checkpoints_total"], 216)
        self.assertEqual(rows["minecraft"]["checkpoints_total"], 24)

    def test_targets_are_not_compared(self):
        rows = {row["suite"]: row for row in deterministic_report()}
        for row in rows.values():
            self.assertIsNone(row["target_value"])
            self.assertIsNone(row["target_metric"])
            self.assertFalse(row["leaderboard_comparison_allowed"])

    def test_ledger_records(self):
        rows = read_deterministic_scores()[-4:]
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["loop_id"], "LD-01-mind2web2")
        self.assertEqual(rows[-1]["loop_id"], "LD-04-minecraft")
        self.assertTrue(all(row["official_leaderboard"] is False for row in rows))


class TestConversationJudge(unittest.TestCase):
    def test_leaf(self):
        self.assertEqual(score_tree({"verdict": "pass"}), 1.0)
        self.assertEqual(score_tree({"verdict": "fail"}), 0.0)

    def test_critical_gate(self):
        tree = {
            "strategy": "parallel",
            "children": [
                {"critical": True, "verdict": "pass"},
                {"critical": True, "verdict": "fail"},
                {"critical": False, "verdict": "pass"},
            ],
        }
        self.assertEqual(score_tree(tree), 0.0)

    def test_soft_average(self):
        tree = {
            "strategy": "parallel",
            "children": [
                {"critical": False, "verdict": "pass"},
                {"critical": False, "verdict": "fail"},
            ],
        }
        self.assertEqual(score_tree(tree), 0.5)

    def test_sequential_short_circuit(self):
        tree = {
            "strategy": "sequential",
            "children": [
                {"critical": False, "verdict": "pass"},
                {"critical": False, "verdict": "fail"},
                {"critical": False, "verdict": "pass"},
            ],
        }
        self.assertAlmostEqual(score_tree(tree), 1.0 / 3.0)

    def test_conversation_judgment_ledger(self):
        rows = read_judgments()
        self.assertTrue(rows)
        first = rows[0]
        self.assertEqual(first["judgment_id"], "CJ-20261222-01")
        self.assertEqual(first["task_id"], "overleaf_template")
        self.assertEqual(first["score"], 0.0)
        self.assertFalse(first["success"])
        stats = tree_leaf_stats(first["tree"])
        self.assertEqual(stats, {"leaves": 6, "passed": 3, "failed": 3})

    def test_all_example_answers_judged(self):
        rows = [
            row
            for row in read_judgments()
            if row["task_id"] in {"overleaf_template", "yu_lineage", "lol_sylas"}
        ]
        self.assertEqual(len(rows), 9)
        self.assertEqual(len({row["judgment_id"] for row in rows}), 9)
        self.assertEqual({row["task_id"] for row in rows}, {"overleaf_template", "yu_lineage", "lol_sylas"})

    def test_summary_metrics(self):
        example_rows = [
            row
            for row in read_judgments()
            if row["task_id"] in {"overleaf_template", "yu_lineage", "lol_sylas"}
        ]
        summary = conversation_judge_summary(example_rows)
        self.assertEqual(summary["judgments"], 9)
        self.assertEqual(summary["tasks"], 3)
        self.assertAlmostEqual(summary["partial_completion"], 0.5593, places=4)
        self.assertAlmostEqual(summary["success_rate"], 0.3333, places=4)
        self.assertAlmostEqual(summary["pass3"], 0.6667, places=4)
        self.assertFalse(summary["official_leaderboard"])


if __name__ == "__main__":
    unittest.main()
