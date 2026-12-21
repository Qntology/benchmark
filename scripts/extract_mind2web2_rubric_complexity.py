r"""Probe public Mind2Web 2 dev rubric trees without calling an LLM.

Run with the Mind2Web 2 uv environment so pydantic and the eval-script imports
are available:

    uv run --project C:\Users\HP\bench\Mind2Web-2 python \
        scripts/extract_mind2web2_rubric_complexity.py

The probe replaces Evaluator with a structural fake and supplies synthetic
complete extractions. It counts the root node, matching upstream get_summary().
No answer, network judge, or API key is used.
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


class Node:
    def __init__(self, kind: str, depth: int):
        self.kind = kind
        self.depth = depth


class FakeEvaluator:
    last: "FakeEvaluator | None" = None

    def __init__(self):
        self.nodes: list[Node] = []
        self.root: Node | None = None
        self.verifier = types.SimpleNamespace(logger=logging.getLogger("rubric-probe"))
        FakeEvaluator.last = self

    def initialize(self, *args, **kwargs):
        self.root = Node("root", 0)
        self.nodes.append(self.root)
        return self.root

    def _add(self, kind: str, *args, **kwargs) -> Node:
        parent = kwargs.get("parent")
        if not isinstance(parent, Node):
            parent = self.root
        node = Node(kind, parent.depth + 1 if isinstance(parent, Node) else 1)
        self.nodes.append(node)
        return node

    def add_parallel(self, *args, **kwargs):
        return self._add("parallel", *args, **kwargs)

    def add_sequential(self, *args, **kwargs):
        return self._add("sequential", *args, **kwargs)

    def add_leaf(self, *args, **kwargs):
        return self._add("leaf", *args, **kwargs)

    def add_custom_node(self, *args, **kwargs):
        return self._add("custom_leaf", *args, **kwargs)

    def add_ground_truth(self, *args, **kwargs):
        pass

    def add_custom_info(self, *args, **kwargs):
        pass

    async def verify(self, *args, **kwargs):
        pass

    async def extract(self, template_class=None, **kwargs):
        return dummy(template_class)

    def score(self):
        return 0.0

    def get_summary(self):
        return tree_stats(self.nodes)


def tree_stats(nodes: list[Node]) -> dict[str, int]:
    return {
        "total_nodes": len(nodes),
        "leaf_nodes": sum(node.kind in ("leaf", "custom_leaf") for node in nodes),
        "depth": max(node.depth for node in nodes),
    }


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


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class FakeGoogleMaps:
    def directions(self, *args, **kwargs):
        return []


async def probe(repo: Path) -> dict:
    sys.path.insert(0, str(repo))
    os.environ.setdefault("GOOGLE_MAPS_API_KEY", "AIzaFakeFakeFakeFakeFakeFakeFakeFakeFake")
    try:
        import googlemaps

        googlemaps.Client = lambda *args, **kwargs: FakeGoogleMaps()
    except ImportError:
        pass
    catalog = json.loads(
        (ROOT / "suites" / "mind2web2" / "task_catalog.json").read_text(encoding="utf-8")
    )
    rows = []
    for task in catalog["tasks"]:
        script = repo / task["script"]
        row = {
            "id": task["id"],
            "script": task["script"],
            "script_sha256": task["script_sha256"],
            "script_sha256_matches": script.is_file() and sha256(script) == task["script_sha256"],
        }
        FakeEvaluator.last = None
        try:
            spec = importlib.util.spec_from_file_location(f"rubric_probe_{task['id']}", script)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.Evaluator = FakeEvaluator
            evaluator = FakeEvaluator()
            await module.evaluate_answer(
                evaluator,
                "synthetic complete answer",
                "rubric_probe",
                "answer_1",
                None,
                asyncio.Semaphore(1),
                logging.getLogger("rubric-probe"),
            )
            if FakeEvaluator.last is None:
                raise RuntimeError("eval script did not instantiate Evaluator")
            row.update(FakeEvaluator.last.get_summary())
            row["status"] = "ok"
        except Exception as exc:
            row["status"] = "error"
            row["error"] = f"{type(exc).__name__}: {exc}"
            if FakeEvaluator.last is not None and FakeEvaluator.last.nodes:
                row["partial_tree"] = tree_stats(FakeEvaluator.last.nodes)
        rows.append(row)
    return {
        "schema": "mind2web2_rubric_complexity_v1",
        "suite": "mind2web2",
        "probe": {
            "method": "structural fake Evaluator + synthetic complete extraction",
            "root_included": True,
            "llm_calls": 0,
            "note": (
                "Counts describe the public dev scripts under a complete synthetic "
                "answer shape. They are local complexity features, not official "
                "full-benchmark per-task labels."
            ),
        },
        "task_count": len(rows),
        "tasks": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    args = parser.parse_args()
    result = asyncio.run(probe(args.repo))
    path = ROOT / "suites" / "mind2web2" / "rubric_complexity.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ok = sum(row["status"] == "ok" for row in result["tasks"])
    print(f"wrote {path}: structural probes ok={ok}/{result['task_count']}")


if __name__ == "__main__":
    main()