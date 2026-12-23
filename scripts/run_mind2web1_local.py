#!/usr/bin/env python3
"""Original Mind2Web (2023), offline on CPU, with the official multi-choice protocol.

Follows upstream ``ActionEvaluatorMultiChoice.evaluate_dataset``: the top-k ranked
elements go through a knock-out of five at a time, scored by element accuracy,
operation F1 and step accuracy, micro and macro (per task).  Upstream is CUDA only and
runs one group at a time; here independent groups are batched, in the same order.
``dom_utils.py`` is the unmodified upstream file.

This is a local measurement on a subset of tasks unless ``--tasks 0``: official=false.
Test pages stay outside the repository and only ids and scores are written.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pickle
import random
import re
import sys
import time
from pathlib import Path

SAFE_GLOBALS = {
    ("numpy", "dtype"), ("numpy", "ndarray"), ("numpy.core.multiarray", "scalar"),
    ("numpy._core.multiarray", "scalar"), ("numpy.core.multiarray", "_reconstruct"),
    ("numpy._core.multiarray", "_reconstruct"), ("collections", "defaultdict"),
    ("collections", "OrderedDict"), ("builtins", "dict"), ("builtins", "list"), ("builtins", "int"),
}


class DataOnlyUnpickler(pickle.Unpickler):
    """Load plain containers and numbers; refuse anything that could run code."""

    def find_class(self, module, name):
        if (module, name) not in SAFE_GLOBALS:
            raise pickle.UnpicklingError(f"refused {module}.{name}")
        return super().find_class(module, name)


def pick_tasks(files, count, part):
    """A fixed pseudo-random subset; ``dev`` and ``holdout`` never overlap."""
    ids = []
    for path in files:
        for task in json.loads(path.read_text(encoding="utf-8")):
            ids.append((hashlib.sha256(task["annotation_id"].encode()).hexdigest(), path, task["annotation_id"]))
    ids.sort()
    half = [row for i, row in enumerate(ids) if part == "all" or (i % 2 == 0) == (part == "dev")]
    chosen = half[:count] if count else half
    wanted = collections.defaultdict(set)
    for _, path, task_id in chosen:
        wanted[path].add(task_id)
    for path, names in wanted.items():
        for task in json.loads(path.read_text(encoding="utf-8")):
            if task["annotation_id"] in names:
                yield task


def samples_of(task, scores, ranks):
    for index, action in enumerate(task["actions"]):
        key = f"{task['annotation_id']}_{action['action_uid']}"
        for group in ("pos_candidates", "neg_candidates"):
            for candidate in action[group]:
                candidate["rank"] = int(ranks[key][candidate["backend_node_id"]])
        yield {**{k: action[k] for k in ("action_uid", "operation", "pos_candidates", "neg_candidates", "cleaned_html")},
               "annotation_id": task["annotation_id"], "website": task["website"],
               "confirmed_task": task["confirmed_task"], "previous_actions": task["action_reprs"][:index]}


def format_multichoice(sample, tree, ids, dom):
    """Upstream ``format_input_multichoice`` without the training target."""
    tree = dom.prune_tree(tree, ids)
    context, mapping = dom.get_tree_repr(tree, id_mapping={})
    choices = [[node.attrib["backend_node_id"], " ".join(dom.get_tree_repr(node, id_mapping=mapping)[0].split()[:10])]
               for node in tree.xpath("//*[@backend_node_id]")]
    previous = "".join(f"{a}\n" for a in sample["previous_actions"][-5:]) or "None\n"
    text = ("Based on the HTML webpage above, try to complete the following task:\n"
            f"Task: {sample['confirmed_task']}\nPrevious actions:\n{previous}"
            "What should be the next action? Please select from the following choices "
            "(If the correct action is not in the page above, please select A. 'None of the above'):\n\n"
            "A. None of the above\n")
    text += "".join(f"{chr(66 + i)}. {c[1]}\n" for i, c in enumerate(choices))
    return context, text, choices


def parse_action(text):
    text = text.strip()
    action = re.search(r"Action: (CLICK|SELECT|TYPE)", text)
    value = re.search(r"Value: (.*)$", text, re.MULTILINE)
    return (text[:1] or "A"), ((action.group(1) if action else "") + " " + (value.group(1) if value else "").strip())


def token_f1(pred, label):
    pred, label = set(pred.split()), set(label.split())
    if not pred and not label:
        return 1.0
    hit = len(pred & label)
    return 0.0 if not hit else 2 * hit / (len(pred) + len(label))


class Model:
    def __init__(self, folder, tokenizer, batch):
        import torch
        from transformers import AutoTokenizer, T5Config, T5ForConditionalGeneration

        self.torch, self.batch = torch, batch
        self.tok = AutoTokenizer.from_pretrained(tokenizer)
        # FLAN-T5 has separate input and output word tables; tying them breaks the model.
        config = T5Config.from_pretrained(folder)
        config.tie_word_embeddings = False
        self.net = T5ForConditionalGeneration(config)
        state = torch.load(Path(folder) / "pytorch_model.bin", map_location="cpu", weights_only=True)
        self.net.load_state_dict(state, strict=True)
        loaded = self.net.state_dict()
        wrong = [k for k, v in state.items() if not torch.equal(loaded[k], v)]
        if wrong:
            raise RuntimeError(f"weights changed while loading: {wrong[:3]}")
        self.net.eval()

    def answer(self, prompts):
        out = []
        for start in range(0, len(prompts), self.batch):
            rows = []
            for context, text in prompts[start:start + self.batch]:
                rows.append(self.tok(context, truncation=True, max_length=512, add_special_tokens=False)["input_ids"]
                            + self.tok(text, truncation=True, max_length=512)["input_ids"])
            width = max(map(len, rows))
            pad = self.tok.pad_token_id
            ids = self.torch.tensor([r + [pad] * (width - len(r)) for r in rows])
            mask = self.torch.tensor([[1] * len(r) + [0] * (width - len(r)) for r in rows])
            with self.torch.inference_mode():
                generated = self.net.generate(input_ids=ids, attention_mask=mask, max_new_tokens=50)
            out += self.tok.batch_decode(generated, skip_special_tokens=True)
        return out


def play(sample, top_k, model, dom, etree, rng):
    """Return (element, f1, step) for one action."""
    positives = [c["backend_node_id"] for c in sample["pos_candidates"] if c["rank"] < top_k]
    if not positives:
        return 0, 0.0, 0
    operation = sample["operation"]
    target = operation["op"] + " " + ("" if operation["op"] == "CLICK" else operation["value"].strip())
    queue = positives + [c["backend_node_id"] for c in sample["neg_candidates"] if c["rank"] < top_k]
    rng.shuffle(queue)
    tree = etree.fromstring(sample["cleaned_html"])
    final = None
    while len(queue) > 1:
        groups = max(1, len(queue) // 5)
        batch, queue = [queue[i * 5:i * 5 + 5] for i in range(groups)], queue[groups * 5:]
        inputs = [format_multichoice(sample, tree, ids, dom) for ids in batch]
        for (_, _, choices), text in zip(inputs, model.answer([(c, t) for c, t, _ in inputs])):
            letter, action = parse_action(text)
            index = ord(letter) - ord("B")
            if letter != "A" and 0 <= index < len(choices):
                queue.append(choices[index][0])
                final = (choices[index][0], action)
    if not queue or final is None:
        return 0, 0.0, 0
    element, f1 = int(final[0] in positives), token_f1(final[1], target)
    return element, f1, int(element == 1 and f1 == 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True, help="folder with dom_utils.py, data/ and the model")
    parser.add_argument("--split", choices=["test_task", "test_website", "test_domain"], default="test_task")
    parser.add_argument("--part", choices=["dev", "holdout", "all"], default="dev")
    parser.add_argument("--tasks", type=int, default=20, help="0 = every task of the part")
    parser.add_argument("--top-k", type=int, default=50)
    parser.add_argument("--batch", type=int, default=10)
    parser.add_argument("--recall-only", action="store_true")
    parser.add_argument("--tokenizer", default=None)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.root))
    import dom_utils as dom
    from lxml import etree

    with (args.root / "data" / "scores_all_data.pkl").open("rb") as handle:
        ranking = DataOnlyUnpickler(handle).load()
    files = sorted((args.root / "data" / args.split).glob("*.json"))
    if not files:
        raise SystemExit(f"no files for {args.split}")
    model = None if args.recall_only else Model(args.root / "flan-t5-base", args.tokenizer, args.batch)
    rng = random.Random(123)
    tasks, recall, started = {}, collections.defaultdict(list), time.time()
    for task in pick_tasks(files, args.tasks, args.part):
        rows = []
        for sample in samples_of(task, ranking["scores"], ranking["ranks"]):
            best = min((c["rank"] for c in sample["pos_candidates"]), default=10**9)
            for k in (1, 5, 10, 20, 50):
                recall[k].append(best < k)
            if model:
                rows.append(play(sample, args.top_k, model, dom, etree, rng))
        tasks[task["annotation_id"]] = rows
        print(f"{len(tasks)} tasks, {len(recall[1])} actions, {time.time() - started:.0f}s", file=sys.stderr, flush=True)
    result = {"schema": "mind2web1_local_v1", "official": False, "split": args.split, "part": args.part,
              "tasks": len(tasks), "actions": len(recall[1]), "top_k": args.top_k, "seconds": round(time.time() - started),
              "recall": {f"@{k}": sum(v) / len(v) for k, v in recall.items()}}
    if model:
        flat = [r for rows in tasks.values() for r in rows]
        for i, name in enumerate(("element_acc", "operation_f1", "step_acc")):
            result[name] = sum(r[i] for r in flat) / len(flat)
            result["macro_" + name] = sum(sum(r[i] for r in rows) / len(rows) for rows in tasks.values() if rows) / len(tasks)
        result["task_success"] = sum(all(r[2] for r in rows) for rows in tasks.values()) / len(tasks)
        result["per_task_step_acc"] = {k: sum(r[2] for r in rows) / len(rows) for k, rows in tasks.items() if rows}
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "per_task_step_acc"}, indent=2))


if __name__ == "__main__":
    main()
