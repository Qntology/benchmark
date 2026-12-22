"""OpenCode air-gap configuration and plugin source guards."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

CONFIG_PATH = ROOT / "opencode.jsonc"
PLUGIN_PATH = ROOT / ".opencode" / "plugins" / "bench-airgap.ts"


def strip_jsonc_comments(text: str) -> str:
    lines: list[str] = []
    for line in text.splitlines():
        output: list[str] = []
        in_string = False
        escaped = False
        index = 0
        while index < len(line):
            char = line[index]
            if in_string:
                output.append(char)
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    in_string = False
            elif char == '"':
                in_string = True
                output.append(char)
            elif char == "/" and index + 1 < len(line) and line[index + 1] == "/":
                break
            else:
                output.append(char)
            index += 1
        lines.append("".join(output))
    return "\n".join(lines)


def load_config() -> dict:
    return json.loads(strip_jsonc_comments(CONFIG_PATH.read_text(encoding="utf-8")))


def permission_pairs(entries: list[dict]) -> set[tuple[str, str, str]]:
    return {
        (entry.get("action"), entry.get("resource"), entry.get("effect"))
        for entry in entries
    }


class AirgapConfig(unittest.TestCase):
    def test_config_contains_triple_airgap_deny_rules(self):
        config = load_config()
        self.assertEqual(config["default_agent"], "loop-engineer")
        self.assertTrue(config["snapshots"])
        self.assertEqual(config["update"], "disable")
        self.assertIn("./.opencode/plugins/bench-airgap.ts", config["plugins"])

        expected_denies = {
            ("read", "suites/*/rubric_trees_probe.json", "deny"),
            ("read", "suites/*/reference_trajectories.json", "deny"),
            ("read", "**/eval_scripts/**", "deny"),
            ("read", "**/evaluation_scripts/**", "deny"),
            ("read", "**/upstream/**", "deny"),
            ("read", "*.env*", "deny"),
            ("edit", "ledger/**", "deny"),
            ("edit", "suites/**", "deny"),
        }
        global_permissions = permission_pairs(config["permissions"])
        self.assertTrue(expected_denies <= global_permissions)

        loop_engineer = config["agents"]["loop-engineer"]["permissions"]
        self.assertTrue(expected_denies <= permission_pairs(loop_engineer))
        self.assertIn(("shell", "python -m unittest *", "allow"), permission_pairs(loop_engineer))

        bench_judge = config["agents"]["bench-judge"]
        self.assertEqual(bench_judge["steps"], 1)
        judge_permissions = permission_pairs(bench_judge["permissions"])
        self.assertEqual(judge_permissions, {("*", "*", "deny")})

        policies = {
            (entry.get("action"), entry.get("resource"), entry.get("effect"))
            for entry in config["policies"]
        }
        self.assertIn(("skill.use", "*:*", "deny"), policies)
        self.assertIn(("tool.use", "shell:git push *main*", "deny"), policies)
        self.assertIn(("tool.use", "shell:git push *--force*", "deny"), policies)

    def test_variants_are_arrays_and_mcp_is_isolated(self):
        config = load_config()
        model = config["providers"]["local_judge_server"]["models"]["webjudge-7b"]
        variants = model["variants"]
        self.assertIsInstance(variants, list)
        self.assertEqual([variant["id"] for variant in variants], ["deterministic"])
        self.assertEqual(variants[0]["body"]["temperature"], 0.0)

        servers = config["mcp"]["servers"]
        pd_mcp = servers["pd-mcp"]
        self.assertEqual(pd_mcp["type"], "local")
        self.assertFalse(pd_mcp["codemode"])
        self.assertEqual(pd_mcp["command"], ["{env:PD_MCP_BIN}"])
        self.assertEqual(pd_mcp["environment"]["PD_DATA_DIR"], "{env:PD_SANDBOX_DATA_DIR}")
        self.assertEqual(
            pd_mcp["environment"]["PD_SANDBOX_DATA_DIR"], "{env:PD_SANDBOX_DATA_DIR}"
        )
        rust = servers["benchloop-rust"]
        self.assertEqual(rust["command"], ["python", "-m", "benchloop.mcp_bridge"])
        self.assertFalse(rust["codemode"])

    def test_plugin_source_has_forbidden_rules_and_dual_hooks(self):
        source = PLUGIN_PATH.read_text(encoding="utf-8")
        for token in (
            "rubric_trees_probe",
            "reference_trajectories",
            "eval_scripts",
            "evaluation_scripts",
            "osunlp/Mind2Web-2",
            "osworld_v2_tasks",
            "cargo tauri dev",
            "--device cpu",
        ):
            self.assertIn(token, source, token)
        for marker in (
            "FORBIDDEN_TOKENS",
            "FORBIDDEN_PATTERNS",
            "export function guardToolCall",
            "tool.execute.before",
            "execute.before",
            "async server()",
            "async setup(ctx",
            "BENCHLOOP_TRACK",
            "OFFICIAL_LOOP_R",
            "BENCHLOOP_ACTIVE_LEVER_REPO",
            "blocked tool call: arguments reference a forbidden",
            "blocked edit: target path is outside BENCHLOOP_ACTIVE_LEVER_REPO",
            "export default benchAirgapPlugin",
        ):
            self.assertIn(marker, source, marker)
        self.assertIn(
            "blocked edit: target path is outside BENCHLOOP_ACTIVE_LEVER_REPO",
            source,
        )
        self.assertIn(
            "edits and shell commands are disabled while BENCHLOOP_TRACK=OFFICIAL_LOOP_R",
            source,
        )


if __name__ == "__main__":
    unittest.main()
