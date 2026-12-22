"""Colab track: ephemeral runtime bootstrap, preflight and shard execution.

The Colab track is for AI-assisted adapter/test development and official
candidate runs.  It never turns a local scenario into an official score.
"""

from .checkpoint import RunStore, package_submission_zip, promote_run_checkpoint
from .gpu_backend import (
    detect_gpu_backends,
    read_gpu_reports,
    run_candle_accel_check,
)
from .mind2web2_official import (
    check_mind2web2_official_prerequisites,
    finalize_mind2web2_official_run,
    load_official_task_manifest,
    load_run_official_task_manifest,
    parse_mind2web2_official_summary,
    prepare_official_task_manifest,
    validate_mind2web2_answers,
    validate_shard_plan,
)
from .mind2web2_rollout import run_mind2web2_rollout
from .nonofficial import (
    LOUIS_VISION_ROOT_ENV,
    MINECRAFT_DEFAULT_SEEDS,
    MINECRAFT_REQUIRED_RUNGS,
    MINECRAFT_SIM_SCHEMA,
    OSWORLD_LOCAL_SCHEMA,
    build_minecraft_sim_record,
    inspect_louis_vision_checkout,
    normalize_minecraft_seed_report,
    normalize_seeds,
    parse_seed_spec,
    plan_minecraft_sim_sweep,
    plan_osworld_local,
    resolve_louis_vision_root,
    run_minecraft_sim_sweep,
    run_osworld_local,
    validate_minecraft_seed_report,
)
from .online_official import (
    aggregate_online_mind2web_webjudge_outputs,
    build_online_shard_plan,
    check_online_mind2web_official_prerequisites,
    finalize_online_mind2web_official_run,
    load_online_official_task_manifest,
    load_online_reference_lengths,
    load_run_online_official_task_manifest,
    package_online_mind2web_full_submission,
    parse_online_mind2web_webjudge_output,
    prepare_online_official_task_manifest,
    resolve_online_reference_lengths,
    validate_online_run_artifacts,
    validate_online_shard_plan,
)
from .online_rollout import (
    install_online_write_interception,
    run_online_mind2web_rollout,
    run_online_rollout_task,
)
from .online_schema import (
    validate_online_mind2web_artifact,
    validate_online_mind2web_result,
)
from .preflight import (
    collect_preflight,
    online_clean_egress_readiness,
    recommend_runtime,
    standard_runtime_recommendation,
    write_preflight,
)

__all__ = [
    "RunStore",
    "collect_preflight",
    "recommend_runtime",
    "standard_runtime_recommendation",
    "write_preflight",
    "detect_gpu_backends",
    "read_gpu_reports",
    "run_candle_accel_check",
    "promote_run_checkpoint",
    "package_submission_zip",
    "validate_online_mind2web_result",
    "validate_online_mind2web_artifact",
    "online_clean_egress_readiness",
    "build_online_shard_plan",
    "validate_online_shard_plan",
    "load_online_official_task_manifest",
    "prepare_online_official_task_manifest",
    "load_run_online_official_task_manifest",
    "load_online_reference_lengths",
    "resolve_online_reference_lengths",
    "parse_online_mind2web_webjudge_output",
    "aggregate_online_mind2web_webjudge_outputs",
    "validate_online_run_artifacts",
    "check_online_mind2web_official_prerequisites",
    "finalize_online_mind2web_official_run",
    "package_online_mind2web_full_submission",
    "run_online_mind2web_rollout",
    "run_online_rollout_task",
    "install_online_write_interception",
    "check_mind2web2_official_prerequisites",
    "finalize_mind2web2_official_run",
    "load_official_task_manifest",
    "load_run_official_task_manifest",
    "parse_mind2web2_official_summary",
    "prepare_official_task_manifest",
    "validate_mind2web2_answers",
    "validate_shard_plan",
    "run_mind2web2_rollout",
    "OSWORLD_LOCAL_SCHEMA",
    "MINECRAFT_SIM_SCHEMA",
    "LOUIS_VISION_ROOT_ENV",
    "MINECRAFT_REQUIRED_RUNGS",
    "MINECRAFT_DEFAULT_SEEDS",
    "plan_osworld_local",
    "run_osworld_local",
    "parse_seed_spec",
    "normalize_seeds",
    "resolve_louis_vision_root",
    "inspect_louis_vision_checkout",
    "plan_minecraft_sim_sweep",
    "run_minecraft_sim_sweep",
    "validate_minecraft_seed_report",
    "normalize_minecraft_seed_report",
    "build_minecraft_sim_record",
]