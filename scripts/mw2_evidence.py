#!/usr/bin/env python3
"""Does the linked page show what the answer says?  Claims against page passages, by dot product.

Mind2Web 2 checks every statement of an answer against the page linked next to it.  This
does the same beforehand, without a language model: each statement is embedded with the
fact-checking role of EmbeddingGemma 2 (the engine of premium-discount), each passage of
the linked page as a document, and the largest dot product says how well the page backs
the statement.  Numbers and names that the best passage lacks are listed as well.

    python mw2_evidence.py ANSWER.md OUT.json [--embed COMMAND]

The report is an input for the agent's own review.  It never sees tasks' rubrics or scores.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LINK = re.compile(r"\[([^\]]*)\]\((https?://[^\s)]+)\)")
BARE = re.compile(r"(?<!\()\bhttps?://[^\s)\]>]+")
WORDS, STEP = 70, 45  # a passage is this many words, the next one starts so many further on
MAX_PASSAGES = 3000
LEADS = 6  # passages of a page, per statement, that share the most telling words with it


def claims_of(markdown):
    """Every line that links to a page: its text without the links, under its heading, and the pages."""
    heading, out = "", []
    for line in markdown.splitlines():
        title = re.match(r"\s*(?:#+\s+|\*\*)(.+?)(?:\*\*)?:?\s*$", line)
        urls = [u.rstrip(".,;") for _, u in LINK.findall(line)] or [u.rstrip(".,;") for u in BARE.findall(line)]
        if title and not urls:
            heading = title[1].strip("*# ")
            continue
        text = LINK.sub(lambda m: "" if re.match(r"https?:|source|link|page|\d+$", m[1].strip(), re.I) else m[1], line)
        text = re.sub(r"\s+", " ", re.sub(r"[*_`>|]+|^\s*[-+]\s+", " ", BARE.sub("", text))).strip(" -–—:;,.()[]")
        if urls and len(text) >= 12:
            out.append({"claim": f"{heading}: {text}" if heading and heading.lower() not in text.lower() else text,
                        "urls": list(dict.fromkeys(urls))})
    return out


def passages_of(text):
    words = text.split()
    if not words:
        return []
    starts = range(0, max(1, len(words) - WORDS + STEP), STEP)
    return [" ".join(words[i:i + WORDS]) for i in starts][:MAX_PASSAGES]


def facts_of(text):
    """What a page must literally contain: numbers and capitalised names."""
    numbers = re.findall(r"\d[\d,.]*\d|\d", text)
    names = re.findall(r"\b[A-Z][\w'&-]+(?:\s+[A-Z][\w'&-]+)+", text)
    return list(dict.fromkeys([n.strip(".,") for n in numbers] + names))


def read_all(urls, read):
    """Page texts, eight at a time; what cannot be read cannot back anything."""
    def one(url):
        try:
            return read(url)
        except Exception:
            return None
    urls = list(dict.fromkeys(urls))
    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(zip(urls, pool.map(one, urls)))


def leads(claim, passages):
    """Which passages are worth comparing: shared words, the rarer on this page the better, and the first one."""
    word = re.compile(r"\w+")
    bags = [set(word.findall(p.lower())) for p in passages]
    wanted = set(word.findall(claim.lower()))
    often = {w: sum(w in b for b in bags) for w in wanted}
    value = [sum(math.log(1 + len(bags) / often[w]) for w in wanted & b) for b in bags]
    return set(sorted(range(len(bags)), key=lambda i: -value[i])[:LEADS]) | ({0} if bags else set())


def plain(text):
    """For looking things up: small letters, and 1,234 written as 1234."""
    return re.sub(r"(?<=\d),(?=\d{3})", "", text.lower())


def embed(command, texts, role):
    """Unit vectors of the texts from the Rust engine."""
    with tempfile.TemporaryDirectory(dir=command["dir"]) as folder:
        source, target = Path(folder) / "t.jsonl", Path(folder) / "v"
        source.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in texts), encoding="utf-8")
        subprocess.run([*command["run"], command["path"](source), command["path"](target), role], check=True, capture_output=True, timeout=600)
        data = Path(str(target) + ".emb.f32").read_bytes()
    size = len(data) // 4 // len(texts)
    return [struct.unpack_from(f"<{size}f", data, i * size * 4) for i in range(len(texts))]


def judge(claims, pages, vectors):
    """`pages`: url -> text or None.  `vectors(texts, role)` gives one unit vector per text."""
    passages, source, at = [], [], {}  # at: (claim, url) -> places in `passages`
    for url, text in pages.items():
        found, placed = passages_of(text or ""), {}
        for n, claim in enumerate(claims):
            if url in claim["urls"]:
                at[n, url] = []
                for i in sorted(leads(claim["claim"], found)):
                    if i not in placed:
                        placed[i] = len(passages)
                        passages.append(found[i])
                        source.append(url)
                    at[n, url].append(placed[i])
    asked = vectors([c["claim"] for c in claims], "factcheck") if claims else []
    known = vectors(passages, "document") if passages else []
    report = []
    for n, (claim, a) in enumerate(zip(claims, asked)):
        best = []
        for url in claim["urls"]:
            places = at.get((n, url), [])
            scored = max(((sum(x * y for x, y in zip(a, known[i])), i) for i in places), default=(None, None))
            page = plain(pages.get(url) or "")
            best.append({"url": url, "readable": bool(places), "score": scored[0],
                         "passage": passages[scored[1]] if scored[1] is not None else "",
                         "absent": [f for f in facts_of(claim["claim"]) if plain(f) not in page] if places else []})
        # The absolute value says little (0.7 to 0.9 for nearly everything): what counts is whether
        # another page of this answer comes closer to the statement than the one it links to.
        own = {i for url in claim["urls"] for i in at.get((n, url), [])}
        other = max(((sum(x * y for x, y in zip(a, known[i])), i) for i in range(len(passages)) if i not in own and source[i] not in claim["urls"]), default=None)
        report.append({"claim": claim["claim"], "pages": best,
                       "elsewhere": {"url": source[other[1]], "score": other[0], "passage": passages[other[1]]} if other else None,
                       "score": max((b["score"] for b in best if b["score"] is not None), default=None)})
    return report


def windows_engine():
    """The engine lives on the Windows side; from WSL it is called through cmd.exe."""
    home = Path("/mnt/c/Users/lp/bench/safety")
    if home.exists():
        def path(p):
            return "C:\\" + str(p)[len("/mnt/c/"):].replace("/", "\\")
        return {"dir": str(home), "run": ["/mnt/c/Windows/System32/cmd.exe", "/c", "C:\\Users\\lp\\bench\\safety\\embed.cmd"], "path": path}
    return {"dir": "C:/Users/lp/bench/safety", "run": ["cmd", "/c", "C:\\Users\\lp\\bench\\safety\\embed.cmd"], "path": lambda p: str(p)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("answer", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from mw2_research_agent import _page_text
    claims = claims_of(args.answer.read_text(encoding="utf-8"))
    pages = read_all((u for c in claims for u in c["urls"]), _page_text)
    engine = windows_engine()
    report = judge(claims, pages, lambda texts, role: embed(engine, texts, role))
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(claims), "claims,", sum(v is not None for v in pages.values()), "of", len(pages), "pages readable")


if __name__ == "__main__":
    main()
