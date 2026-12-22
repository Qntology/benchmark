from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..manifest import REPO_ROOT
from .process import JsonLineProcess

DEFAULT_BINARY = REPO_ROOT.parent / "logis-center" / "target" / "release" / "logis-center-bench-adapter.exe"


class LogisCenterBridge(JsonLineProcess):
    """JSONL client for the implemented logis-center benchbridge_v1 binary.

    ``search_scope`` uses the hybrid BM25 + Mrl256Bank/CSLS +
    AdaptiveScopeBoost path and supports the SD-NN-05 row predicate.  Call
    :meth:`shutdown` or :meth:`bench_shutdown` to release resident state.
    """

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
        line_item_predicate: dict[str, Any] | None = None,
        in_scope_ids: list[str] | None = None,
        in_scope: bool | None = None,
        *,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        args: dict[str, Any] = {"query": query, "top_k": top_k}
        if documents is not None:
            args["documents"] = documents
        if line_item_predicate is not None:
            args["line_item_predicate"] = line_item_predicate
        if in_scope_ids is not None:
            args["in_scope_ids"] = in_scope_ids
        if in_scope is not None:
            args["in_scope"] = in_scope
        return self.call("bench_search_scope", args, timeout=timeout)

    def perforate_text(self, text: str, max_ratio: float = 0.65, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("bench_perforate_text", {"text": text, "max_ratio": max_ratio}, timeout=timeout)

    def pug_extract(
        self,
        html: str,
        *,
        mode: str = "full_content",
        base_url: str | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        args: dict[str, Any] = {"html": html, "mode": mode}
        if base_url is not None:
            args["base_url"] = base_url
        return self.call("bench_pug_extract", args, timeout=timeout)

    def shutdown(self, *, timeout: float | None = None) -> dict[str, Any]:
        """Ask the adapter to release its pools and exit (Phase A barrier)."""
        return self.call("cmd_shutdown", {}, timeout=timeout)

    def bench_shutdown(self, *, timeout: float | None = None) -> dict[str, Any]:
        """Alias command supported by the resident adapter lifecycle."""
        return self.call("bench_shutdown", {}, timeout=timeout)
