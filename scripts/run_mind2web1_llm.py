#!/usr/bin/env python3
"""Let a larger model make the final choice in Mind2Web (offline pages, API model).

The best ``--shortlist`` candidates go to the API model, which picks the element and the
operation: the best of the official ranking, or, with ``--confidence`` (a file from
run_mind2web1_confidence.py), the ones the small action model is surest of.  Scoring is the official one (element accuracy, operation F1,
step accuracy, macro over tasks).  This is not the paper's MindAct setup, and the API
model may have met the 2023 benchmark in training, so report it separately.
"""
from __future__ import annotations

import argparse
import collections
import copy
import json
import os
import queue
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_mind2web1_local import DataOnlyUnpickler, pick_tasks, samples_of, token_f1  # noqa: E402
from run_mind2web1_rerank import describe  # noqa: E402

KEYS: "queue.Queue[str]" = queue.Queue()  # one request at a time per key
for _name in ("OPENAI_API_KEY", "EXTEND_API_KEY"):
    if os.environ.get(_name):
        KEYS.put(os.environ[_name])

PROMPT = """You operate a website for a user, one action at a time.

Task: {task}
Actions already done, in order:
{previous}

Part of the current page:
{page}

Elements you can act on:
{options}

Which single element should be acted on NEXT to make progress on the task, and how? Continue from the actions already done; do not repeat them. CLICK for links, buttons and checkboxes; TYPE to enter text; SELECT to choose from a dropdown (value = the option text).
Answer with one line of JSON: {{"element": <number>, "action": "CLICK|TYPE|SELECT", "value": "<text or empty>"}}"""


# How people who record such tasks go about it; learned from development tasks, names no site.
HABITS = """
The answer is compared with what a careful person did by hand, one step at a time:
- They set every condition of the task that this page offers (place, dates, number of people, type, size, price, sorting) before they press Search, Apply, Submit, Continue or Book. As long as such a condition is still unset or shows another value, it comes next.
- They go through fields and filters in the order in which they stand on the page, top to bottom.
- They use the page's own menus, filters and sorting rather than a link that happens to name the thing.
- A closed field that only shows its current choice ("All cities", "1 Room") is opened with a CLICK before anything in it can be chosen.
- When a control and something around it or inside it are both listed, they mean the control itself: the input rather than its label, the picture or button rather than the box around it.
"""


def numbered(tree, order, etree):
    """Put [[1]], [[2]], ... in front of the elements that can be chosen, and return the same tree."""
    place = {node: i for i, node in enumerate(order, 1)}
    for node in list(tree.iter()):
        index = place.get(node.attrib.get("backend_node_id"))
        if index:
            mark = etree.Element("text")
            mark.text = f"[[{index}]]"
            if node.getparent() is None:
                node.insert(0, mark)
            else:
                node.addprevious(mark)
    return tree


class Outline:
    """logis-center's page outline (`logis-pug`), one long-lived process."""

    def __init__(self, binary, mode):
        self.mode = mode
        self.withheld = 0  # pages its guard against leaked wallet phrases would not let through
        self.proc = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")

    def __call__(self, tree, etree):
        for node in list(tree.iter()):
            if node.tag == "text":
                node.tag = "span"
            node.attrib.pop("backend_node_id", None)
        html = etree.tostring(tree, method="html").decode()
        self.proc.stdin.write(json.dumps({"id": 1, "cmd": "bench_pug_extract", "args": {"html": html, "mode": self.mode}}) + "\n")
        self.proc.stdin.flush()
        reply = json.loads(self.proc.stdout.readline())
        if not reply.get("ok"):
            if reply["error"]["kind"] == "blocked_input":
                self.withheld += 1
                return None
            raise RuntimeError(str(reply)[:300])
        return re.sub(r"\n +", lambda m: "\n" + " " * ((len(m[0]) - 1) // 4), reply["result"]["pug"])


def ask(prompt, effort):
    body = {"model": os.environ["CORALBRICKS_MODEL"], "max_tokens": 4000, "temperature": 0,
            "reasoning_effort": effort, "messages": [{"role": "user", "content": prompt}]}
    for attempt in range(8):
        key = KEYS.get()
        try:
            request = urllib.request.Request(
                os.environ["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                {"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "benchloop/1.0"})
            with urllib.request.urlopen(request, timeout=180) as response:
                return json.load(response)["choices"][0]["message"].get("content") or ""
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 402, 403):
                raise
        except OSError:
            pass
        finally:
            KEYS.put(key)
        time.sleep(3 * (attempt + 1))
    raise RuntimeError("the model did not answer")


def parse(text, count):
    for found in reversed(re.findall(r"\{[^{}]*\}", text)):
        try:
            data = json.loads(found)
            index = int(data["element"])
        except (ValueError, KeyError, TypeError):
            continue
        if 1 <= index <= count:
            action = str(data.get("action", "CLICK")).upper()
            return index - 1, action + " " + ("" if action == "CLICK" else str(data.get("value") or "").strip())
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--confidence", type=Path)
    parser.add_argument("--split", default="test_task")
    parser.add_argument("--part", choices=["dev", "holdout"], default="dev")
    parser.add_argument("--tasks", type=int, default=20)
    parser.add_argument("--shortlist", type=int, default=10)
    parser.add_argument("--effort", default="low")
    parser.add_argument("--page", choices=["plain", "numbered", "outline", "action"], default="plain",
                        help="plain: as upstream; numbered: with the candidates' numbers; outline: numbered, by logis-center; action: the same, keeping all a user can act on")
    parser.add_argument("--logis-center", help="its benchmark adapter, for --page outline or action")
    parser.add_argument("--habits", action="store_true", help="tell the model how the recorded steps were made")
    parser.add_argument("--log", type=Path, help="write every choice next to the right one (development tasks only)")
    parser.add_argument("--show", type=int, default=0, help="print this many prompts and stop")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.root))
    import dom_utils as dom
    from lxml import etree

    with (args.root / "data" / "scores_all_data.pkl").open("rb") as handle:
        ranking = DataOnlyUnpickler(handle).load()
    features = json.loads(args.confidence.read_text(encoding="utf-8"))["features"] if args.confidence else None
    outline = Outline(args.logis_center, {"outline": "full_content", "action": "action"}[args.page]) if args.page in ("outline", "action") else None
    jobs, results = [], {}
    for task in pick_tasks(sorted((args.root / "data" / args.split).glob("*.json")), args.tasks, args.part):
        for sample in samples_of(task, ranking["scores"], ranking["ranks"]):
            key = f"{task['annotation_id']}_{sample['action_uid']}"
            right = {c["backend_node_id"] for c in sample["pos_candidates"]}
            pool = sorted((c["rank"], c["backend_node_id"]) for c in sample["pos_candidates"] + sample["neg_candidates"] if c["rank"] < 50)
            if features is None:
                nodes = dict(pool)
                rows = [[node in right, rank, 0.0, [-rank]] for rank, node in pool] if right & set(nodes.values()) else []
            else:
                nodes = {c["rank"]: c["backend_node_id"] for c in sample["pos_candidates"] + sample["neg_candidates"]}
                rows = [r for r in features[key]["rows"] if r[3]]
            if not rows:  # no correct element among the candidates: wrong for every method
                results[key] = (task["annotation_id"], 0, 0.0, 0)
                continue
            top = [nodes[r[1]] for r in sorted(rows, key=lambda r: -sum(r[3]) / len(r[3]))[:args.shortlist]]
            tree = etree.fromstring(sample["cleaned_html"])
            order = [n.attrib["backend_node_id"] for n in tree.iter() if n.attrib.get("backend_node_id") in set(top)]
            options = "\n".join(f"{i}. {describe(tree.xpath(f'//*[@backend_node_id=\"{n}\"]')[0], dom)}" for i, n in enumerate(order, 1))
            pruned = dom.prune_tree(tree, order)
            if args.page != "plain":
                pruned = numbered(pruned, order, etree)
            text = outline(copy.deepcopy(pruned), etree) if outline else None
            if text:
                page = text[:9000]
            else:
                page = " ".join(dom.get_tree_repr(pruned, id_mapping={})[0].split()[:1500])
            previous = "\n".join(sample["previous_actions"]) or "(none)"
            op = sample["operation"]
            target = op["op"] + " " + ("" if op["op"] == "CLICK" else op["value"].strip())
            jobs.append((key, task["annotation_id"], order, right, target, PROMPT.format(
                task=sample["confirmed_task"], previous=previous, page=page, options=options)))
            if args.habits:
                jobs[-1] = (*jobs[-1][:5], jobs[-1][5].replace("\nAnswer with one line", HABITS + "\nAnswer with one line"))

    if args.show:
        print("\n=====\n".join(job[5] for job in jobs[:args.show]))
        return

    def run(job):
        key, task, order, right, target, prompt = job
        answer = parse(ask(prompt, args.effort), len(order))
        if answer is None:
            return key, (task, 0, 0.0, 0)
        element, f1 = int(order[answer[0]] in right), token_f1(answer[1], target)
        log.append({"key": key, "task": task, "chosen": answer[0] + 1, "said": answer[1], "target": target, "element": element, "f1": f1,
                    "right": [i for i, n in enumerate(order, 1) if n in right], "prompt": prompt})
        return key, (task, element, f1, int(element == 1 and f1 == 1))

    if args.log and args.part != "dev":
        raise SystemExit("choices are logged for development tasks only")
    started, log = time.time(), []
    with ThreadPoolExecutor(max_workers=max(1, KEYS.qsize())) as pool:
        for done, (key, row) in enumerate(pool.map(run, jobs), 1):
            results[key] = row
            if done % 25 == 0:
                print(f"{done}/{len(jobs)} {time.time() - started:.0f}s", file=sys.stderr, flush=True)
    by_task = collections.defaultdict(list)
    for task, *row in results.values():
        by_task[task].append(row)
    mean = lambda i: sum(sum(r[i] for r in rows) / len(rows) for rows in by_task.values()) / len(by_task)  # noqa: E731
    summary = {"schema": "mind2web1_llm_choice_v1", "official": False, "split": args.split, "part": args.part,
               "tasks": len(by_task), "actions": len(results), "shortlist": args.shortlist, "effort": args.effort, "page": args.page, "habits": args.habits, "pages_withheld": outline.withheld if outline else 0,
               "macro_element_acc": mean(0), "macro_operation_f1": mean(1), "macro_step_acc": mean(2),
               "task_success": sum(all(r[2] for r in rows) for rows in by_task.values()) / len(by_task),
               "per_task_step_acc": {t: sum(r[2] for r in rows) / len(rows) for t, rows in by_task.items()}}
    if args.log:
        args.log.write_text(json.dumps(log, ensure_ascii=False), encoding="utf-8")
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_task_step_acc"}))


if __name__ == "__main__":
    main()
