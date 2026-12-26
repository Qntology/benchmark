#!/usr/bin/env python3
"""Rank Mind2Web page elements with logis-center search, next to the official ranker.

For every action the official top-k elements are given to ``bench_search_scope`` as
documents and the task as the query.  Reported is how often a correct element is in the
first 1/5/10, for the official order and for logis-center.  Actions whose correct element
is not in the top-k count as misses for both.  Local measurement: official=false.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_mind2web1_local import DataOnlyUnpickler, pick_tasks, samples_of  # noqa: E402


def describe(node, dom):
    """An element in plain words: its tag, then its labels and visible text."""
    words = []
    for part in node.iter():
        if part.tag == "text":
            words += (part.text or "").split()
        else:
            words += [w for name in sorted(dom.salient_attributes & set(part.attrib)) for w in part.attrib[name].split()]
    return " ".join([str(node.tag), *dict.fromkeys(words)][:40])


class Adapter:
    def __init__(self, binary, model):
        self.proc = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     text=True, encoding="utf-8", env={**os.environ, "PD_MODEL_DIR": model})
        self.count = 0

    def search(self, query, documents):
        self.count += 1
        request = {"id": self.count, "cmd": "bench_search_scope",
                   "args": {"query": query, "top_k": len(documents), "documents": documents}}
        self.proc.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()
        reply = json.loads(self.proc.stdout.readline())
        if not reply.get("ok"):
            raise RuntimeError(str(reply)[:300])
        if reply["result"]["backend"] != "gemma":
            raise RuntimeError("the adapter is running without its embedding model")
        if self.count == 1:  # who answers, for the card
            print(" ".join(f"{name}={reply['result'].get(name)}" for name in ("embedder", "backend", "embed_space_tag") if name == "backend" or name in reply["result"]).replace("backend=", "embedder="), flush=True)
        return [(row["id"], row["dense_score"], row["sparse_score"]) for row in reply["result"]["results"]]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--split", default="test_task")
    parser.add_argument("--part", choices=["dev", "holdout"], default="dev")
    parser.add_argument("--tasks", type=int, default=20)
    parser.add_argument("--top-k", type=int, default=50)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.root))
    import dom_utils as dom
    from lxml import etree

    with (args.root / "data" / "scores_all_data.pkl").open("rb") as handle:
        ranking = DataOnlyUnpickler(handle).load()
    adapter = Adapter(args.binary, args.model)
    hits = {"official": collections.defaultdict(dict), "logis_center": collections.defaultdict(dict)}
    features = {}
    started = time.time()
    for done, task in enumerate(pick_tasks(sorted((args.root / "data" / args.split).glob("*.json")), args.tasks, args.part), 1):
        for sample in samples_of(task, ranking["scores"], ranking["ranks"]):
            right = {c["backend_node_id"] for c in sample["pos_candidates"]}
            pool = sorted((c["rank"], c["backend_node_id"]) for c in sample["pos_candidates"] + sample["neg_candidates"] if c["rank"] < args.top_k)
            official = [node for _, node in pool]
            tree = etree.fromstring(sample["cleaned_html"])
            documents = []
            for node_id in official:
                node = tree.xpath(f'//*[@backend_node_id="{node_id}"]')[0]
                documents.append({"id": node_id, "text": describe(node, dom)})
            previous = sample["previous_actions"][-1] if sample["previous_actions"] else "none"
            found = adapter.search(f"{sample['confirmed_task']} Previous action: {previous}", documents) if documents else []
            key = f"{task['annotation_id']}_{sample['action_uid']}"
            # Numbers only (no page text), so ways of combining the rankings can be tried offline.
            search = {node: (dense, sparse, place) for place, (node, dense, sparse) in enumerate(found)}
            features[key] = {"task": task["annotation_id"], "rows": [
                [node in right, rank, float(ranking["scores"][key][node]), *search.get(node, (None, 0.0, None))] for rank, node in pool]}
            for name, order in (("official", official), ("logis_center", [node for node, _, _ in found])):
                for k in (1, 5, 10):
                    hits[name][k][key] = float(bool(right & set(order[:k])))
        print(f"{done} tasks, {len(hits['official'][1])} actions, {time.time() - started:.0f}s", file=sys.stderr, flush=True)
    summary = {name: {f"@{k}": sum(v.values()) / len(v) for k, v in table.items()} for name, table in hits.items()}
    args.out.write_text(json.dumps({"schema": "mind2web1_rerank_v1", "official": False, "split": args.split, "part": args.part,
                                    "tasks": args.tasks, "actions": len(hits["official"][1]), "recall": summary,
                                    "features": features, "per_action": {n: {str(k): v for k, v in t.items()} for n, t in hits.items()}}) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"bench_search_scope answered {adapter.count} times")


if __name__ == "__main__":
    main()
