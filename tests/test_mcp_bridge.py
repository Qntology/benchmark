"""benchloop.mcp_bridge stdio protocol tests with fake adapters."""

import io
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.mcp_bridge import McpBridgeServer, serve  # noqa: E402


class FakeAdapter:
    def __init__(self, project: str):
        self.project = project
        self.started = 0
        self.closed = 0
        self.shutdown_calls = 0
        self.calls: list[tuple] = []

    def start(self):
        self.started += 1
        return self

    def close(self):
        self.closed += 1

    def capabilities(self):
        self.calls.append(("capabilities",))
        return {
            "ok": True,
            "result": {
                "protocol": "benchbridge_v1",
                "project": self.project,
                "commands": [{"cmd": "cmd_shutdown", "status": "implemented"}],
            },
        }

    def embed_text(self, text, role="document"):
        self.calls.append(("embed_text", text, role))
        return {
            "ok": True,
            "result": {
                "vector": [0.1] * 768,
                "dim": 768,
                "role": role,
                "backend": "deterministic_768",
                "embed_space_tag": "deterministic_768",
                "embed_mode": "CanonicalFull",
            },
        }

    def embed_image(self, path, role="document"):
        self.calls.append(("embed_image", path, role))
        return {"ok": True, "result": {"path": path, "role": role, "dim": 768}}

    def embed_score(self, anchors, candidate):
        self.calls.append(("embed_score", anchors, candidate))
        return {"ok": True, "result": {"score": 1.0, "candidate": candidate}}

    def perforate_text(self, text, max_ratio=0.65):
        self.calls.append(("perforate_text", text, max_ratio))
        return {"ok": True, "result": {"text": text, "max_ratio": max_ratio}}

    def sandbox_step(self, **kwargs):
        self.calls.append(("sandbox_step", kwargs))
        return {
            "ok": True,
            "result": {
                "profile": kwargs.get("profile", "minecraft_like"),
                "success": True,
                "state_hash": "a" * 64,
            },
        }

    def search_scope(self, query, **kwargs):
        self.calls.append(("search_scope", query, kwargs))
        return {
            "ok": True,
            "result": {
                "query": query,
                "top_k": kwargs.get("top_k"),
                "corpus_size": len(kwargs.get("documents") or []),
                "method": "hybrid_mrl256_csls_adaptive_scope",
            },
        }

    def pug_extract(self, html, **kwargs):
        self.calls.append(("pug_extract", html, kwargs))
        return {"ok": True, "result": {"pug": html, "html_chars": len(html)}}

    def shutdown(self):
        self.shutdown_calls += 1
        return {
            "ok": True,
            "result": {"status": "shutdown", "released_resident_state": True},
        }


def _decode_lines(text: str) -> list[dict]:
    return [json.loads(line) for line in text.splitlines() if line.strip()]


class McpBridgeStdio(unittest.TestCase):
    def test_initialize_tools_list_and_tools_call_over_stdio(self):
        louis = FakeAdapter("louis-vision")
        logis = FakeAdapter("logis-center")
        factory_calls = {"louis": 0, "logis": 0}

        def make_louis():
            factory_calls["louis"] += 1
            return louis

        def make_logis():
            factory_calls["logis"] += 1
            return logis

        requests = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "unit-test", "version": "1"},
                },
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "capabilities",
                    "arguments": {"project": "louis-vision"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "embed_text",
                    "arguments": {"text": "hello", "role": "query"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "search_scope",
                    "arguments": {"query": "bill of lading", "top_k": 2},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "sandbox_step",
                    "arguments": {"seed": 20261222, "size": 64, "ticks": 1},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": "shutdown", "arguments": {"project": "all"}},
            },
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {"name": "unknown_tool", "arguments": {}},
            },
        ]
        source = io.StringIO(
            "\n".join(json.dumps(request) for request in requests) + "\n"
        )
        sink = io.StringIO()
        server = McpBridgeServer(
            louis_factory=make_louis, logis_factory=make_logis
        )
        self.assertEqual(serve(source, sink, server=server), 0)
        responses = {row["id"]: row for row in _decode_lines(sink.getvalue())}
        self.assertEqual(len(responses), 8)

        init = responses[1]["result"]
        self.assertEqual(init["protocolVersion"], "2025-06-18")
        self.assertEqual(init["serverInfo"]["name"], "benchloop-rust")
        self.assertIn("tools", init["capabilities"])

        tools = responses[2]["result"]["tools"]
        names = {tool["name"] for tool in tools}
        self.assertEqual(
            names,
            {
                "capabilities",
                "embed_text",
                "embed_image",
                "embed_score",
                "perforate",
                "sandbox_step",
                "search_scope",
                "pug_extract",
                "shutdown",
            },
        )
        self.assertTrue(all(tool["inputSchema"]["type"] == "object" for tool in tools))

        caps = responses[3]["result"]
        self.assertFalse(caps["isError"])
        self.assertEqual(caps["structuredContent"]["project"], "louis-vision")
        self.assertEqual(
            json.loads(caps["content"][0]["text"]),
            caps["structuredContent"],
        )

        embedded = responses[4]["result"]
        self.assertFalse(embedded["isError"])
        self.assertEqual(embedded["structuredContent"]["dim"], 768)
        self.assertEqual(embedded["structuredContent"]["backend"], "deterministic_768")

        search = responses[5]["result"]
        self.assertEqual(search["structuredContent"]["query"], "bill of lading")
        self.assertEqual(search["structuredContent"]["top_k"], 2)

        sandbox = responses[6]["result"]
        self.assertEqual(sandbox["structuredContent"]["profile"], "minecraft_like")
        self.assertTrue(sandbox["structuredContent"]["success"])

        shutdown = responses[7]["result"]
        self.assertFalse(shutdown["isError"])
        self.assertEqual(
            shutdown["structuredContent"]["louis-vision"]["status"], "shutdown"
        )
        self.assertEqual(
            shutdown["structuredContent"]["logis-center"]["status"], "shutdown"
        )
        self.assertEqual(factory_calls, {"louis": 1, "logis": 1})
        self.assertEqual(louis.started, 1)
        self.assertEqual(logis.started, 1)
        self.assertEqual(louis.shutdown_calls, 1)
        self.assertEqual(logis.shutdown_calls, 1)
        self.assertEqual(louis.closed, 1)
        self.assertEqual(logis.closed, 1)

        self.assertEqual(responses[8]["error"]["code"], -32602)
        self.assertIn("unknown tool", responses[8]["error"]["message"])

    def test_adapter_failure_and_invalid_params_are_reported(self):
        class FailingAdapter(FakeAdapter):
            def embed_text(self, text, role="document"):
                return {
                    "ok": False,
                    "error": {"kind": "not_ready", "message": "model unavailable"},
                }

        server = McpBridgeServer(louis_factory=lambda: FailingAdapter("louis-vision"))
        response = server.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {"name": "embed_text", "arguments": {"text": "hello"}},
            }
        )
        result = response["result"]
        self.assertTrue(result["isError"])
        self.assertFalse(result["structuredContent"]["ok"])
        self.assertEqual(
            result["structuredContent"]["error"]["kind"], "not_ready"
        )

        invalid = server.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": "embed_text", "arguments": {}},
            }
        )
        self.assertEqual(invalid["error"]["code"], -32602)
        self.assertIn("text", invalid["error"]["message"])


if __name__ == "__main__":
    unittest.main()
