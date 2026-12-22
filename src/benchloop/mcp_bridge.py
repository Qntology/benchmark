"""Local stdio MCP server (JSON-RPC 2.0) for the benchloop-rust bridge.

Exposes the implemented louis-vision and logis-center benchbridge_v1 JSONL
adapters as MCP tools without loading any model or spawning a child process at
import time.  Adapter processes are started lazily on first use and shut down
cleanly on the explicit ``shutdown`` tool or when the MCP stdin stream ends.

Run with::

    python -m benchloop.mcp_bridge

Protocol: one JSON object per line on stdin/stdout.  stdout is reserved for
JSON-RPC messages; diagnostics (if any) go to stderr.
"""
from __future__ import annotations

import json
import sys
from typing import Any, Callable, TextIO

from .bridge.logis_center import LogisCenterBridge
from .bridge.louis_vision import LouisVisionBridge

SERVER_NAME = "benchloop-rust"
SERVER_VERSION = "1.0.0"
DEFAULT_PROTOCOL_VERSION = "2025-06-18"


class ToolArgumentError(ValueError):
    """Invalid MCP tool arguments (reported as JSON-RPC invalid params)."""


class AdapterToolError(RuntimeError):
    """Adapter returned ok=false or could not complete the call."""

    def __init__(self, error: Any) -> None:
        self.error = error
        if isinstance(error, dict):
            message = str(error.get("message") or error.get("kind") or "adapter_error")
        else:
            message = str(error or "adapter_error")
        super().__init__(message)


TOOLS: list[dict[str, Any]] = [
    {
        "name": "capabilities",
        "description": "Return benchbridge_v1 capabilities from the louis-vision and/or logis-center adapter.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {
                    "type": "string",
                    "enum": ["all", "louis-vision", "logis-center"],
                    "default": "all",
                }
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "embed_text",
        "description": "Embed text with the louis-vision adapter (bench_embed_text).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "role": {"type": "string", "default": "document"},
            },
            "required": ["text"],
            "additionalProperties": False,
        },
    },
    {
        "name": "embed_image",
        "description": "Embed an image path with the louis-vision adapter (bench_embed_image).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "role": {"type": "string", "default": "document"},
            },
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "embed_score",
        "description": "Score a candidate against anchors with the louis-vision adapter (bench_embed_score).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "anchors": {"type": "object"},
                "candidate": {"type": "string"},
            },
            "required": ["anchors", "candidate"],
            "additionalProperties": False,
        },
    },
    {
        "name": "perforate",
        "description": "Select perforated document text with the louis-vision or logis-center adapter (bench_perforate_text).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "max_ratio": {"type": "number", "default": 0.65},
                "project": {
                    "type": "string",
                    "enum": ["louis-vision", "logis-center"],
                    "default": "louis-vision",
                },
            },
            "required": ["text"],
            "additionalProperties": False,
        },
    },
    {
        "name": "sandbox_step",
        "description": "Run a deterministic minecraft_like sandbox step with the louis-vision adapter (bench_sandbox_step).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "seed": {"type": "integer", "default": 20261222},
                "size": {"type": "integer", "default": 64},
                "profile": {"type": "string", "default": "minecraft_like"},
                "actions": {"type": "array", "items": {"type": "object"}, "default": []},
                "ticks": {"type": "integer", "default": 0},
                "include_frame": {"type": "boolean", "default": False},
                "scenario_id": {"type": "string"},
                "expected_state_hash": {"type": "string"},
                "expected_reached_count": {"type": "integer"},
                "expected_score_pct": {"type": "number"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "search_scope",
        "description": "Hybrid BM25 + Mrl256Bank/CSLS + AdaptiveScopeBoost scope search with optional SD-NN-05 line_item_predicate (logis-center bench_search_scope).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "top_k": {"type": "integer", "default": 5},
                "documents": {"type": "array", "items": {"type": "object"}},
                "line_item_predicate": {"type": "object"},
                "in_scope_ids": {"type": "array", "items": {"type": "string"}},
                "in_scope": {"type": "boolean"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pug_extract",
        "description": "Extract PUG content from HTML with the logis-center adapter (bench_pug_extract).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "html": {"type": "string"},
                "mode": {"type": "string", "default": "full_content"},
                "base_url": {"type": "string"},
            },
            "required": ["html"],
            "additionalProperties": False,
        },
    },
    {
        "name": "shutdown",
        "description": "Send cmd_shutdown to the adapter(s), close their processes, and release resident state.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {
                    "type": "string",
                    "enum": ["all", "louis-vision", "logis-center"],
                    "default": "all",
                }
            },
            "additionalProperties": False,
        },
    },
]


def _require_str(args: dict[str, Any], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str):
        raise ToolArgumentError(f"argument '{key}' must be a string")
    return value


def _optional_str(args: dict[str, Any], key: str, default: str | None = None) -> str | None:
    value = args.get(key, default)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolArgumentError(f"argument '{key}' must be a string")
    return value


def _optional_int(args: dict[str, Any], key: str, default: int | None = None) -> int | None:
    value = args.get(key, default)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolArgumentError(f"argument '{key}' must be an integer")
    return value


def _optional_number(args: dict[str, Any], key: str, default: float | None = None) -> float | None:
    value = args.get(key, default)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ToolArgumentError(f"argument '{key}' must be a number")
    return float(value)


def _optional_bool(args: dict[str, Any], key: str, default: bool | None = None) -> bool | None:
    value = args.get(key, default)
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ToolArgumentError(f"argument '{key}' must be a boolean")
    return value


def _optional_dict(args: dict[str, Any], key: str) -> dict[str, Any] | None:
    value = args.get(key)
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ToolArgumentError(f"argument '{key}' must be an object")
    return value


def _optional_list(args: dict[str, Any], key: str) -> list[Any] | None:
    value = args.get(key)
    if value is None:
        return None
    if not isinstance(value, list):
        raise ToolArgumentError(f"argument '{key}' must be an array")
    return value


def _project_arg(args: dict[str, Any], *, allow_all: bool, default: str) -> str:
    project = _optional_str(args, "project", default) or default
    allowed = {"louis-vision", "logis-center"}
    if allow_all:
        allowed.add("all")
    if project not in allowed:
        raise ToolArgumentError("argument 'project' has an unsupported value")
    return project


class McpBridgeServer:
    """JSON-RPC 2.0 MCP server with lazy adapter process lifecycles."""

    def __init__(
        self,
        *,
        louis_factory: Callable[[], Any] = LouisVisionBridge,
        logis_factory: Callable[[], Any] = LogisCenterBridge,
    ) -> None:
        self._louis_factory = louis_factory
        self._logis_factory = logis_factory
        self._louis: Any | None = None
        self._logis: Any | None = None

    # -- adapter lifecycle -------------------------------------------------
    def _bridge(self, project: str) -> Any:
        if project == "louis-vision":
            if self._louis is None:
                bridge = self._louis_factory()
                start = getattr(bridge, "start", None)
                if callable(start):
                    start()
                self._louis = bridge
            return self._louis
        if project == "logis-center":
            if self._logis is None:
                bridge = self._logis_factory()
                start = getattr(bridge, "start", None)
                if callable(start):
                    start()
                self._logis = bridge
            return self._logis
        raise ToolArgumentError("unsupported adapter project")

    def _call_adapter(self, project: str, method_name: str, *args: Any, **kwargs: Any) -> Any:
        bridge = self._bridge(project)
        method = getattr(bridge, method_name)
        response = method(*args, **kwargs)
        if isinstance(response, dict):
            if response.get("ok") is False:
                raise AdapterToolError(response.get("error") or {"kind": "adapter_error", "message": "adapter returned ok=false"})
            if "result" in response and "ok" in response:
                return response["result"]
        return response

    def _close_adapter(self, project: str, *, graceful: bool = True) -> Any:
        attr = "_louis" if project == "louis-vision" else "_logis"
        bridge = getattr(self, attr)
        if bridge is None:
            return {"started": False}
        setattr(self, attr, None)
        result: Any = None
        error: Any = None
        if graceful:
            try:
                response = bridge.shutdown()
                if isinstance(response, dict):
                    if response.get("ok") is False:
                        error = response.get("error") or {"kind": "adapter_error", "message": "shutdown failed"}
                    elif "result" in response and "ok" in response:
                        result = response["result"]
                    else:
                        result = response
                else:
                    result = response
            except Exception as exc:  # keep closing even if shutdown fails
                error = {"kind": "bridge_error", "message": str(exc)}
        close = getattr(bridge, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass
        if error is not None:
            return {"ok": False, "error": error}
        return result if result is not None else {}

    def close_all(self) -> None:
        for project in ("louis-vision", "logis-center"):
            try:
                self._close_adapter(project, graceful=True)
            except Exception:
                pass

    # -- tools -------------------------------------------------------------
    def tool_capabilities(self, args: dict[str, Any]) -> Any:
        project = _project_arg(args, allow_all=True, default="all")
        targets = ["louis-vision", "logis-center"] if project == "all" else [project]
        results = {
            target: self._call_adapter(target, "capabilities")
            for target in targets
        }
        return results if project == "all" else results[project]

    def tool_embed_text(self, args: dict[str, Any]) -> Any:
        text = _require_str(args, "text")
        role = _optional_str(args, "role", "document") or "document"
        return self._call_adapter("louis-vision", "embed_text", text, role)

    def tool_embed_image(self, args: dict[str, Any]) -> Any:
        path = _require_str(args, "path")
        role = _optional_str(args, "role", "document") or "document"
        return self._call_adapter("louis-vision", "embed_image", path, role)

    def tool_embed_score(self, args: dict[str, Any]) -> Any:
        anchors = _optional_dict(args, "anchors")
        if anchors is None:
            raise ToolArgumentError("argument 'anchors' is required")
        candidate = _require_str(args, "candidate")
        return self._call_adapter("louis-vision", "embed_score", anchors, candidate)

    def tool_perforate(self, args: dict[str, Any]) -> Any:
        text = _require_str(args, "text")
        max_ratio = _optional_number(args, "max_ratio", 0.65)
        project = _project_arg(args, allow_all=False, default="louis-vision")
        return self._call_adapter(project, "perforate_text", text, max_ratio if max_ratio is not None else 0.65)

    def tool_sandbox_step(self, args: dict[str, Any]) -> Any:
        seed = _optional_int(args, "seed", 20261222)
        size = _optional_int(args, "size", 64)
        profile = _optional_str(args, "profile", "minecraft_like") or "minecraft_like"
        actions = _optional_list(args, "actions") or []
        ticks = _optional_int(args, "ticks", 0)
        include_frame = _optional_bool(args, "include_frame", False)
        scenario_id = _optional_str(args, "scenario_id")
        expected_state_hash = _optional_str(args, "expected_state_hash")
        expected_reached_count = _optional_int(args, "expected_reached_count")
        expected_score_pct = _optional_number(args, "expected_score_pct")
        kwargs: dict[str, Any] = {
            "seed": seed if seed is not None else 20261222,
            "size": size if size is not None else 64,
            "profile": profile,
            "actions": actions,
            "ticks": ticks if ticks is not None else 0,
            "include_frame": include_frame if include_frame is not None else False,
        }
        if scenario_id is not None:
            kwargs["scenario_id"] = scenario_id
        if expected_state_hash is not None:
            kwargs["expected_state_hash"] = expected_state_hash
        if expected_reached_count is not None:
            kwargs["expected_reached_count"] = expected_reached_count
        if expected_score_pct is not None:
            kwargs["expected_score_pct"] = expected_score_pct
        return self._call_adapter("louis-vision", "sandbox_step", **kwargs)

    def tool_search_scope(self, args: dict[str, Any]) -> Any:
        query = _require_str(args, "query")
        top_k = _optional_int(args, "top_k", 5)
        documents = _optional_list(args, "documents")
        line_item_predicate = _optional_dict(args, "line_item_predicate")
        in_scope_ids = _optional_list(args, "in_scope_ids")
        in_scope = _optional_bool(args, "in_scope")
        return self._call_adapter(
            "logis-center",
            "search_scope",
            query,
            top_k=top_k if top_k is not None else 5,
            documents=documents,
            line_item_predicate=line_item_predicate,
            in_scope_ids=in_scope_ids,
            in_scope=in_scope,
        )

    def tool_pug_extract(self, args: dict[str, Any]) -> Any:
        html = _require_str(args, "html")
        mode = _optional_str(args, "mode", "full_content") or "full_content"
        base_url = _optional_str(args, "base_url")
        return self._call_adapter("logis-center", "pug_extract", html, mode=mode, base_url=base_url)

    def tool_shutdown(self, args: dict[str, Any]) -> Any:
        project = _project_arg(args, allow_all=True, default="all")
        targets = ["louis-vision", "logis-center"] if project == "all" else [project]
        results = {target: self._close_adapter(target, graceful=True) for target in targets}
        return results if project == "all" else results[project]

    def _tool_handlers(self) -> dict[str, Callable[[dict[str, Any]], Any]]:
        return {
            "capabilities": self.tool_capabilities,
            "embed_text": self.tool_embed_text,
            "embed_image": self.tool_embed_image,
            "embed_score": self.tool_embed_score,
            "perforate": self.tool_perforate,
            "sandbox_step": self.tool_sandbox_step,
            "search_scope": self.tool_search_scope,
            "pug_extract": self.tool_pug_extract,
            "shutdown": self.tool_shutdown,
        }

    # -- JSON-RPC ----------------------------------------------------------
    @staticmethod
    def _error_response(request_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
        error: dict[str, Any] = {"code": code, "message": message}
        if data is not None:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": request_id, "error": error}

    @staticmethod
    def _result_response(request_id: Any, result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    @staticmethod
    def _tool_result(payload: Any, *, is_error: bool = False) -> dict[str, Any]:
        text = json.dumps(payload, ensure_ascii=False)
        result: dict[str, Any] = {
            "content": [{"type": "text", "text": text}],
            "isError": is_error,
        }
        if isinstance(payload, dict):
            result["structuredContent"] = payload
        return result

    def handle_request(self, request: Any) -> dict[str, Any] | None:
        if not isinstance(request, dict):
            return self._error_response(None, -32600, "invalid request")
        has_id = "id" in request
        request_id = request.get("id")
        method = request.get("method")
        if not isinstance(method, str) or not method:
            return self._error_response(request_id if has_id else None, -32600, "invalid request")

        params = request.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            if not has_id:
                return None
            return self._error_response(request_id, -32602, "invalid params")

        if method.startswith("notifications/"):
            return None

        if method == "initialize":
            protocol = params.get("protocolVersion")
            if not isinstance(protocol, str) or not protocol:
                protocol = DEFAULT_PROTOCOL_VERSION
            result = {
                "protocolVersion": protocol,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "instructions": "Local stdio bridge for louis-vision and logis-center benchbridge_v1 JSONL adapters.",
            }
            return self._result_response(request_id, result) if has_id else None

        if method == "ping":
            return self._result_response(request_id, {}) if has_id else None

        if method == "tools/list":
            return self._result_response(request_id, {"tools": TOOLS}) if has_id else None

        if method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments")
            if arguments is None:
                arguments = {}
            if not isinstance(name, str) or not name:
                return self._error_response(request_id, -32602, "invalid params: missing tool name") if has_id else None
            if not isinstance(arguments, dict):
                return self._error_response(request_id, -32602, "invalid params: arguments must be an object") if has_id else None
            handler = self._tool_handlers().get(name)
            if handler is None:
                return self._error_response(request_id, -32602, f"unknown tool: {name[:100]}") if has_id else None
            try:
                payload = handler(arguments)
            except ToolArgumentError as exc:
                return self._error_response(request_id, -32602, f"invalid params: {exc}") if has_id else None
            except AdapterToolError as exc:
                payload = {"ok": False, "error": exc.error}
                return self._result_response(request_id, self._tool_result(payload, is_error=True)) if has_id else None
            except Exception as exc:
                payload = {"ok": False, "error": {"kind": "tool_error", "message": str(exc)[:500]}}
                return self._result_response(request_id, self._tool_result(payload, is_error=True)) if has_id else None
            return self._result_response(request_id, self._tool_result(payload, is_error=False)) if has_id else None

        if not has_id:
            return None
        return self._error_response(request_id, -32601, f"method not found: {method[:100]}")

    def handle_message(self, message: Any) -> Any:
        if isinstance(message, list):
            responses = []
            for item in message:
                response = self.handle_request(item)
                if response is not None:
                    responses.append(response)
            return responses if responses else None
        return self.handle_request(message)


def serve(
    input_stream: TextIO | None = None,
    output_stream: TextIO | None = None,
    *,
    server: McpBridgeServer | None = None,
) -> int:
    source = input_stream if input_stream is not None else sys.stdin
    sink = output_stream if output_stream is not None else sys.stdout
    bridge_server = server if server is not None else McpBridgeServer()
    try:
        for raw_line in source:
            if isinstance(raw_line, bytes):
                line = raw_line.decode("utf-8", errors="replace").strip()
            else:
                line = raw_line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                response: Any = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "parse error"},
                }
            else:
                response = bridge_server.handle_message(message)
            if response is not None:
                sink.write(json.dumps(response, ensure_ascii=False) + "\n")
                sink.flush()
    finally:
        bridge_server.close_all()
    return 0


def main() -> int:
    try:
        sys.stdin.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass
    return serve()


if __name__ == "__main__":
    raise SystemExit(main())
