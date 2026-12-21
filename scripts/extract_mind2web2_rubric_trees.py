r"""Dump Mind2Web 2 public-dev rubric tree skeletons without an LLM.

This is the companion to ``extract_mind2web2_rubric_complexity.py``: the same
structural fake Evaluator is used, but this script keeps the parent/child
relationships, node ids, descriptions, critical flags and aggregation
strategies.  The resulting skeletons are the input for conversation judgments
(``ledger/conversation_judgments.jsonl``).

Run with the Mind2Web 2 uv environment::

    uv run --project C:\Users\HP\bench\Mind2Web-2 python \
        scripts/extract_mind2web2_rubric_trees.py

No answer, network judge or API key is used.  A synthetic complete extraction
drives the fixed-size loops (3 patents/movies, 2 events, 5 authors).
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.util
import inspect
import json
import logging
import os
import sys
import types
import typing
from pathlib import Path

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPO = Path(r"C:\Users\HP\bench\Mind2Web-2")
OUT = ROOT / "suites" / "mind2web2" / "rubric_trees_probe.json"


class Node:
    def __init__(
        self,
        kind: str,
        node_id: str,
        desc: str = "",
        critical: bool = False,
        strategy: str = "parallel",
        depth: int = 0,
    ):
        self.kind = kind
        self.id = node_id
        self.desc = desc
        self.critical = critical
        self.strategy = strategy
        self.depth = depth
        self.children: list["Node"] = []
        self.result: bool | None = None

    def to_dict(self) -> dict:
        data = {
            "id": self.id,
            "kind": self.kind,
            "desc": self.desc,
            "critical": self.critical,
            "strategy": self.strategy,
            "depth": self.depth,
        }
        if self.result is not None:
            data["result"] = self.result
        if self.children:
            data["children"] = [child.to_dict() for child in self.children]
        return data


class FakeEvaluator:
    last: "FakeEvaluator | None" = None

    def __init__(self):
        self.root: Node | None = None
        self.nodes: list[Node] = []
        self.used: set[str] = set()
        self.verifier = types.SimpleNamespace(logger=logging.getLogger("rubric-tree-probe"))
        FakeEvaluator.last = self

    def _unique_id(self, base: str) -> str:
        if base not in self.used:
            self.used.add(base)
            return base
        counter = 1
        while f"{base}_{counter}" in self.used:
            counter += 1
        unique = f"{base}_{counter}"
        self.used.add(unique)
        return unique

    def initialize(self, *args, **kwargs):
        strategy = kwargs.get("strategy", "parallel")
        strategy = getattr(strategy, "value", strategy)
        self.root = Node(
            "root",
            "root",
            kwargs.get("task_description", ""),
            False,
            str(strategy),
            0,
        )
        self.used.add("root")
        self.nodes.append(self.root)
        return self.root

    def _add(self, kind, id, desc="", parent=None, critical=False, strategy="parallel", result=None):
        parent_node = parent if isinstance(parent, Node) else self.root
        node = Node(kind, self._unique_id(id), desc, critical, strategy, parent_node.depth + 1)
        node.result = result
        parent_node.children.append(node)
        self.nodes.append(node)
        return node

    def add_parallel(self, id, desc, parent=None, **kwargs):
        return self._add("parallel", id, desc, parent, kwargs.get("critical", False), "parallel")

    def add_sequential(self, id, desc, parent=None, **kwargs):
        return self._add("sequential", id, desc, parent, kwargs.get("critical", False), "sequential")

    def add_leaf(self, id, desc, parent=None, critical=False, score=0.0, status="initialized", **kwargs):
        return self._add("leaf", id, desc, parent, critical, "parallel")

    def add_custom_node(self, result, id, desc, parent=None, critical=True, **kwargs):
        return self._add("custom_leaf", id, desc, parent, critical, "parallel", bool(result))

    def add_ground_truth(self, *args, **kwargs):
        pass

    def add_custom_info(self, *args, **kwargs):
        pass

    async def verify(self, *args, **kwargs):
        pass

    async def extract(self, template_class=None, **kwargs):
        return dummy(template_class)

    def get_summary(self):
        return {"final_score": 0.0}

    def score(self):
        return 0.0


def dummy(tp):
    """Build a complete synthetic extraction so all fixed-size loops execute."""
    if tp is None:
        return None
    origin = typing.get_origin(tp)
    args = typing.get_args(tp)
    if origin in (list, typing.List):
        return [dummy(args[0]) for _ in range(8)]
    if origin in (dict, typing.Dict):
        return {}
    if origin in (typing.Union, types.UnionType):
        non_none = [arg for arg in args if arg is not type(None)]
        return dummy(non_none[0]) if non_none else None
    if tp is str:
        return "dummy"
    if tp is bool:
        return True
    if tp is int:
        return 1
    if tp is float:
        return 1.0
    if inspect.isclass(tp) and issubclass(tp, BaseModel):
        fields = getattr(tp, "model_fields", None) or getattr(tp, "__fields__", {})
        values = {}
        for name, field in fields.items():
            annotation = (
                getattr(field, "annotation", None)
                or getattr(field, "outer_type_", None)
                or str
            )
            values[name] = dummy(annotation)
        try:
            return tp(**values)
        except Exception:
            try:
                return tp()
            except Exception:
                return None
    return None


async def probe(repo: Path) -> dict:
    sys.path.insert(0, str(repo))
    os.environ.setdefault("GOOGLE_MAPS_API_KEY", "AIzaFakeFakeFakeFakeFakeFakeFakeFakeFake")
    try:
        import googlemaps

        googlemaps.Client = lambda *args, **kwargs: types.SimpleNamespace(
            directions=lambda *a, **k: []
        )
    except ImportError:
        pass
    catalog = json.loads(
        (ROOT / "suites" / "mind2web2" / "task_catalog.json").read_text(encoding="utf-8")
    )
    result: dict[str, dict] = {}
    for task in catalog["tasks"]:
        script = repo / task["script"]
        if not script.is_file() or hashlib.sha256(script.read_bytes()).hexdigest() != task["script_sha256"]:
            print("skip (script missing or sha mismatch)", task["id"])
            continue
        FakeEvaluator.last = None
        try:
            spec = importlib.util.spec_from_file_location(f"rubric_tree_probe_{task['id']}", script)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.Evaluator = FakeEvaluator
            await module.evaluate_answer(
                FakeEvaluator(),
                "synthetic complete answer",
                "rubric_tree_probe",
                "answer_1",
                None,
                asyncio.Semaphore(1),
                logging.getLogger("rubric-tree-probe"),
            )
            evaluator = FakeEvaluator.last
            if evaluator is None or evaluator.root is None:
                raise RuntimeError("eval script did not instantiate Evaluator")
            result[task["id"]] = evaluator.root.to_dict()
            print(task["id"], "nodes", len(evaluator.nodes))
        except Exception as exc:
            print("error", task["id"], type(exc).__name__, exc)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    args = parser.parse_args()
    result = asyncio.run(probe(args.repo))
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT}: trees={len(result)}")


if __name__ == "__main__":
    main()
