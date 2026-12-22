from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..manifest import REPO_ROOT
from .process import JsonLineProcess

DEFAULT_BINARY = REPO_ROOT.parent / "logis-center" / "target" / "release" / "logis-center-bench-adapter.exe"


class LogisCenterBridge(JsonLineProcess):
    """JSONL client for the planned logis-center bench adapter binary."""

    def __init__(
        self,
        binary: str | Path | None = None,
        *,
        extra_args: tuple[str, ...] = (),
        **kwargs: Any,
    ) -> None:
        chosen = binary or os.environ.get("BENCH_LOGIS_CENTER_BIN") or DEFAULT_BINARY
        super().__init__([str(chosen), *extra_args], **kwargs)

    def capabilities(self, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("bench_capabilities", {}, timeout=timeout)

    def search_scope(
        self,
        query: str,
        top_k: int = 5,
        documents: list[Any] | None = None,
        *,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        args: dict[str, Any] = {"query": query, "top_k": top_k}
        if documents is not None:
            args["documents"] = documents
        return self.call("bench_search_scope", args, timeout=timeout)

    def perforate_text(self, text: str, max_ratio: float = 0.65, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("bench_perforate_text", {"text": text, "max_ratio": max_ratio}, timeout=timeout)

    def shutdown(self, *, timeout: float | None = None) -> dict[str, Any]:
        """Ask the adapter to release its pools and exit (Phase A barrier)."""
        return self.call("cmd_shutdown", {}, timeout=timeout)
