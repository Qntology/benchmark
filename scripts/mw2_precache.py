#!/usr/bin/env python3
"""Cache the pages cited in Mind2Web 2 answers with the official crawler.

Runs upstream ``batch_answer_cache.process_cache`` without its LLM URL extraction:
the answers spell out every URL, so the URL list is written first and upstream
then skips that step.  With ``--follow`` it keeps picking up new answers until
the given log contains GEN_END.  Pages that show a captcha are left as they are;
they are for a person to review in the official Cache Manager.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--agent", required=True)
    parser.add_argument("--pages", type=int, default=4)
    parser.add_argument("--follow", type=Path, default=None)
    args = parser.parse_args()
    sys.path.insert(0, str(args.upstream))
    from batch_answer_cache import process_cache
    from mind2web2.utils.url_tools import regex_find_urls

    root = args.answers / args.agent
    out = args.cache / args.agent
    out.mkdir(parents=True, exist_ok=True)
    seen_files: set[Path] = set()
    done: dict[str, dict[str, list[str]]] = {}
    while True:
        finished = args.follow is None or "GEN_END" in args.follow.read_text(errors="replace")
        fresh = [p for p in sorted(root.glob("*/answer_*.md")) if p not in seen_files]
        for path in fresh:
            seen_files.add(path)
            task = path.parent.name
            known = done.setdefault(task, {})
            urls = {str(u).rstrip(".,;") for u in regex_find_urls(path.read_text(encoding="utf-8"))}
            new = {u: [path.name] for u in sorted(urls) if u not in known}
            for url in urls & set(known):
                known[url].append(path.name)
            known.update(new)

            def write(mapping, extra=None):
                (out / f"{task}.json").write_text(json.dumps({
                    "agent_name": args.agent, "task_id": task,
                    "total_unique_urls": len(mapping), "all_unique_urls": sorted(mapping),
                    "urls": mapping, "url_types": {}, **(extra or {})},
                    ensure_ascii=False, indent=2), encoding="utf-8")

            if new:
                write(new)
                try:
                    asyncio.run(process_cache(args.agent, task, max_concurrent_pages=args.pages,
                                              overall_timeout=120, answers_root=args.answers,
                                              cache_root=args.cache))
                except Exception as exc:
                    print(f"CACHE_ERROR {task}: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
            write(known)
            print(f"CACHED {task}/{path.name} new_urls={len(new)}", flush=True)
        if finished and not fresh:
            print("PRECACHE_END", flush=True)
            return 0
        if not fresh:
            time.sleep(20)


if __name__ == "__main__":
    raise SystemExit(main())
