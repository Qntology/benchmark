from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .bridge.routing import load_routing, validate_routing
from .capabilities import routes_for_task, suite_task_ids, task_capability_tags
from .ledger import append_card, read_cards, verify_chain
from .loopcard import validate_loop_card
from .manifest import load_manifests, suite_status, validate_manifest
from .loop_plan import build_loop_plan
from .scenarios import load_scenarios
from .tasks import CATALOGS, load_catalog


def _reconfigure_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass


def main(argv: list[str] | None = None) -> int:
    _reconfigure_stdout()
    parser = argparse.ArgumentParser(prog="benchloop", description="Qntology/benchmark loop-engineering harness")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="show suite manifest status")
    sub.add_parser("validate", help="validate all suite manifests")
    sub.add_parser(
        "render-docs", help="regenerate docs/generated status and ledger views"
    )
    sub.add_parser("scenarios", help="list OSWorld-local scenarios")
    tasks_parser = sub.add_parser("tasks", help="list official task catalog entries for a suite")
    tasks_parser.add_argument("suite", choices=sorted(CATALOGS))
    tasks_parser.add_argument("--limit", type=int, default=10)
    routes_parser = sub.add_parser("routes", help="show Python↔Rust project routing matrix")
    routes_parser.add_argument("suite", nargs="?")
    routes_parser.add_argument("--lever")
    routes_parser.add_argument("--project")
    match_parser = sub.add_parser("match", help="show task capability tags and matching routes")
    match_parser.add_argument("suite")
    match_parser.add_argument("--task")
    match_parser.add_argument("--limit", type=int, default=5)
    plan_parser = sub.add_parser("plan", help="draft a loop plan for one task")
    plan_parser.add_argument("suite")
    plan_parser.add_argument("task_id")

    nn_parser = sub.add_parser("nn", help="inspect the N:N scenario registry (3 sibling projects)")
    nn_sub = nn_parser.add_subparsers(dest="nn_command", required=True)
    nn_sub.add_parser("list", help="list N:N scenario families")
    nn_sub.add_parser("verify", help="verify N:N registry against source contracts and owner tests")

    procedure_parser = sub.add_parser(
        "procedure", help="run or show the sequential benchmark procedure preconditions"
    )
    procedure_parser.add_argument("--run", action="store_true", help="run all suites and append a record")

    leaderboard_parser = sub.add_parser("leaderboard", help="show #1 leaderboard targets and our gap")
    leaderboard_parser.add_argument("suite", nargs="?")
    leaderboard_parser.add_argument("--json", action="store_true")
    leaderboard_parser.add_argument("--run", action="store_true", help="append #1-target loop records to ledger")

    qualify_parser = sub.add_parser(
        "qualify", help="local leaderboard qualification score (NOT an official score)"
    )
    qualify_parser.add_argument("suite", nargs="?")
    qualify_parser.add_argument("--json", action="store_true")
    qualify_parser.add_argument("--run", action="store_true", help="evaluate all suites in order and append to ledger")

    task_list_parser = sub.add_parser(
        "task-list", help="official task-list coverage: all 430 task items and local scoring availability"
    )
    task_list_parser.add_argument("suite", nargs="?")
    task_list_parser.add_argument("--json", action="store_true")
    task_list_parser.add_argument("--run", action="store_true", help="write per-item snapshot + ledger record")

    det_parser = sub.add_parser(
        "det-score", help="local deterministic task scoring (no AI API) over the official 430 task items"
    )
    det_parser.add_argument("suite", nargs="?")
    det_parser.add_argument("--json", action="store_true")
    det_parser.add_argument("--run", action="store_true", help="evaluate all suites in order and append to ledger")

    difficulty_parser = sub.add_parser(
        "difficulty", help="official difficulty profiles and local difficulty-calibrated replay"
    )
    difficulty_parser.add_argument(
        "suite", nargs="?", choices=["mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"]
    )
    difficulty_parser.add_argument("--json", action="store_true")
    difficulty_parser.add_argument(
        "--run", action="store_true", help="append the local calibration report to ledger"
    )

    review_parser = sub.add_parser(
        "dataset-review",
        help="review the difficulty-calibrated local datasets before running (NOT an official score)",
    )
    review_parser.add_argument(
        "suite", nargs="?", choices=["mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"]
    )
    review_parser.add_argument("--json", action="store_true")
    review_parser.add_argument(
        "--run", action="store_true", help="append the dataset review record to ledger"
    )

    local_judge_parser = sub.add_parser(
        "local-judge",
        help="public-dev-only unofficial judge experiment (NOT an official score)",
    )
    local_judge_parser.add_argument(
        "--suite", required=True, choices=["mind2web2", "online-mind2web"]
    )
    local_judge_parser.add_argument("--task")
    local_judge_parser.add_argument("--answer", type=Path)
    local_judge_parser.add_argument(
        "--backend", choices=["conversation", "command"], default="conversation"
    )
    local_judge_parser.add_argument("--command", dest="judge_command")
    local_judge_parser.add_argument("--command-label", default="local-command")
    local_judge_parser.add_argument("--verdict", choices=["pass", "fail"])
    local_judge_parser.add_argument("--score", type=float)
    local_judge_parser.add_argument("--evidence", default="")
    local_judge_parser.add_argument("--timeout", type=float, default=120.0)
    local_judge_parser.add_argument(
        "--list", action="store_true", help="list public dev task ids"
    )

    ledger_parser = sub.add_parser("ledger", help="inspect or append loop cards")
    ledger_sub = ledger_parser.add_subparsers(dest="ledger_command", required=True)
    ledger_sub.add_parser("verify", help="verify ledger hash chain")
    ledger_sub.add_parser("list", help="list loop cards")
    append_parser = ledger_sub.add_parser("append", help="append a loop card from JSON file")
    append_parser.add_argument("card", type=Path)

    stats_gate_parser = sub.add_parser(
        "stats-gate",
        help="compute the statistical promotion gate from a raw evidence JSON",
    )
    stats_gate_parser.add_argument("evidence", type=Path)

    args = parser.parse_args(argv)

    if args.command == "status":
        for row in suite_status():
            print(f"{row['order']:>2}  {row['suite']:<16} official={row['official']!s:<5} "
                  f"scoring={row['scoring_mode']:<16} status={row['status']}")
        return 0

    if args.command == "validate":
        failures = 0
        for name, manifest in load_manifests().items():
            errors = validate_manifest(manifest)
            if errors:
                failures += 1
                print(f"{name}: INVALID: {'; '.join(errors)}")
            else:
                print(f"{name}: ok")
        from .docs_ssot import lint_docs
        from .manifest import REPO_ROOT

        docs_report = lint_docs(REPO_ROOT, strict=True)
        print(
            "docs: "
            f"documents={docs_report['documents']} "
            f"missing_docs_readme={len(docs_report['missing_docs_readme'])} "
            f"missing_root_readme={len(docs_report['missing_root_readme'])} "
            f"duplicate_docs_readme={len(docs_report['duplicate_docs_readme'])} "
            f"duplicate_root_readme={len(docs_report['duplicate_root_readme'])} "
            f"frontmatter_errors={len(docs_report['frontmatter_errors'])} "
            f"pin_errors={len(docs_report['pin_errors'])} "
            f"dimensional_confusion_errors={len(docs_report['dimensional_confusion_errors'])} "
            f"generated_view_errors={len(docs_report['generated_view_errors'])} "
            f"date_report_errors={len(docs_report.get('date_report_errors', []))} "
            f"adapter_symmetry_errors={len(docs_report.get('adapter_symmetry_errors', []))} "
            f"ok={docs_report['ok']}"
        )
        for path in docs_report.get("missing_docs_readme", []):
            print(f"  docs/README.md missing: {path}")
        for path in docs_report.get("missing_root_readme", []):
            print(f"  README.md missing: {path}")
        for path in docs_report.get("duplicate_docs_readme", []):
            print(f"  docs/README.md duplicate: {path}")
        for path in docs_report.get("duplicate_root_readme", []):
            print(f"  README.md duplicate: {path}")
        for error in docs_report.get("frontmatter_errors", []):
            print(f"  frontmatter {error.get('path')}: {error.get('error')}")
        for error in docs_report.get("pin_errors", []):
            print(
                f"  pin {error.get('check', 'rust_pins')}: "
                f"{error.get('error', 'pin verification failed')}"
            )
        for error in docs_report.get("dimensional_confusion_errors", []):
            print(f"  dimensional-confusion {error.get('path')}: {error.get('error')}")
        for error in docs_report.get("generated_view_errors", []):
            print(f"  generated-view {error.get('path')}: {error.get('error')}")
        for error in docs_report.get("date_report_errors", []):
            print(f"  date-report {error.get('path')}: {error.get('error')}")
        for error in docs_report.get("adapter_symmetry_errors", []):
            print(f"  adapter-symmetry {error.get('path')}: {error.get('error')}")
        if not docs_report["ok"]:
            failures += 1
        return 1 if failures else 0

    if args.command == "scenarios":
        for scenario in load_scenarios():
            print(f"{scenario['id']}  {scenario.get('status', ''):<8} {scenario.get('title', '')}")
        return 0

    if args.command == "tasks":
        catalog = load_catalog(args.suite)
        tasks = catalog.get("tasks", [])
        print(f"{args.suite}: {len(tasks)} tasks")
        for task in tasks[: args.limit]:
            label = (
                task.get("instruction")
                or task.get("task_description")
                or task.get("axis")
                or task.get("task_class")
                or ""
            )
            print(f"{task.get('id')}  {str(label)[:140]}")
        return 0

    if args.command == "routes":
        routing = load_routing()
        errors = validate_routing(routing)
        if errors:
            for error in errors:
                print(error)
            return 1
        suites = [args.suite] if args.suite else list(routing["suites"])
        for suite in suites:
            entry = routing["suites"][suite]
            print(f"== {suite} (official={entry.get('official')}) ==")
            for route in entry["routes"]:
                if args.lever and args.lever not in route.get("lever_ids", []):
                    continue
                if args.project and route.get("project") != args.project:
                    continue
                levers = ",".join(route.get("lever_ids", [])) or "-"
                print(
                    f"{route['id']:<10} {route['project']:<16} {route.get('role', ''):<32} "
                    f"{levers:<12} {route.get('status', '')}"
                )
        return 0

    if args.command == "match":
        ids = [args.task] if args.task else suite_task_ids(args.suite)
        for task_id in ids[: args.limit]:
            tags = task_capability_tags(args.suite, task_id)
            routes = routes_for_task(args.suite, task_id)
            print(f"{task_id}  tags={','.join(tags)}")
            for route in routes:
                levers = ",".join(route.get("lever_ids", [])) or "-"
                print(f"  {route['id']}  {route['project']:<16} {levers:<12} {route.get('status', '')}")
        return 0

    if args.command == "plan":
        print(json.dumps(build_loop_plan(args.suite, args.task_id), ensure_ascii=False, indent=2))
        return 0

    if args.command == "nn":
        from .nn_scenarios import load_registry, verify_registry

        if args.nn_command == "list":
            for family in load_registry().get("families", []):
                owners = family.get("owner_tests", {})
                print(
                    f"{family['id']:<7} {family['project']:<16} "
                    f"claimed={family.get('cases_claimed')}/{family.get('cases_total'):<3} "
                    f"owners={owners.get('present')}/{owners.get('declared')} "
                    f"planned={owners.get('planned')} missing={len(owners.get('missing', []))} "
                    f"status={family.get('claim_status')}"
                )
            return 0

        if args.nn_command == "verify":
            report = verify_registry()
            for family in report["families"]:
                print(
                    f"{family['id']:<7} {family['project']:<16} "
                    f"claimed={family['cases_claimed']}/{family['cases_total']:<3} "
                    f"owner_tests={family['owner_tests_present']}/{family['owner_tests_declared']} "
                    f"planned={family['owner_tests_planned']} missing={len(family['owner_tests_missing'])}"
                )
            for warning in report["warnings"]:
                print(f"WARN  {warning}")
            for error in report["errors"]:
                print(f"ERROR {error}")
            if report["ok"]:
                print(f"nn registry ok ({len(report['families'])} families)")
                return 0
            print(f"nn registry FAILED ({len(report['errors'])} errors)")
            return 1

    if args.command == "procedure":
        from .procedure import read_procedure_runs, run_all_procedures

        if args.run:
            record = run_all_procedures()
        else:
            runs = read_procedure_runs()
            if not runs:
                print("no procedure runs yet: python -m benchloop procedure --run")
                return 1
            record = runs[-1]
        print(
            f"run_id={record['run_id']} order={','.join(record['order'])} "
            f"nn_registry_ok={record['nn_registry_ok']} "
            f"all_local_tracks_passed={record.get('all_local_tracks_passed')}"
        )
        for suite in record["suites"]:
            reason = suite.get("blocked_reason") or ""
            print(f"  {suite['suite']:<16} outcome={suite['outcome']:<12} {reason}")
        return 0

    if args.command == "leaderboard":
        from .leaderboard import append_leaderboard_loops, leaderboard_report

        if args.run:
            records = append_leaderboard_loops()
            print(f"appended {len(records)} leaderboard loop records")
        rows = leaderboard_report(args.suite)
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
            return 0
        for row in rows:
            our = "none" if row["our_best"] is None else f"{row['our_best']}"
            gap = "-" if row["gap"] is None else f"{row['gap']}"
            print(
                f"{row['suite']:<16} metric={row['metric']:<18} target={row['target']:<8} "
                f"leader={row['leader']:<28} our_best={our:<8} gap={gap:<8} state={row['state']}"
            )
        return 0

    if args.command == "qualify":
        from .local_scoring import local_qualification_report, run_all_qualifications

        if args.run:
            run = run_all_qualifications()
            rows = run["suites"]
            print(f"run_id={run['run_id']} official_leaderboard=False")
        else:
            rows = local_qualification_report(args.suite)
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
            return 0
        for row in rows:
            complete = row.get("precondition_complete", row.get("qualified"))
            comparison = row.get("leaderboard_comparison_allowed", True)
            print(
                f"{row['suite']:<16} local_score={row['local_qualification_score']:<6} "
                f"tier={row.get('scoring_tier', 'L0_PRECOND(legacy)')} "
                f"precondition_complete={complete} "
                f"leaderboard_comparison_allowed={comparison} "
                f"checks={row['checks_passed']}/{row['checks_total']}"
            )
        return 0

    if args.command == "task-list":
        from .task_list import (
            task_list_coverage,
            task_list_items,
            write_task_list_coverage,
        )

        if args.run:
            record = write_task_list_coverage()
        else:
            record = task_list_coverage()
        if args.json:
            if args.suite:
                rows = [item for item in task_list_items() if item["suite"] == args.suite]
                print(json.dumps(rows, ensure_ascii=False, indent=2))
            else:
                print(json.dumps(record, ensure_ascii=False, indent=2))
            return 0
        for suite in record["suites"]:
            print(
                f"{suite['suite']:<16} tasks={suite['task_count']:<4} "
                f"instruction={suite['instruction_available']:<4} rubric={suite['rubric_available']:<4} "
                f"locally_runnable={suite['locally_runnable']:<3} "
                f"rubric_nodes={suite['rubric_nodes_total']}"
            )
        totals = record["totals"]
        print(
            f"TOTAL tasks={totals['tasks']} instruction={totals['instruction_available']} "
            f"rubric={totals['rubric_available']} locally_runnable={totals['locally_runnable']}"
        )
        return 0

    if args.command == "det-score":
        from .local_deterministic import deterministic_report, run_all_deterministic_scores

        if args.run:
            run = run_all_deterministic_scores()
            rows = run["suites"]
            print(f"run_id={run['run_id']} official_leaderboard=False")
        else:
            rows = deterministic_report(args.suite)
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
            return 0
        for row in rows:
            tier = row.get("scoring_tier", "L1_SCHEMA_DET(legacy)")
            schema_complete = row.get("schema_complete", row.get("qualified"))
            comparison = row.get("leaderboard_comparison_allowed", True)
            print(
                f"{row['suite']:<16} local_deterministic_score={row['local_deterministic_score']:<6} "
                f"tier={tier} schema_complete={schema_complete} "
                f"leaderboard_comparison_allowed={comparison} "
                f"checkpoints={row['checkpoints_passed']}/{row['checkpoints_total']}"
            )
        return 0

    if args.command == "difficulty":
        from .difficulty import difficulty_report, run_difficulty_calibration

        if args.run:
            report = run_difficulty_calibration()
            print(f"run_id={report['run_id']} official_leaderboard=False")
        else:
            report = difficulty_report(args.suite)
        if args.suite:
            report = {
                **report,
                "suites": {args.suite: report["suites"][args.suite]},
            }
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0
        for name, row in report["suites"].items():
            if name == "mind2web2":
                subset = row["selected_subset"]
                means = subset["mean_complexity"]
                print(
                    f"{name:<16} rubric_tasks={subset['task_count']} "
                    f"nodes={means['total_nodes']}/{row['official_full_mean_complexity']['total_nodes']} "
                    f"leaves={means['leaf_nodes']}/{row['official_full_mean_complexity']['leaf_nodes']} "
                    f"depth={means['depth']}/{row['official_full_mean_complexity']['depth']} "
                    f"matched={row['complexity_matched_within_10pct']} official_score=None"
                )
            elif name == "online-mind2web":
                print(
                    f"{name:<16} labeled={row['labeled_task_count']}/300 "
                    f"tiers={row['tier_counts']} "
                    f"mean_abs_delta={row['mean_absolute_calibration_delta_pp']}pp "
                    f"max_delta={row['max_absolute_calibration_delta_pp']}pp official_score=None"
                )
                for agent in row["agents"]:
                    print(
                        f"  {agent['agent']:<26} local={agent['difficulty_weighted_score']:<8} "
                        f"published={agent['published_difficulty_weighted_score']:<8} "
                        f"delta={agent['calibration_delta_pp']:+.2f}pp"
                    )
            elif name == "osworld-v2.1":
                print(
                    f"{name:<16} human_tiers={row['human_difficulty_distribution']} "
                    f"time_bin_tasks={row['time_bin_total']} "
                    f"showcase={row['agent_showcase_task_count']} official_score=None"
                )
            elif name == "minecraft":
                print(
                    f"{name:<16} milestones={row['milestone_steps']} "
                    f"status={row['internal_contract_status']} official_score=None"
                )
        return 0

    if args.command == "dataset-review":
        from .dataset_review import dataset_review_report, run_dataset_review

        if args.run:
            report = run_dataset_review()
            print(f"run_id={report['run_id']} official_leaderboard=False")
        else:
            report = dataset_review_report(args.suite)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0
        for name, row in report["suites"].items():
            summary = row["check_summary"]
            print(
                f"{name:<16} verdict={row['verdict']:<45} "
                f"local_tasks={row['local_task_count']:<3} "
                f"checks={summary['passed']}/{summary['total']} "
                f"failed={summary['failed']} skipped={summary['skipped']}"
            )
            for check in row["checks"]:
                if check["passed"] is not True:
                    mark = "SKIP" if check["passed"] is None else "FAIL"
                    print(f"  {mark} {check['id']}: {check['detail']}")
        return 0

    if args.command == "render-docs":
        from .render_docs import render_all

        for path in render_all():
            print(path)
        return 0

    if args.command == "local-judge":
        import shlex

        from .local_judge import (
            command_from_env,
            public_dev_task_ids,
            record_local_judgment,
            run_local_judge,
        )

        if args.list:
            for task_id in sorted(public_dev_task_ids(args.suite)):
                print(task_id)
            return 0
        if not args.task or not args.answer:
            print("local-judge requires --task and --answer (or --list)")
            return 1
        answer_text = args.answer.read_text(encoding="utf-8")
        if args.backend == "command":
            command = (
                shlex.split(args.judge_command)
                if args.judge_command
                else command_from_env()
            )
            if not command:
                print("command backend needs --command or LOCAL_JUDGE_COMMAND")
                return 1
            record = run_local_judge(
                suite=args.suite,
                task_id=args.task,
                answer_text=answer_text,
                command=command,
                command_label=args.command_label,
                timeout_s=args.timeout,
                answer_ref=str(args.answer),
            )
        else:
            if not args.verdict:
                print("conversation backend requires --verdict pass|fail")
                return 1
            record = record_local_judgment(
                suite=args.suite,
                task_id=args.task,
                answer_text=answer_text,
                judge_backend="conversation",
                verdict=args.verdict,
                score=args.score,
                evidence=args.evidence,
                answer_ref=str(args.answer),
            )
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0

    if args.command == "ledger":
        if args.ledger_command == "verify":

            errors = verify_chain(read_cards())
            if errors:
                for error in errors:
                    print(error)
                return 1
            print(f"ledger ok ({len(read_cards())} cards)")
            return 0
        if args.ledger_command == "list":
            for card in read_cards():
                print(f"{card.get('loop_id')}  {card.get('suite')}  {card.get('gate', {}).get('result')}")
            return 0
        if args.ledger_command == "append":
            card = json.loads(args.card.read_text(encoding="utf-8-sig"))
            candidate = dict(card)
            candidate["ledger_prev"] = "GENESIS"
            candidate["ledger_hash"] = ""
            errors = validate_loop_card(candidate)
            if errors:
                print("invalid loop card: " + "; ".join(errors))
                return 1
            appended = append_card(card)
            print(f"appended {appended['loop_id']} ledger_hash={appended['ledger_hash']}")
            return 0

    if args.command == "stats-gate":
        from .stats_gate import evaluate_statistical_gate

        evidence = json.loads(args.evidence.read_text(encoding="utf-8-sig"))
        result = evaluate_statistical_gate(evidence)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["statistical_gate"]["promoted"] else 2

    return 1
