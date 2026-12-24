#!/usr/bin/env python3
"""WebMainBench with a language model, scored with the benchmark's own ROUGE-5 F1.

    python scripts/run_webmainbench_official.py answer --root ROOT --out low.jsonl --effort low [--part dev --skip 0 --count 100] [--blind]
    python scripts/run_webmainbench_official.py score  --root ROOT --answers low.jsonl [none.jsonl]

ROOT holds ``webmainbench/webmainbench.jsonl`` (opendatalab/WebMainBench) and ``official/MinerU-HTML`` (a clone of
opendatalab/MinerU-HTML, Apache-2.0; checked with 4bdce7c). From that code come the page simplification, the way chosen
items are cut out of the page, and the published definition of main content; here the model answers with the numbers of
the main items as ranges instead of a label for every item. Needs html2text, jieba, rouge_score, lxml, beautifulsoup4.

Before anything reads a page, the marks the annotators' tool left in it (``cc-select``, ``mark-selected``) are removed:
they give the answer away. With two answer files only what both chose is kept. The model endpoint comes from
OPENAI_BASE_URL and OPENAI_API_KEY. ``--blind`` stores no scores, for pages kept for a decision.
"""
from __future__ import annotations

import argparse
import collections
import json
import logging
import os
import re
import sys
import time
import types
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_webmainbench_local as local  # noqa: E402

MARKS = {"b", "strong", "i", "em", "u", "s", "strike", "del", "code", "span", "font", "a", "small", "big", "q", "cite", "tt", "kbd", "samp"}


def load_upstream(root: Path):
    """The three functions of MinerU-HTML used here, without the packages its other parts need."""
    def stub(name, **content):
        module = types.ModuleType(name)
        module.__dict__.update(content)
        sys.modules[name] = module
        return module

    class Missing:  # selectolax is optional: the code falls back to BeautifulSoup
        def __init__(self, *_):
            raise RuntimeError

    class Record:
        def __init__(self, *_, **content):
            self.__dict__.update(content)

    home = root / "official" / "MinerU-HTML" / "mineru_html"
    stub("selectolax")
    stub("selectolax.parser", HTMLParser=Missing)
    stub("mineru_html").__path__ = [str(home)]
    stub("mineru_html.process").__path__ = [str(home / "process")]
    names = ("MinerUHTMLCase", "MinerUHTMLProcessData", "MinerUHTMLGenerateInput", "MinerUHTMLOutput", "MinerUHTMLParseResult")
    stub("mineru_html.base", **{name: Record for name in names})
    from mineru_html.process.build_prompt import get_full_prompt_long_v2
    from mineru_html.process.map_to_main import extract_main_html
    from mineru_html.process.simplify_html import simplify_html
    sys.setrecursionlimit(20000)
    return simplify_html, extract_main_html, get_full_prompt_long_v2


def f1(right: str, found: str) -> float:
    """``calc_rouge_n_score`` of MinerU-HTML's eval_baselines."""
    import jieba
    from rouge_score.rouge_scorer import _create_ngrams, _score_ngrams
    jieba.setLogLevel(logging.INFO)
    if not right.strip() and not found.strip():
        return 1.0
    return _score_ngrams(_create_ngrams(jieba.lcut(right), 5), _create_ngrams(jieba.lcut(found), 5)).fmeasure


def markdown(html: str) -> str:
    import html2text
    if not html:
        return ""
    convert = html2text.HTML2Text(bodywidth=0)
    convert.ignore_links = convert.ignore_images = True
    return convert.handle(html)


def tidy(html: str) -> str:
    """Take away bold, italic and the like that hold no text; choosing leaves such shells behind."""
    import lxml.html
    if not html.strip():
        return html
    root = lxml.html.fromstring(html)
    for e in reversed(list(root.iter())):
        if e.tag in MARKS and e.getparent() is not None and not len(e) and not (e.text or "").strip():
            e.tail, e.text = (e.text or "") + (e.tail or ""), None
            e.drop_tag()
    return lxml.html.tostring(root, encoding="unicode")


def clean(html: str) -> str:
    return local.MARKS.sub("", html).replace("mark-selected", "")


def instruction(upstream: str) -> str:
    start, end = upstream.index("📦 输出要求："), upstream.index("🔥 情感激励：")
    ranges = ("📦 输出要求：\n只返回属于\"main\"的_item_id编号，用范围表示，例如：12-40,43。\n❗ 不要包含任何解释，不要列出\"other\"的编号\n"
              "❗ 如果不确定某个节点是否属于主体内容，默认为\"other\"（不列出）\n❗ 必须覆盖到页面最后。如果没有主体内容，返回 none\n\n")
    return (upstream[:start] + ranges + upstream[end:]).replace("并为每个_item_id返回分类结果", "并返回所有\"main\"的_item_id范围")


def chosen(answer: str, top: int) -> set[int]:
    out: set[int] = set()
    for a, b in re.findall(r"(\d+)(?:\s*[-–]\s*(\d+))?", answer):
        out.update(range(int(a), min(top - 1, int(b or a)) + 1))
    return {i for i in out if i < top}


def ask(text: str, model: str, effort: str) -> tuple[str, dict]:
    body = {"model": model, "max_tokens": 16000, "temperature": 0, "reasoning_effort": effort, "messages": [{"role": "user", "content": text}]}
    for attempt in range(8):
        try:
            request = urllib.request.Request(
                os.environ["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                {"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"], "Content-Type": "application/json", "User-Agent": "benchloop/1.0"})
            with urllib.request.urlopen(request, timeout=180) as response:
                reply = json.load(response)
                return reply["choices"][0]["message"].get("content") or "", reply.get("usage") or {}
        except urllib.error.HTTPError as error:
            if error.code in (400, 401, 402, 403):
                raise
        except OSError:
            pass
        time.sleep(2 * (attempt + 1))
    return "", {}


def pages(root: Path, part: str, skip: int, count: int):
    n = 0
    with open(root / "webmainbench" / "webmainbench.jsonl", encoding="utf-8") as lines:
        for line in lines:
            page = json.loads(line)
            if part != "all" and local.part(page["url"]) != part:
                continue
            n += 1
            if n > skip + count:
                return
            if n > skip:
                yield page


class Reader:
    def __init__(self, root: Path):
        self.simplify, self.cut, upstream = load_upstream(root)
        self.prompt = instruction(upstream(""))

    def page(self, html: str) -> tuple[str, str, int]:
        shown, mapped = self.simplify(clean(html))
        return shown, mapped, max((int(i) for i in re.findall(r'_item_id="(\d+)"', shown)), default=0) + 1

    def text(self, mapped: str, items: set[int]) -> str:
        return markdown(tidy(self.cut(mapped, {str(i): "main" for i in sorted(items)}))) if items else ""

    def words(self, mapped: str, items: set[int]) -> int:
        import lxml.html
        root = lxml.html.fromstring(mapped)
        return sum(len(local.words(e.text_content())) for e in root.xpath("//*[@_item_id]") if int(e.get("_item_id")) in items)


def answer(args) -> None:
    reader, done = Reader(args.root), set()
    if args.out.exists():
        done = {json.loads(line)["id"] for line in open(args.out, encoding="utf-8")}
    scores, start = [], time.time()
    with open(args.out, "a", encoding="utf-8") as out:
        for page in pages(args.root, args.part, args.skip, args.count):
            if page["track_id"] in done:
                continue
            try:
                shown, mapped, top = reader.page(page["html"])
            except Exception as error:  # a page that cannot be read still counts, as an empty answer
                shown, mapped, top = "", "", 1
                print("not read:", page["url"][:80], type(error).__name__, file=sys.stderr)
            said = ""
            for limit in (160000, 60000, 25000):  # an empty answer is asked for again with less of the page
                if shown and not re.search(r"\d|none", said):
                    said, _ = ask(reader.prompt + shown[:limit], args.model, args.effort)
            row = {"id": page["track_id"], "answer": said, "url": page["url"]}
            if not args.blind:
                row["official"] = f1(page["convert_main_content"], reader.text(mapped, chosen(said, top)) if mapped else "")
                scores.append(row["official"])
            out.write(json.dumps(row) + "\n")
            out.flush()
    print(f"{len(scores)} pages scored {sum(scores) / max(1, len(scores)):.4f}, {time.time() - start:.0f}s")


def score(args) -> None:
    reader, answers = Reader(args.root), []
    for name in args.answers:
        answers.append({(row := json.loads(line))["id"]: row["answer"] for line in open(name, encoding="utf-8")})
    by, missing = collections.defaultdict(list), 0
    for page in pages(args.root, args.part, args.skip, args.count):
        given = [a.get(page["track_id"]) for a in answers]
        missing += given[0] is None
        text = ""
        if given[0]:
            try:
                _, mapped, top = reader.page(page["html"])
                items = chosen(given[0], top)
                for other in given[1:]:
                    both = items & chosen(other or "", top)
                    # a second answer that shares next to nothing with the first is not used
                    items = both if other and reader.words(mapped, both) >= 0.1 * reader.words(mapped, items) else items
                text = reader.text(mapped, items)
            except Exception as error:
                print("not read:", page["url"][:80], type(error).__name__, file=sys.stderr)
        value = f1(page["convert_main_content"], text)
        by["all"].append(value)
        by[page["meta"]["level"]].append(value)
    print(json.dumps({"pages": len(by["all"]), "without_answer": missing, **{k: round(sum(v) / len(v), 4) for k, v in by.items()}}))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["answer", "score"])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--part", choices=["all", "dev", "holdout"], default="all")
    parser.add_argument("--skip", type=int, default=0)
    parser.add_argument("--count", type=int, default=10**9)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--model", default="qwen4-35b-a3b-value")
    parser.add_argument("--effort", default="low")
    parser.add_argument("--blind", action="store_true")
    parser.add_argument("--answers", nargs="+", type=Path)
    args = parser.parse_args()
    answer(args) if args.what == "answer" else score(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
