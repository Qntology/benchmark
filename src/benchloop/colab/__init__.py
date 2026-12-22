"""Colab track: ephemeral runtime bootstrap, preflight and shard execution.

The Colab track is for AI-assisted adapter/test development and official
candidate runs.  It never turns a local scenario into an official score.
"""

from .checkpoint import RunStore
from .gpu_backend import (
    detect_gpu_backends,
    read_gpu_reports,
    run_candle_accel_check,
)
from .preflight import collect_preflight, recommend_runtime, write_preflight

__all__ = [
    "RunStore",
    "collect_preflight",
    "recommend_runtime",
    "write_preflight",
    "detect_gpu_backends",
    "read_gpu_reports",
    "run_candle_accel_check",
]