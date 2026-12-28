#!/usr/bin/env python3
"""The 545 pages of WebMainBench in detail: text, code, formulas and tables, with the benchmark's own metrics.

    python scripts/run_webmainbench_detail.py PROGRAM [PROGRAM …] --root ROOT [--part dev|holdout|all] [--markdown] [--scores OUT.json] [--jobs 6]

PROGRAM reads lines of {"id", "html"} and answers {"id", "main_html"} (turned into Markdown here with html2text, as the benchmark does for others) or, with
``--markdown``, {"id", "markdown"}. ROOT holds ``webmainbench/WebMainBench_545.jsonl`` and ``official/WebMainBench``. A score is the mean over the pages that
have such a thing in the truth or in the answer; the overall score is the mean of the five, as in the benchmark's table. The benchmark lets a language model
drop prices from the formulas of an answer; that is not done here, so a published score has to be made with its own program.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_webmainbench_local as local  # noqa: E402
import run_webmainbench_official as official  # noqa: E402

FIVE = ("text_edit", "code_edit", "formula_edit", "table_edit", "table_TEDS")


def metrics(root: str):
    """The benchmark's calculator, without the packages that only read files or ask a language model."""
    for name, content in (("jsonlines", {}), ("openai", {"OpenAI": None}), ("dotenv", {"load_dotenv": lambda *_, **__: False})):  # no key is read from a file
        if name not in sys.modules:
            module = types.ModuleType(name)
            module.__dict__.update(content)
            sys.modules[name] = module
    home = Path(root) / "official" / "WebMainBench" / "webmainbench"
    if "webmainbench" not in sys.modules:
        package = types.ModuleType("webmainbench")
        package.__path__ = [str(home)]
        sys.modules["webmainbench"] = package
    from webmainbench.metrics import MetricCalculator
    return MetricCalculator({"use_llm": False})


def score(job: tuple[str, str, str]) -> dict[str, float]:
    root, answer, truth = job
    found = metrics(root).calculate_all(predicted_content=answer, groundtruth_content=truth)
    return {name: found[name].score for name in FIVE if name in found and found[name].success}


def answers(program: Path, pages: list[dict], markdown: bool) -> list[str]:
    asked = "".join(json.dumps({"id": number, "html": official.clean(page["html"])}) + "\n" for number, page in enumerate(pages))
    said = subprocess.run([str(program)], input=asked, capture_output=True, encoding="utf-8", check=True).stdout
    rows = {row["id"]: row for row in map(json.loads, filter(str.strip, said.split("\n")))}
    return [rows[number]["markdown"] if markdown else official.markdown(rows[number]["main_html"] or "") for number in range(len(pages))]


def table(rows: list[dict[str, float]]) -> dict[str, float]:
    means = {name: sum(row[name] for row in rows if name in row) / max(1, sum(name in row for row in rows)) for name in FIVE}
    return {"overall": sum(means.values()) / len(FIVE), **means}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("programs", type=Path, nargs="+")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--part", choices=["dev", "holdout", "all"], default="dev")
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--scores", type=Path)
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    with open(args.root / "webmainbench" / "WebMainBench_545.jsonl", encoding="utf-8") as lines:
        pages = [page for page in map(json.loads, lines) if args.part == "all" or local.part(page["url"]) == args.part]
    for program in args.programs:
        said = answers(program, pages, args.markdown)
        with ProcessPoolExecutor(args.jobs) as pool:
            rows = list(pool.map(score, [(str(args.root), answer, page["groundtruth_content"]) for answer, page in zip(said, pages)], chunksize=2))
        if missing := [name for name in FIVE if not any(name in row for row in rows)]:
            print(f"STOP: {', '.join(missing)} did not run on any page; that is no score of 0")
            return 1
        print(f"DETAIL {program.stem} {args.part} {len(pages)} pages: " + ", ".join(f"{name} {value:.4f}" for name, value in table(rows).items())
              + " | pages with it: " + ", ".join(str(sum(name in row for row in rows)) for name in FIVE))
        if args.scores:
            args.scores.write_text(json.dumps({page["track_id"]: row for page, row in zip(pages, rows)}), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
