from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..manifest import REPO_ROOT
from .process import JsonLineProcess

DEFAULT_BINARY = (
    REPO_ROOT.parent
    / "premium-discount"
    / "target"
    / "debug"
    / "premium-discount-app.exe"
)


class PremiumDiscountBridge(JsonLineProcess):
    """JSONL bridge to the premium-discount Rust app (the OSWorld-local app under test)."""

    def __init__(
        self,
        binary: str | Path | None = None,
        *,
        model_dir: str | Path,
        data_dir: str | Path,
        server_url: str = "http://127.0.0.1:18787",
        **kwargs: Any,
    ) -> None:
        env = os.environ.copy()
        env["PD_MODEL_DIR"] = str(model_dir)
        env["PD_DATA_DIR"] = str(data_dir)
        env["PD_SERVER_URL"] = server_url
        super().__init__([str(binary or DEFAULT_BINARY)], env=env, **kwargs)

    def app_status(self, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("cmd_app_status", {}, timeout=timeout)

    def submit_evaluation(
        self, text: str, cc: str, bcc: str | None = None, *, timeout: float | None = None
    ) -> dict[str, Any]:
        args: dict[str, Any] = {"text": text, "cc": cc}
        if bcc is not None:
            args["bcc"] = bcc
        return self.call("cmd_submit_evaluation", args, timeout=timeout)

    def search_local(self, query: str, top_k: int = 3, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("cmd_search_local", {"query": query, "top_k": top_k}, timeout=timeout)

    def search_merged(self, query: str, top_k: int = 5, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("cmd_search_merged", {"query": query, "top_k": top_k}, timeout=timeout)

    def sync_cache(self, since: int = 0, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("cmd_sync_cache", {"since": since}, timeout=timeout)

    def flush_outbox(self, *, timeout: float | None = None) -> dict[str, Any]:
        return self.call("cmd_flush_outbox", {}, timeout=timeout)
