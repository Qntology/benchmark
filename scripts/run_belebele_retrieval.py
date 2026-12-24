#!/usr/bin/env python3
"""Belebele as retrieval: find the passage a question was asked about, by dot product, in twelve languages.

The passages of one language (488) are the collection. Scored inside each language and across languages (question
in one, passages in another). Local and unofficial: Belebele itself is a multiple-choice reading test, and many of
its questions ("according to the passage ...") name nothing to search for, so 1.0 cannot be reached.
Evaluation only; its authors ask not to train on it.
"""
import argparse
import json
from pathlib import Path

import numpy as np


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, help="passages/questions .meta.jsonl and .emb.f32")
    parser.add_argument("--out", type=Path, help="reciprocal rank per question, inside languages")
    a = parser.parse_args()
    meta = {n: [json.loads(line) for line in open(a.root / f"{n}.meta.jsonl", encoding="utf-8")] for n in ("passages", "questions")}
    vec = {n: np.fromfile(a.root / f"{n}.emb.f32", np.float32).reshape(-1, 768) for n in meta}
    lang = {n: np.array([m["lang"] for m in meta[n]]) for n in meta}
    names = list(dict.fromkeys(lang["passages"]))
    # The files are ordered differently. A question is the same in every language by its link and number, so the
    # passages take the numbers of the first language, through the questions asked about them.
    asked = {n: {(m["link"], m["number"]): m["gold"] for m in meta["questions"] if m["lang"] == n} for n in names}
    first = asked[names[0]]
    same = {n: {local: first[key] for key, local in asked[n].items()} for n in names}
    for n in names:
        ok = asked[n].keys() == first.keys() and all(same[n][local] == first[key] for key, local in asked[n].items())
        assert ok and len(set(same[n].values())) == len(same[n]) == (lang["passages"] == n).sum(), f"{n}: passages do not line up"
    passages = {n: vec["passages"][lang["passages"] == n][np.argsort([same[n][i] for i in range(len(same[n]))])] for n in names}
    gold = np.array([first[m["link"], m["number"]] for m in meta["questions"]])
    rank = {}
    for q in names:
        for p in names:
            s = vec["questions"][lang["questions"] == q] @ passages[p].T
            g = gold[lang["questions"] == q]
            rank[q, p] = 1 + (s > s[np.arange(len(g)), g][:, None]).sum(1)
    inside = {n: rank[n, n] for n in names}
    mean = lambda f: float(np.mean([f(r) for r in inside.values()]))
    across = [rank[q, p] for q in names for p in names if q != p]
    print("inside one language: recall@1 %.3f  recall@5 %.3f  MRR %.3f" % (mean(lambda r: (r == 1).mean()), mean(lambda r: (r <= 5).mean()), mean(lambda r: (1 / r).mean())))
    print("across languages:    recall@1 %.3f  recall@5 %.3f  MRR %.3f" % tuple(np.mean([f(r) for r in across]) for f in (lambda r: (r == 1).mean(), lambda r: (r <= 5).mean(), lambda r: (1 / r).mean())))
    print("lang  own r@1  MRR | asked in it, others' passages r@1 | its passages, asked in others r@1")
    for n in names:
        own = inside[n]
        ask = np.mean([(rank[n, p] == 1).mean() for p in names if p != n])
        found = np.mean([(rank[q, n] == 1).mean() for q in names if q != n])
        print(f"{n:4s}  {(own == 1).mean():.3f}   {(1 / own).mean():.3f} | {ask:.3f} | {found:.3f}")
    if a.out:
        rows = {n: [m for m in meta["questions"] if m["lang"] == n] for n in names}
        a.out.write_text(json.dumps({f"{n}-{i}": float(1 / r) for n in names for i, r in enumerate(inside[n]) if rows[n]}), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
