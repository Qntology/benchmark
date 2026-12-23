#!/usr/bin/env python3
"""Collect the action model's confidence in every candidate element (Mind2Web, offline).

The official protocol knocks candidates out in random groups of five, so one unlucky
group loses the right element.  This asks the same model the same questions, but reads
the probability of each answer letter instead of only the winner, over several random
groupings.  A candidate's value is log P(its letter) - log P("none of the above").
Only numbers are written, so ways of choosing can be compared offline.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_mind2web1_local import DataOnlyUnpickler, Model, format_multichoice, pick_tasks, samples_of  # noqa: E402


def letter_scores(model, prompts, sizes):
    """log P(letter) - log P(A) of the first answer token, for each prompt's choices."""
    torch, tok = model.torch, model.tok
    letters = [tok(chr(65 + i), add_special_tokens=False)["input_ids"][0] for i in range(26)]
    out = []
    for start in range(0, len(prompts), model.batch):
        rows = [tok(c, truncation=True, max_length=512, add_special_tokens=False)["input_ids"]
                + tok(t, truncation=True, max_length=512)["input_ids"] for c, t in prompts[start:start + model.batch]]
        width = max(map(len, rows))
        ids = torch.tensor([r + [tok.pad_token_id] * (width - len(r)) for r in rows])
        mask = torch.tensor([[1] * len(r) + [0] * (width - len(r)) for r in rows])
        with torch.inference_mode():
            logits = model.net(input_ids=ids, attention_mask=mask,
                               decoder_input_ids=torch.zeros((len(rows), 1), dtype=torch.long)).logits[:, 0]
        for row, size in zip(logits.log_softmax(-1), sizes[start:start + model.batch]):
            out.append([float(row[letters[i + 1]] - row[letters[0]]) for i in range(size)])
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--split", default="test_task")
    parser.add_argument("--part", choices=["dev", "holdout"], default="dev")
    parser.add_argument("--tasks", type=int, default=20)
    parser.add_argument("--top-k", type=int, default=50)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--batch", type=int, default=10)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.root))
    import dom_utils as dom
    from lxml import etree

    with (args.root / "data" / "scores_all_data.pkl").open("rb") as handle:
        ranking = DataOnlyUnpickler(handle).load()
    model = Model(args.root / "flan-t5-base", args.tokenizer, args.batch)
    rng, started, table = random.Random(123), time.time(), {}
    files = sorted((args.root / "data" / args.split).glob("*.json"))
    for done, task in enumerate(pick_tasks(files, args.tasks, args.part), 1):
        for sample in samples_of(task, ranking["scores"], ranking["ranks"]):
            key = f"{task['annotation_id']}_{sample['action_uid']}"
            right = {c["backend_node_id"] for c in sample["pos_candidates"]}
            pool = sorted((c["rank"], c["backend_node_id"]) for c in sample["pos_candidates"] + sample["neg_candidates"] if c["rank"] < args.top_k)
            values = {node: [] for _, node in pool}
            if right & set(values):  # without a correct candidate every method scores zero
                tree = etree.fromstring(sample["cleaned_html"])
                prompts, choices = [], []
                for _ in range(args.rounds):
                    order = list(values)
                    rng.shuffle(order)
                    for i in range(0, len(order), 5):
                        context, text, options = format_multichoice(sample, tree, order[i:i + 5], dom)
                        prompts.append((context, text))
                        choices.append([o[0] for o in options])
                for nodes, scores in zip(choices, letter_scores(model, prompts, [len(c) for c in choices])):
                    for node, score in zip(nodes, scores):
                        values[node].append(score)
            table[key] = {"task": task["annotation_id"],
                          "rows": [[node in right, rank, float(ranking["scores"][key][node]), values[node]] for rank, node in pool]}
        print(f"{done} tasks, {len(table)} actions, {time.time() - started:.0f}s", file=sys.stderr, flush=True)
    args.out.write_text(json.dumps({"schema": "mind2web1_confidence_v1", "official": False, "split": args.split,
                                    "part": args.part, "features": table}) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
