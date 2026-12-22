from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..manifest import REPO_ROOT
from .process import JsonLineProcess

DEFAULT_BINARY = (
    REPO_ROOT.parent / "louis-vision" / "target" / "release" / "louis-vision-bench-adapter.exe"
)


class LouisVisionBridge(JsonLineProcess):
    """JSONL client for the implemented louis-vision benchbridge_v1 binary.

    The adapter keeps its embedder lazily resident across commands; call
    :meth:`shutdown` (``cmd_shutdown``) or :meth:`bench_shutdown` to drop it and
    release GPU memory before the next Phase A sidecar starts.
    """

    def __init__(
        self,
        binary: str | Path | None = None,
        *,
        extra_args: tuple[str, ...] = (),
        **kwargs: Any,
    ) -> None:
        chosen = binary or os.environ.get("BENCH_LOUIS_VISION_BIN") or DEFAULT_BINARY
        super().__init__([str(chosen), *extra_args], **kwargs)

    def capabilities(self, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("bench_capabilities", {}, timeout=timeout)

    def embed_text(self, text: str, role: str = "document", *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("bench_embed_text", {"text": text, "role": role}, timeout=timeout)

    def embed_image(self, path: str, role: str = "document", *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("bench_embed_image", {"path": path, "role": role}, timeout=timeout)

    def embed_score(self, anchors: dict[str, Any], candidate: str, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("bench_embed_score", {"anchors": anchors, "candidate": candidate}, timeout=timeout)

    def perforate_text(self, text: str, max_ratio: float = 0.65, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("bench_perforate_text", {"text": text, "max_ratio": max_ratio}, timeout=timeout)

    def sandbox_step(
        self,
        *,
        seed: int = 20261222,
        size: int = 64,
        profile: str = "minecraft_like",
        actions: list[dict[str, Any]] | None = None,
        ticks: int = 0,
        include_frame: bool = False,
        scenario_id: str | None = None,
        expected_state_hash: str | None = None,
        expected_reached_count: int | None = None,
        expected_score_pct: float | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "seed": seed,
            "size": size,
            "profile": profile,
            "actions": actions or [],
            "ticks": ticks,
            "include_frame": include_frame,
        }
        if scenario_id is not None:
            payload["scenario_id"] = scenario_id
        if expected_state_hash is not None:
            payload["expected_state_hash"] = expected_state_hash
        if expected_reached_count is not None:
            payload["expected_reached_count"] = expected_reached_count
        if expected_score_pct is not None:
            payload["expected_score_pct"] = expected_score_pct
        return self.call(
            "bench_sandbox_step",
            payload,
            timeout=timeout,
        )

    def shutdown(self, *, timeout: float | None = None) -> dict[str, Any]:
        """Ask the adapter to release its pools and exit (Phase A barrier)."""
        return self.call("cmd_shutdown", {}, timeout=timeout)

    def bench_shutdown(self, *, timeout: float | None = None) -> dict[str, Any]:
        """Alias command supported by the resident adapter lifecycle."""
        return self.call("bench_shutdown", {}, timeout=timeout)
