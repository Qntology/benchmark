#!/usr/bin/env python3
"""Deep-research agent that writes Mind2Web 2 answers (needs bs4; PyMuPDF for PDFs).

The agent sees nothing but the task description.  It has no filesystem or shell
tool, never reads the evaluation scripts, and refuses to open pages that publish
the benchmark itself (tasks, rubrics, scripts).  Scores are never an input.

    python mw2_research_agent.py --tasks tasks.json --out answers/<agent> \
        --log-dir rollout --runs 3 --workers 5

``tasks.json`` is ``[{"task_id": ..., "task_description": ...}, ...]``.
Existing non-empty answers are kept, so an interrupted run resumes.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import queue
import re
import socket
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = os.environ.get("OPENAI_BASE_URL", "").rstrip("/")
MODEL = os.environ.get("MW2_AGENT_MODEL") or os.environ.get("CORALBRICKS_MODEL", "")
EFFORT = os.environ.get("MW2_AGENT_EFFORT", "high")

# Pages that publish the benchmark's own tasks/rubrics are off limits.
BLOCKED = re.compile(
    r"mind2web[-_]?2|osunlp|osu-nlp-group|2506\.21506|m2w2", re.IGNORECASE
)

# Reader proxies and scraping services would get around a site's own refusal.
PROXIES = re.compile(r"r\.jina\.ai|scraper|scrapingbee|12ft\.io|webcache\.google|translate\.goog", re.IGNORECASE)

SEARCH_SLOTS = threading.Semaphore(int(os.environ.get("MW2_SEARCH_SLOTS", "8")))
# Each API key's subscription allows one request at a time: one slot per key.
KEY_POOL: "queue.Queue[str]" = queue.Queue()
for _name in ("OPENAI_API_KEY", "EXTEND_API_KEY"):
    if os.environ.get(_name):
        KEY_POOL.put(os.environ[_name])
RATE_LIMIT_WAIT_S = 1800
STATS_LOCK = threading.Lock()
STATS = {"llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cost_usd": 0.0,
         "tool_calls": 0, "tool_errors": 0, "rate_limited": 0, "search_limited": 0, "search_cost_usd": 0.0, "exa_calls": 0, "llm_seconds": 0.0}


def _bump(**kw):
    with STATS_LOCK:
        for key, value in kw.items():
            STATS[key] += value


def _post(url, payload, headers, timeout):
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "research-agent/1.0", **headers})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def chat(messages, tools=None, max_tokens=16000):
    payload = {"model": MODEL, "messages": messages, "max_tokens": max_tokens}
    if EFFORT:
        payload["reasoning_effort"] = EFFORT
    if tools:
        payload["tools"] = tools
    last = None
    attempt = 0
    limited_since = None
    while attempt < 7:
        try:
            key = KEY_POOL.get()
            try:
                began = time.time()
                data = json.loads(_post(f"{BASE_URL}/chat/completions", payload,
                                        {"Authorization": f"Bearer {key}"}, 600))
                _bump(llm_seconds=time.time() - began)
            finally:
                KEY_POOL.put(key)
            usage = data.get("usage") or {}
            _bump(llm_calls=1, prompt_tokens=usage.get("prompt_tokens") or 0,
                  completion_tokens=usage.get("completion_tokens") or 0,
                  cost_usd=float(usage.get("cost") or 0))
            return data["choices"][0]["message"]
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code}: {exc.read()[:300]!r}"
            if exc.code in (401, 402, 403):
                raise RuntimeError(last) from None
            if exc.code == 429:
                _bump(rate_limited=1)
                limited_since = limited_since or time.time()
                if time.time() - limited_since > RATE_LIMIT_WAIT_S:
                    break
                try:
                    wait = float(exc.headers.get("Retry-After") or 5)
                except ValueError:
                    wait = 5.0
                time.sleep(min(300.0, max(2.0, wait)))
                continue
        except Exception as exc:  # network/JSON errors are retried
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(min(60, 2 ** attempt))
        attempt += 1
    raise RuntimeError(f"chat failed: {last}")


def _mcp(url, name, arguments, timeout=90, headers=None):
    body = _post(url, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": name, "arguments": arguments}},
                 {"Accept": "application/json, text/event-stream", **(headers or {})}, timeout)
    if not body.lstrip().startswith("{"):
        lines = [line[5:].strip() for line in body.splitlines() if line.startswith("data:")]
        body = lines[-1] if lines else "{}"
    data = json.loads(body)
    if data.get("error"):
        raise RuntimeError(str(data["error"])[:300])
    result = data.get("result") or {}
    text = "\n".join(part.get("text", "") for part in result.get("content") or [])
    if result.get("isError"):
        raise RuntimeError(text[:300])
    return text


class SearchUnavailable(RuntimeError):
    """Search quota is exhausted; the answer must not be written without research."""


SEARCH_RETRY_AT = {"exa": 0.0, "parallel": 0.0}
# Paid Exa keys, used in order: the next one takes over when credits run out.
# Paid search is off since 2026-12-24: only the model keys may cost money. Without a key the free endpoints are used.
EXA_KEYS = [os.environ[n] for n in ("EXA_API_KEY", "EXA_API_KEY2") if os.environ.get(n)]
if os.environ.get("ALLOW_PAID_SEARCH") != "1":
    EXA_KEYS = []
SEARCH_MAX_WAIT_S = float(os.environ.get("MW2_SEARCH_MAX_WAIT_S", "0"))


def _exa_api(tool, arguments, headers):
    """Same two Exa operations through the keyed REST API, with cost tracking."""
    if tool == "web_search_exa":
        data = json.loads(_post("https://api.exa.ai/search", {
            "query": arguments["query"], "type": "auto", "numResults": arguments["numResults"],
            "contents": {"highlights": {"query": arguments["objective"], "maxCharacters": 2000}}},
            headers, 60))
        text = "\n".join(
            f"Title: {row.get('title')}\nURL: {row.get('url')}\nPublished: {row.get('publishedDate')}\n"
            + "\n".join(row.get("highlights") or []) for row in data.get("results") or [])
    else:
        data = json.loads(_post("https://api.exa.ai/contents", {
            "urls": arguments["urls"], "text": {"maxCharacters": arguments["offset"] + 20000}},
            headers, 90))
        text = "\n".join((row.get("text") or "")[arguments["offset"]:]
                         for row in data.get("results") or [])
    _bump(search_cost_usd=float((data.get("costDollars") or {}).get("total") or 0), exa_calls=1)
    return text


def _provider(name, tool, arguments):
    """Call a search provider, remembering when its rate limit resets."""
    if time.time() < SEARCH_RETRY_AT[name]:
        raise SearchUnavailable(f"{name} rate limited")
    url, headers = "https://mcp.exa.ai/mcp", {}
    if name == "parallel":
        url = "https://search.parallel.ai/mcp"
        if os.environ.get("PARALLEL_API_KEY"):
            headers = {"Authorization": f"Bearer {os.environ['PARALLEL_API_KEY']}"}
    elif EXA_KEYS:
        headers = {"x-api-key": EXA_KEYS[0]}
    try:
        if name == "exa" and headers:
            return _exa_api(tool, arguments, headers)
        return _mcp(url, tool, arguments, headers=headers)
    except urllib.error.HTTPError as exc:
        if exc.code == 402 and name == "exa" and headers:
            with STATS_LOCK:
                if len(EXA_KEYS) > 1 and EXA_KEYS[0] == headers["x-api-key"]:
                    EXA_KEYS.pop(0)
            if EXA_KEYS[0] != headers["x-api-key"]:
                return _provider(name, tool, arguments)
        if exc.code == 402:  # credits used up: do not try this provider again
            SEARCH_RETRY_AT[name] = time.time() + 86400
            _bump(search_limited=1)
            raise SearchUnavailable(f"{name} credits exhausted") from None
        if exc.code != 429:
            raise
        try:
            wait = float(exc.headers.get("Retry-After") or 30)
        except ValueError:
            wait = 30.0
        SEARCH_RETRY_AT[name] = time.time() + wait
        _bump(search_limited=1)
        raise SearchUnavailable(f"{name} rate limited for {wait:.0f}s") from None


def _filter_blocks(text):
    """Drop result blocks that point at the benchmark's own pages."""
    blocks = re.split(r"\n(?=Title: )", text)
    return "\n".join(block for block in blocks if not BLOCKED.search(block))


def _parallel_search(objective, queries, session):
    text = _provider("parallel", "web_search",
                {"objective": objective, "search_queries": queries,
                 "session_id": session, "model_name": MODEL})
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return "" if BLOCKED.search(text) else text
    rows = []
    for row in data.get("results") or []:
        excerpt = "\n".join(row.get("excerpts") or [])
        if BLOCKED.search((row.get("url") or "") + (row.get("title") or "") + excerpt):
            continue
        rows.append(f"Title: {row.get('title')}\nURL: {row.get('url')}\n"
                    f"Published: {row.get('publish_date')}\n{excerpt[:2500]}")
    return "\n\n".join(rows)


def _exa_search(objective, queries, session):
    return _filter_blocks(_provider("exa", "web_search_exa",
                               {"query": queries[0], "objective": objective, "numResults": 8}))


def tool_search(args, session):
    objective = str(args.get("objective") or "")
    queries = [str(q) for q in (args.get("queries") or []) if str(q).strip()][:3] or [objective]
    providers = [_exa_search, _parallel_search]
    if args.get("engine") == "b":
        providers.reverse()
    errors = []
    deadline = time.time() + SEARCH_MAX_WAIT_S
    failures = 0
    while True:
        limited = 0
        for provider in providers:
            try:
                with SEARCH_SLOTS:
                    text = provider(objective or queries[0], queries, session)
                if text.strip():
                    return text[:24000]
                errors.append(f"{provider.__name__}: no results")
            except SearchUnavailable as exc:
                limited += 1
                errors.append(str(exc))
            except Exception as exc:
                errors.append(f"{provider.__name__}: {type(exc).__name__} {str(exc)[:160]}")
        if limited == len(providers):
            reset = min(SEARCH_RETRY_AT.values())
            if reset > deadline:
                raise SearchUnavailable("all search providers are rate limited")
            time.sleep(max(1.0, reset - time.time() + 1))
            continue
        failures += 1
        if failures >= 3:
            break
        time.sleep(4 * failures)
    _bump(tool_errors=1)
    return "SEARCH FAILED: " + " | ".join(errors[-4:])


def _assert_public(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    for info in socket.getaddrinfo(host, None):
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise ValueError("address is not public")


class _PublicRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _assert_public(newurl)
        if BLOCKED.search(newurl):
            raise ValueError("this site is not allowed")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _page_text(url):
    """Read a page directly; sites that refuse automated access stay unread."""
    _assert_public(url)
    opener = urllib.request.build_opener(_PublicRedirects)
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; research-agent/1.0)",
        "Accept": "text/html,application/pdf,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.8"})
    with opener.open(request, timeout=30) as response:
        kind = response.headers.get_content_type()
        charset = response.headers.get_content_charset() or "utf-8"
        data = response.read(25_000_000)
    if kind == "application/pdf" or data[:5] == b"%PDF-":
        import fitz
        with fitz.open(stream=data, filetype="pdf") as doc:
            return "\n".join(page.get_text() for page in doc)
    text = data.decode(charset, "replace")
    if "html" not in kind and "<html" not in text[:2000].lower():
        return text
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(text, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for tag in soup(["script", "style", "noscript", "svg", "template"]):
        tag.decompose()
    for link in soup.find_all("a", href=True):
        label = link.get_text(" ", strip=True)
        target = urllib.parse.urljoin(url, link["href"])
        if label and target.startswith("http") and len(target) < 200:
            link.replace_with(f"[{label}]({target})")
    lines = (re.sub(r"[ \t\xa0]+", " ", line).strip() for line in soup.get_text("\n").splitlines())
    return f"Title: {title}\nURL: {url}\n" + "\n".join(line for line in lines if line)


def tool_fetch(args, session):
    url = str(args.get("url") or "").strip()
    if not re.match(r"https?://", url):
        return "ERROR: url must start with http:// or https://"
    if BLOCKED.search(url):
        return "ERROR: this site is not allowed"
    if PROXIES.search(url):
        return "ERROR: proxies and scraping services are not allowed; use another source"
    offset = max(0, int(args.get("offset") or 0))
    errors = []

    try:
        text = _page_text(url)
        if len(text) > 500:
            if BLOCKED.search(text[:3000]):
                return "ERROR: this site is not allowed"
            part = text[offset:offset + 20000]
            rest = len(text) - offset - len(part)
            return part + (f"\n[{rest} more characters; continue with offset={offset + len(part)}]"
                           if rest > 0 else "")
        errors.append("direct: page has no readable text")
    except urllib.error.HTTPError as exc:
        if exc.code in (400, 404, 410):  # the address is wrong; a paid retry would not help
            _bump(tool_errors=1)
            return f"FETCH FAILED: HTTP {exc.code}, this address does not exist. Find the right one."
        errors.append(f"direct: HTTP {exc.code}")
    except Exception as exc:
        errors.append(f"direct: {type(exc).__name__} {str(exc)[:120]}")

    def exa():
        return _provider("exa", "web_fetch_exa",
                    {"urls": [url], "maxCharacters": 20000, "offset": offset})

    def parallel():
        payload = {"urls": [url], "session_id": session, "model_name": MODEL,
                   "objective": str(args.get("looking_for") or "read the page")}
        return _provider("parallel", "web_fetch", payload)

    for provider in (exa, parallel):
        for attempt in range(2):
            try:
                with SEARCH_SLOTS:
                    text = provider()
                if len(text.strip()) > 200:
                    return ("ERROR: this site is not allowed" if BLOCKED.search(text)
                            else text[:24000])
                errors.append(f"{provider.__name__}: empty page")
                break
            except SearchUnavailable as exc:
                errors.append(str(exc))
                break
            except Exception as exc:
                errors.append(f"{provider.__name__}: {type(exc).__name__} {str(exc)[:160]}")
                time.sleep(3 * (attempt + 1))
    _bump(tool_errors=1)
    return "FETCH FAILED: " + " | ".join(errors[-3:])


TOOLS = [
    {"type": "function", "function": {
        "name": "search",
        "description": "Search the web. Returns titles, URLs and excerpts.",
        "parameters": {"type": "object", "properties": {
            "objective": {"type": "string", "description": "What you need to find, in a sentence."},
            "queries": {"type": "array", "items": {"type": "string"},
                        "description": "1-3 short keyword queries."},
            "engine": {"type": "string", "enum": ["a", "b"],
                       "description": "Two independent engines; try the other when results are poor."}},
            "required": ["objective", "queries"]}}},
    {"type": "function", "function": {
        "name": "fetch",
        "description": "Read a web page or PDF as text. Use offset to read further into a long page.",
        "parameters": {"type": "object", "properties": {
            "url": {"type": "string"},
            "offset": {"type": "integer"},
            "looking_for": {"type": "string"}},
            "required": ["url"]}}},
]
HANDLERS = {"search": tool_search, "fetch": tool_fetch}

SYSTEM = """You are a meticulous web research agent. Today's date is {today}.
Complete the user's task using live web research, then write the final answer in markdown.

How to work:
- First list every explicit and implied requirement of the task (counts, dates, ranges, locations, attributes, links, formats). Every one of them must be satisfied and evidenced.
- Search broadly, then open the actual pages. Never state a fact you have not read on a page in this session. Snippets are leads, not proof.
- For each item you report, check every constraint individually against a page. Replace items that fail or that you cannot prove. Look for extra candidates so you can swap.
- Prefer official and stable pages that show the fact in plain text without login (official sites, Wikipedia, publisher pages). Avoid pages that failed to open.
- "Current", "latest" and "upcoming" are relative to today's date. Check that the page is recent.
- Do arithmetic and date comparisons explicitly and carefully.
- When wording has more than one reasonable reading (for example "last year" can mean the previous calendar year or the past twelve months), prefer items that satisfy every reading. If that is impossible, follow the most literal reading and state which one you used.
- Some sites answer automated readers with a captcha or an empty page. Link such a page when the task asks for that site, and also link a second page you could read that shows the same fact.

The final answer:
- Give exactly the number of items requested, in the structure the task asks for, with every requested field for each item.
- Immediately after EACH fact put the full URL of the specific page that shows it, as a markdown link whose target is the exact page you opened. Every constraint, including the ones the task merely implies, needs its own statement and link.
- Where one page proves several facts, repeat the link next to each of them.
- Be direct and concise. If something could not be verified, say so plainly instead of guessing.
- Put the answer between <answer> and </answer> tags. Nothing about your process belongs inside the tags."""

REVIEW = """Before this is final, audit the draft as a skeptical fact-checker.
1. Go through the task requirement by requirement and list any that is missing, unproven, or backed by a page you did not open or that does not show the fact.
2. Use the tools to re-open doubtful pages, fix errors, find better sources and replace items that fail.
Then output the complete corrected final answer in markdown between <answer> and </answer> tags, with a source link next to every fact. Inside the tags put only the answer: no audit notes, no mention of changes. Output it in full even if nothing changed."""


def _extract(text):
    """Return the text inside the last <answer> block, or the text itself."""
    start = text.rfind("<answer>")
    if start >= 0:
        text = text[start + len("<answer>"):]
    return text.replace("</answer>", "").strip()


def _compact(messages, keep=14, limit=1500):
    """Shorten old tool results once the context becomes very large."""
    if sum(len(str(m.get("content") or "")) for m in messages) < 600_000:
        return
    tool_positions = [i for i, m in enumerate(messages) if m.get("role") == "tool"]
    for i in tool_positions[:-keep]:
        content = messages[i]["content"]
        if len(content) > limit:
            messages[i]["content"] = content[:limit] + "\n[older result shortened]"


def _loop(messages, session, max_steps):
    calls = 0
    for step in range(max_steps):
        _compact(messages)
        message = chat(messages, TOOLS)
        entry = {"role": "assistant", "content": message.get("content") or ""}
        if message.get("reasoning_content"):
            entry["reasoning_content"] = message["reasoning_content"]
        tool_calls = message.get("tool_calls") or []
        if tool_calls:
            entry["tool_calls"] = tool_calls
        messages.append(entry)
        if not tool_calls:
            if entry["content"].strip():
                return entry["content"].strip(), calls
            messages.append({"role": "user", "content": "Continue, and finish with the answer."})
            continue

        def run(call):
            try:
                args = json.loads(call["function"]["arguments"] or "{}")
                handler = HANDLERS[call["function"]["name"]]
                return handler(args, session)
            except SearchUnavailable:
                raise
            except Exception as exc:
                return f"ERROR: {type(exc).__name__}: {str(exc)[:200]}"

        with ThreadPoolExecutor(max_workers=4) as pool:
            outputs = list(pool.map(run, tool_calls))
        calls += len(tool_calls)
        _bump(tool_calls=len(tool_calls))
        for call, output in zip(tool_calls, outputs):
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": output})
    messages.append({"role": "user", "content":
                     "Research budget is used up. Write the complete final answer now."})
    message = chat(messages)
    return (message.get("content") or "").strip(), calls


def solve(task, run_index, out_dir, log_dir, steps):
    task_id = task["task_id"]
    path = Path(out_dir) / task_id / f"answer_{run_index}.md"
    if path.is_file() and path.read_text(encoding="utf-8").strip():
        return {"task_id": task_id, "run": run_index, "status": "kept"}
    started = time.time()
    session = uuid.uuid4().hex
    messages = [
        {"role": "system", "content": SYSTEM.format(today=datetime.now(timezone.utc).strftime("%B %d, %Y"))},
        {"role": "user", "content": task["task_description"]},
    ]
    draft, calls = _loop(messages, session, steps)
    draft = _extract(draft)
    messages.append({"role": "user", "content": REVIEW})
    final, more = _loop(messages, session, max(6, steps // 2))
    final = _extract(final)
    if len(final) < 0.4 * len(draft):  # reviewer replied with a comment, not an answer
        final = draft
    final = re.sub(r"^```(?:markdown|md)?\n(.*)\n```$", r"\1", final.strip(), flags=re.S)
    if not final.strip():
        raise RuntimeError("empty answer")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(final + "\n", encoding="utf-8")
    os.replace(temporary, path)
    record = {"task_id": task_id, "run": run_index, "status": "ok", "model": MODEL,
              "effort": EFFORT, "tool_calls": calls + more,
              "seconds": round(time.time() - started), "chars": len(final),
              "finished_at": datetime.now(timezone.utc).isoformat()}
    trace = Path(log_dir) / task_id
    trace.mkdir(parents=True, exist_ok=True)
    (trace / f"trace_{run_index}.json").write_text(
        json.dumps({**record, "messages": messages}, ensure_ascii=False), encoding="utf-8")
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--log-dir", required=True)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--steps", type=int, default=40)
    args = parser.parse_args()
    tasks = json.loads(Path(args.tasks).read_text(encoding="utf-8"))
    log_dir = Path(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    jobs = [(task, index) for index in range(1, args.runs + 1) for task in tasks]
    done = {"ok": 0, "kept": 0, "error": 0}
    with ThreadPoolExecutor(max_workers=args.workers) as pool, \
            (log_dir / "progress.jsonl").open("a", encoding="utf-8") as progress:
        futures = {pool.submit(solve, task, index, args.out, log_dir, args.steps): (task["task_id"], index)
                   for task, index in jobs}
        for future in as_completed(futures):
            task_id, index = futures[future]
            try:
                record = future.result()
            except Exception as exc:
                record = {"task_id": task_id, "run": index, "status": "error",
                          "error": f"{type(exc).__name__}: {str(exc)[:300]}",
                          "trace": traceback.format_exc()[-600:]}
            done[record["status"]] += 1
            progress.write(json.dumps(record, ensure_ascii=False) + "\n")
            progress.flush()
            (log_dir / "stats.json").write_text(
                json.dumps({**STATS, **done, "total": len(jobs)}), encoding="utf-8")
    print("AGENT_DONE", json.dumps({**STATS, **done, "total": len(jobs)}))
    return 0 if not done["error"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
