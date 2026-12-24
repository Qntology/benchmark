#!/usr/bin/env python3
"""Main-content extraction on WebMainBench pages, offline, with logis-center's page outline.

The measure follows the benchmark's primary one, ROUGE-5 F1 against the annotated main content, but is a
local reimplementation: words for spaced scripts, single characters for Chinese, Japanese and Thai (upstream:
jieba), and markdown signs are dropped on both sides. Numbers are therefore close to the published ones, not equal.

Pages are split by a hash of their site, so one site never sits on both sides: 'dev' may be looked at,
'holdout' is for decisions only. The data is for evaluation: nothing of it goes into the repositories.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import subprocess
import urllib.parse
from pathlib import Path

WORD = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\u0e00-\u0e7f]|[^\W_]+")
LINK = re.compile(r"!?\[([^\]]*)\]\([^)\s]*(?:\s+\"[^\"]*\")?\)")


def words(text: str) -> list[str]:
    return WORD.findall(LINK.sub(r"\1", text).lower())


def rouge(found: list[str], right: list[str], n: int = 5) -> float:
    if not right or not found:
        return float(found == right)
    n = min(n, len(right), len(found))
    grams = lambda w: collections.Counter(tuple(w[i:i + n]) for i in range(len(w) - n + 1))
    a, b = grams(found), grams(right)
    same = sum((a & b).values())
    return 2 * same / (sum(a.values()) + sum(b.values())) if same else 0.0


def part(url: str) -> str:
    site = ".".join(urllib.parse.urlparse(url).netloc.lower().split(".")[-2:])
    return "holdout" if hashlib.sha256(site.encode()).digest()[0] >= 64 else "dev"


class Adapter:
    """logis-center's benchmark adapter, one long-lived process."""

    def __init__(self, exe: str):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8")
        self.n = 0

    def call(self, name: str, args: dict) -> dict:
        self.n += 1
        self.p.stdin.write(json.dumps({"id": self.n, "cmd": name, "args": args}) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())


def body_text(html: str) -> str:
    import lxml.html
    tree = lxml.html.document_fromstring(html.encode("utf-8", "ignore"), parser=lxml.html.HTMLParser(encoding="utf-8"))
    for e in tree.xpath("//script|//style|//noscript|//template|//svg|//comment()"):
        e.drop_tree()
    return " ".join(tree.xpath("//body//text()"))


def pug_text(pug: str) -> str:
    """The words of an outline's body, without tags and attributes."""
    out, tag = [], re.compile(r"[a-zA-Z][\w:-]*(?:\[(?:[^\[\]\"]|\"(?:[^\"\\]|\\.)*\")*\])*(?:\s*\|)?\s?")
    lines = pug.split("\n")
    start = next((i for i, l in enumerate(lines) if re.match(r"\s*body\b", l)), 0)
    for line in lines[start:]:
        line = line.strip()
        out.append(line.lstrip("| ") if line.startswith("|") else tag.sub("", line, count=1))
    return "\n".join(out)


# marks the annotators' tool left in the pages; they could give the answer away
MARKS = re.compile(r"\s(?:data-anno-[\w-]*|cc-[\w-]*|imt-[\w-]*|mark-[\w-]*|marked-[\w-]*)(?:=(?:\"[^\"]*\"|'[^']*'|[^\s>]*))?")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True, help="webmainbench.jsonl")
    parser.add_argument("--part", choices=["dev", "holdout"], default="dev")
    parser.add_argument("--how", default="body", help="body: all visible text; otherwise an adapter mode such as detail or main")
    parser.add_argument("--logis-center")
    parser.add_argument("--pages", type=int, default=300)
    parser.add_argument("--skip", type=int, default=0)
    parser.add_argument("--show", type=int, default=0)
    parser.add_argument("--out", type=Path)
    a = parser.parse_args()
    adapter = Adapter(a.logis_center) if a.how != "body" else None
    scores, level, failed, seen = {}, collections.defaultdict(list), 0, 0
    with open(a.data, encoding="utf-8") as lines:
        for line in lines:
            page = json.loads(line)
            if part(page["url"]) != a.part or not page.get("convert_main_content"):
                continue
            seen += 1
            page["html"] = MARKS.sub("", page["html"]).replace("mark-selected", "")
            assert not re.search(r"mark-selected|cc-select\s*=", page["html"])
            if seen <= a.skip:
                continue
            if adapter:
                name = "bench_main_text" if a.how == "main" else "bench_pug_extract"
                reply = adapter.call(name, {"html": page["html"], "mode": a.how})
                failed += not reply.get("ok")
                answer = reply.get("result") or {}
                text = answer.get("text") or pug_text(answer.get("pug") or "")
            else:
                text = body_text(page["html"])
            scores[page["track_id"]] = rouge(words(text), words(page["convert_main_content"]))
            level[page["meta"]["level"]].append(scores[page["track_id"]])
            if a.show and len(scores) <= a.show:
                print(json.dumps({"url": page["url"], "score": scores[page["track_id"]], "answer": str(answer)[:300] if adapter else "", "found": text[:300], "right": page["convert_main_content"][:300]}))
            if len(scores) >= a.pages:
                break
    mean = lambda v: round(sum(v) / max(1, len(v)), 4)
    print(json.dumps({"how": a.how, "part": a.part, "pages": len(scores), "rouge5_f1": mean(list(scores.values())), "failed": failed, **{k: mean(v) for k, v in sorted(level.items())}}))
    if a.out:
        a.out.write_text(json.dumps(scores), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
