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
    """JSONL client for the planned louis-vision bench adapter binary."""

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
        timeout: float | None = None,
    ) -> dict[str, Any]:
        return self.call(
            "bench_sandbox_step",
            {
                "seed": seed,
                "size": size,
                "profile": profile,
                "actions": actions or [],
                "ticks": ticks,
                "include_frame": include_frame,
            },
            timeout=timeout,
        )

    def shutdown(self, *, timeout: float | None = None) -> dict[str, Any]:
        """Ask the adapter to release its pools and exit (Phase A barrier)."""
        return self.call("cmd_shutdown", {}, timeout=timeout)
