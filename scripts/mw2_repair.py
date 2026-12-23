#!/usr/bin/env python3
"""Second pass over finished Mind2Web 2 answers: mend the statements their pages do not back.

For every answer, ``mw2_evidence`` compares each statement with the page linked next to it
(EmbeddingGemma 2, dot product).  The agent then sees only what looks wrong: links that do
not open, facts the page does not contain, and the closest passage found.  It has the same
search and fetch tools as before and returns the whole answer again.

    python mw2_repair.py --tasks tasks.json --answers IN/<agent> --out OUT/<agent> --log-dir LOG

Neither rubrics nor scores are read.  An answer without findings is copied unchanged, so
before and after can be compared answer by answer.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mw2_evidence as evidence  # noqa: E402
import mw2_research_agent as agent  # noqa: E402

ENGINE = threading.Lock()  # one embedding job on the graphics card at a time
CLOSER = 0.03  # another page of the answer is this much closer to the statement than the linked one
MOST = 24

PROMPT = """An automatic check compared every statement of your answer below with the page linked next to it. It lists only what may be wrong; it can be mistaken, so look before you change anything.

{findings}

For each finding:
- "does not open": link a page that opens and shows the same fact, or add one next to the link if the task asks for that site.
- "not on the page": open the page (and its further parts) and look. If the fact is there, keep it and word it as the page does. If not, find the page that shows it, or correct the fact.
- "another page fits better": the link may be the wrong one of the pages you read. Look, and link the page that shows the fact.
Then check that every requirement of the task still has its own statement and link.

Change nothing that is already right: keep the items, the structure and the links that hold. Return the complete answer between <answer> and </answer> tags.

Your answer:
{answer}"""


def findings_of(report):
    lines = []
    for row in report:
        away = row["elsewhere"]
        if away and row["score"] is not None and away["score"] > row["score"] + CLOSER:
            lines.append((1, f'- "another page fits better": {row["pages"][0]["url"]}\n  statement: {row["claim"][:300]}\n  closer: {away["url"]}\n  its passage: {away["passage"][:300]}'))
        for page in row["pages"]:
            if not page["readable"]:
                lines.append((0, f'- "does not open": {page["url"]}\n  statement: {row["claim"][:300]}'))
            elif page["absent"] and len(row["pages"]) == 1:
                lines.append((2, f'- "not on the page" ({", ".join(page["absent"][:5])}): {page["url"]}\n  statement: {row["claim"][:300]}\n  closest passage: {page["passage"][:300]}'))
    return [text for _, text in sorted(lines, key=lambda x: x[0])][:MOST]


def check(answer):
    claims = evidence.claims_of(answer)
    pages = evidence.read_all((u for c in claims for u in c["urls"]), agent._page_text)
    engine = evidence.windows_engine()

    def vectors(texts, role):
        with ENGINE:
            return evidence.embed(engine, texts, role)

    return evidence.judge(claims, pages, vectors)


def mend(task, source, target, log_dir, steps):
    started, answer = time.time(), source.read_text(encoding="utf-8")
    record = {"task_id": task["task_id"], "answer": source.name}
    if target.is_file() and target.stat().st_size:
        return {**record, "status": "kept"}
    report = check(answer)
    findings = findings_of(report)
    log = Path(log_dir) / task["task_id"]
    log.mkdir(parents=True, exist_ok=True)
    (log / f"{source.stem}.evidence.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not findings:
        shutil.copyfile(source, target)
        return {**record, "status": "clean", "claims": len(report)}
    messages = [
        {"role": "system", "content": agent.SYSTEM.format(today=datetime.now(timezone.utc).strftime("%B %d, %Y"))},
        {"role": "user", "content": task["task_description"]},
        {"role": "user", "content": PROMPT.format(findings="\n".join(findings), answer=answer)},
    ]
    final, calls = agent._loop(messages, f"repair-{task['task_id']}-{source.stem}", steps)
    final = agent._extract(final).strip()
    changed = len(final) >= 0.6 * len(answer)  # a comment instead of an answer changes nothing
    target.write_text((final if changed else answer).rstrip("\n") + "\n", encoding="utf-8")
    (log / f"{source.stem}.trace.json").write_text(json.dumps(messages, ensure_ascii=False), encoding="utf-8")
    return {**record, "status": "mended" if changed else "unchanged", "claims": len(report), "findings": len(findings),
            "tool_calls": calls, "seconds": round(time.time() - started)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", required=True)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--log-dir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--steps", type=int, default=16)
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    jobs = [(task, path) for task in json.loads(Path(args.tasks).read_text(encoding="utf-8"))
            for path in sorted((args.answers / task["task_id"]).glob("answer_*.md"))]
    failed = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool, (args.log_dir / "progress.jsonl").open("a", encoding="utf-8") as progress:
        futures = {pool.submit(mend, task, path, args.out / task["task_id"] / path.name, args.log_dir, args.steps): (task["task_id"], path.name)
                   for task, path in jobs}
        for future in as_completed(futures):
            try:
                record = future.result()
            except Exception as exc:
                failed += 1
                record = {"task_id": futures[future][0], "answer": futures[future][1], "status": "error", "error": f"{type(exc).__name__}: {str(exc)[:300]}"}
            progress.write(json.dumps(record, ensure_ascii=False) + "\n")
            progress.flush()
    print("REPAIR_DONE", len(jobs), "answers,", failed, "failed", json.dumps(agent.STATS))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
