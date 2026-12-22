"""First blocking critical node attribution for Gate-then-Average trees."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.conversation_judge import (  # noqa: E402
    first_blocking_critical_node,
    score_tree,
)


class FirstBlockingCriticalNode(unittest.TestCase):
    def test_first_failing_critical_child(self):
        tree = {
            "id": "root",
            "strategy": "parallel",
            "children": [
                {"id": "a", "critical": True, "verdict": "pass"},
                {"id": "b", "critical": True, "verdict": "fail"},
                {"id": "c", "critical": False, "verdict": "pass"},
            ],
        }
        self.assertEqual(score_tree(tree), 0.0)
        found = first_blocking_critical_node(tree)
        self.assertEqual(found["id"], "b")
        self.assertEqual(found["path"], ["root", "b"])

    def test_sequential_first_failing_child_blocks(self):
        tree = {
            "id": "root",
            "strategy": "sequential",
            "children": [
                {"id": "a", "critical": False, "verdict": "pass"},
                {"id": "b", "critical": False, "verdict": "fail"},
                {"id": "c", "critical": False, "verdict": "pass"},
            ],
        }
        found = first_blocking_critical_node(tree)
        self.assertEqual(found["id"], "b")
        self.assertEqual(found["path"], ["root", "b"])

    def test_nested_critical_grandchild(self):
        tree = {
            "id": "root",
            "strategy": "parallel",
            "children": [
                {
                    "id": "wrapper",
                    "critical": False,
                    "strategy": "parallel",
                    "children": [
                        {"id": "gate", "critical": True, "verdict": "fail"},
                        {"id": "soft", "critical": False, "verdict": "pass"},
                    ],
                }
            ],
        }
        found = first_blocking_critical_node(tree)
        self.assertEqual(found["id"], "gate")
        self.assertEqual(found["path"], ["root", "wrapper", "gate"])

    def test_all_pass_has_no_blocker(self):
        tree = {
            "id": "root",
            "strategy": "parallel",
            "children": [
                {"id": "a", "critical": True, "verdict": "pass"},
                {"id": "b", "critical": False, "verdict": "fail"},
            ],
        }
        self.assertIsNone(first_blocking_critical_node(tree))


if __name__ == "__main__":
    unittest.main()
