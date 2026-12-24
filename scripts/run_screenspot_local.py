#!/usr/bin/env python3
"""ScreenSpot with louis-vision's eyes alone: the picture token closest to the instruction is where to click.

Right when the clicked point lies inside the target's box, as in the benchmark. No language model, no training.
Local and unofficial. Evaluation only: the card says the set is not for training. Pictures are split by hash;
'dev' may be looked at, 'holdout' is for decisions, a plain baseline reports both.
"""
import argparse
import json
from pathlib import Path

import numpy as np


def load(root: Path, name: str):
    grids = np.fromfile(root / f"{name}.grid.u32", np.uint32).reshape(-1, 2).astype(int)
    vec = np.memmap(root / f"{name}.vec.f16", np.float16, "r").reshape(-1, 768)
    ends = np.cumsum(grids.prod(1))
    assert ends[-1] == len(vec)
    return {p.strip().split("/")[-1]: (g, vec[e - g.prod():e]) for p, g, e in zip(open(root / "pictures.txt"), grids, ends)}


def smooth(m):
    p = np.pad(m, 1, mode="edge")
    return sum(p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx] * (2 - abs(dy)) * (2 - abs(dx)) for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 16


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--picture", default="s280")
    parser.add_argument("--say", default="say_query")
    parser.add_argument("--smooth", action="store_true")
    parser.add_argument("--usual", help="vectors of ordinary instructions (none of the test's); their mean, what a token is close to whatever is said, is taken away")
    parser.add_argument("--out", type=Path)
    a = parser.parse_args()
    items = [json.loads(line) for line in open(a.root / "items.jsonl", encoding="utf-8")]
    say = np.fromfile(a.root / f"{a.say}.emb.f32", np.float32).reshape(-1, 768)
    pictures, usual, rows = load(a.root, a.picture), np.fromfile(a.root / f"{a.usual}.emb.f32", np.float32).reshape(-1, 768).mean(0) if a.usual else 0, []
    for item, v in zip(items, say):
        (h, w), t = pictures[item["img"]]
        t = np.asarray(t, np.float32)
        m = (t @ (v - usual)).reshape(h, w)
        m = smooth(m) if a.smooth else m
        y, x = np.unravel_index(m.argmax(), m.shape)
        (x0, y0, x1, y1), px, py = item["box"], (x + .5) / w, (y + .5) / h
        cx, cy = min(w - 1, int((x0 + x1) / 2 * w)), min(h - 1, int((y0 + y1) / 2 * h))
        rows.append({"hit": x0 <= px <= x1 and y0 <= py <= y1, "near": abs(x - cx) <= 1 and abs(y - cy) <= 1, "middle": x0 <= .5 <= x1 and y0 <= .5 <= y1,
                     "chance": (x1 - x0) * (y1 - y0), "rank": float((m > m[cy, cx]).mean()), "small": (x1 - x0) * w < 1 or (y1 - y0) * h < 1,
                     "part": "dev" if int(item["img"][:2], 16) < 128 else "holdout", "source": {"gitlab": "web", "shop": "web", "forum": "web", "tool": "web"}.get(item["source"], item["source"]), **{k: item[k] for k in ("type", "id")}})
    share = lambda key, some: 100 * float(np.mean([r[key] for r in some]))
    line = lambda name, some: print(f"{name:10s}{len(some):5d}  hit {share('hit', some):5.1f}%  within one token {share('near', some):5.1f}%  | middle of the screen {share('middle', some):4.1f}%  random point {share('chance', some):4.1f}%  tokens above the target {share('rank', some):4.1f}%")
    line("all", rows)
    for key in ("part", "type", "source"):
        for value in sorted({r[key] for r in rows}):
            line(value, [r for r in rows if r[key] == value])
    print(f"target smaller than a token: {share('small', rows):.0f}%")
    if a.out:
        a.out.write_text(json.dumps({str(r["id"]): float(r["hit"]) for r in rows}), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
