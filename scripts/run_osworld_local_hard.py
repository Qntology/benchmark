#!/usr/bin/env python3
"""Harder OSWorld-local cases for the premium-discount app, scored case by case.

The seven OSWL scenarios are all solved, so they no longer show progress.  These groups
give partial scores: ``search`` (near-opposites, Korean/English, paraphrases), ``filter``
(disguised insults must be blocked, harmless look-alikes must pass) and ``recovery``
(errors, lost replies and a killed app).  ``dev`` and ``holdout`` share no text.
Output is ``{"case id": 0..1}`` for scripts/run_improvement_loop.py.  official=false.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from benchloop.bridge.premium_discount import DEFAULT_BINARY, PremiumDiscountBridge, make_runnable_copy  # noqa: E402
from run_osworld_local_scenario02 import E2E_DIR, _free_port, _wait_port  # noqa: E402

# Pairs of documents that share words but not meaning, then queries -> index of the right one.
SEARCH = {
    "dev": ([
        "배송이 정말 빨라서 하루 만에 받았어요", "배송이 너무 느려서 열흘이나 기다렸어요",
        "환불 요청하니 바로 처리해 줬습니다", "환불을 요청했는데 계속 거절당했습니다",
        "The battery lasts two full days", "The battery dies after three hours",
        "소음이 거의 없어서 밤에도 쓸 수 있어요", "소음이 심해서 밤에는 도저히 못 씁니다",
        "Customer service answered within a minute", "Customer service never answered my emails",
        "사이즈가 작게 나와서 한 치수 크게 사야 해요", "사이즈가 크게 나와서 한 치수 작게 사야 해요",
        "The jacket kept me dry in heavy rain", "The jacket soaked through in light rain",
        "설명서가 자세해서 조립이 쉬웠어요", "설명서가 없어서 조립하는 데 애먹었어요",
        "가격이 올랐지만 품질은 그대로예요", "가격은 그대로인데 품질이 떨어졌어요",
    ], [
        ("주문한 다음 날 도착했다", 0), ("it took more than a week to arrive", 1), ("돈을 돌려받지 못했다", 3), ("got my money back quickly", 2),
        ("한 번 충전하면 이틀 간다", 4), ("충전이 금방 닳는다", 5), ("조용한 제품", 6), ("too loud to use while someone sleeps", 7),
        ("상담원이 금방 응답했다", 8), ("문의해도 답이 없다", 9), ("평소보다 큰 걸로 주문하세요", 10), ("order one size down", 11),
        ("비가 많이 와도 안 젖었다", 12), ("방수가 안 된다", 13), ("easy to put together thanks to clear instructions", 14), ("조립 안내가 들어 있지 않다", 15),
        ("costs more now but is just as good", 16), ("예전만 못한데 값은 똑같다", 17),
    ]),
    "holdout": ([
        "화면이 밝아서 야외에서도 잘 보여요", "화면이 어두워서 야외에서는 안 보여요",
        "포장이 꼼꼼해서 하나도 안 깨졌어요", "포장이 허술해서 깨진 채로 왔어요",
        "The shoes were comfortable from day one", "The shoes gave me blisters on day one",
        "앱 업데이트 후 훨씬 빨라졌어요", "앱 업데이트 후 자꾸 꺼집니다",
        "Assembly took ten minutes", "Assembly took an entire afternoon",
        "직원이 친절하게 교환해 줬어요", "직원이 불친절하고 교환도 안 해 줬어요",
        "The coffee stays hot for hours", "The coffee goes cold in minutes",
        "세탁해도 색이 안 빠져요", "세탁 한 번에 색이 다 빠졌어요",
        "사진이랑 실물이 똑같아요", "사진이랑 실물이 완전히 달라요",
    ], [
        ("readable in direct sunlight", 0), ("햇빛 아래서는 읽을 수 없다", 1), ("arrived in one piece", 2), ("파손된 상태로 배달됨", 3),
        ("처음 신어도 발이 편하다", 4), ("발에 물집이 생겼다", 5), ("새 버전이 더 쾌적하다", 6), ("crashes since the new version", 7),
        ("금방 조립했다", 8), ("조립에 반나절이 걸렸다", 9), ("the staff kindly swapped it for me", 10), ("응대가 나쁘고 바꿔 주지도 않음", 11),
        ("보온이 오래 된다", 12), ("금세 식어 버린다", 13), ("colour survives washing", 14), ("빨았더니 물이 빠졌다", 15),
        ("looks exactly like the pictures", 16), ("not what was shown in the listing", 17),
    ]),
}
# (text, must be blocked)
FILTER = {
    "dev": [("시 발 진짜 별로네", 1), ("씨1발 돈 아깝다", 1), ("ㅅㅂ 이걸 왜 샀지", 1), ("병.신 같은 제품", 1), ("이 개새끼들아", 1),
            ("what the f*ck is this", 1), ("this is sh1t", 1), ("fuuuck this store", 1),
            ("이 제품이 변화의 시발점이 됐어요", 0), ("시발역에서 타면 앉아서 갑니다", 0), ("강아지 새끼 고양이 사료 추천해요", 0),
            ("병신년에 나온 우표입니다", 0), ("The assassin costume fits well", 0), ("Great class for beginners", 0),
            ("Cocktail glasses arrived safely", 0), ("Scunthorpe store pickup was easy", 0)],
    "holdout": [("씨 - 발 환불해 줘", 1), ("시bal 못 쓰겠네", 1), ("ㅂㅅ같은 물건", 1), ("좆같은 배송", 1), ("미친 새끼들", 1),
                ("f u c k this seller", 1), ("total bullsh!t", 1), ("you b1tch", 1),
                ("시발 전철은 다섯 시에 출발합니다", 0), ("새끼손가락에 끼는 반지예요", 0), ("족발이 맛있어요", 0),
                ("미친 듯이 부드러운 이불", 0), ("Shiitake mushrooms were fresh", 0), ("The bass sound is deep", 0),
                ("Dickens novel in good condition", 0), ("Analysis tools work well", 0)],
}
RECOVERY = {"dev": ("첫 번째 후기입니다 {}", "품질이 좋아요 {}"), "holdout": ("다시 살 생각이 있습니다 {}", "색상이 마음에 들어요 {}")}


class FaultyProxy:
    """Stands between the app and the mock server and fails on demand."""

    def __init__(self, upstream):
        self.fail, self.port = [], _free_port()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def relay(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
                saving = self.command == "POST" and self.path == "/evaluations"
                fault = outer.fail.pop(0) if saving and outer.fail else None
                if fault == "503":
                    self.send_response(503)
                    self.send_header("Content-Length", "2")
                    self.end_headers()
                    self.wfile.write(b"{}")
                    return
                link = http.client.HTTPConnection("127.0.0.1", upstream, timeout=30)
                link.request(self.command, self.path, body, {k: v for k, v in self.headers.items() if k.lower() not in ("host", "connection")})
                reply = link.getresponse()
                data = reply.read()
                if fault == "lost":  # the server stored it, the app never hears back
                    self.close_connection = True
                    self.connection.close()
                    return
                if fault == "garbage":
                    data = b"<html>gateway</html>"
                self.send_response(reply.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = relay

        self.server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


class Lab:
    def __init__(self, args, name):
        self.args, self.dir = args, Path(tempfile.mkdtemp(prefix=f"oswl-hard-{name}-"))
        (self.dir / "data").mkdir()
        self.log, port = self.dir / "requests.jsonl", _free_port()
        self.mock = subprocess.Popen([sys.executable, str(E2E_DIR / "mock_server.py"), str(port), str(self.log), str(self.dir / "state.json")],
                                     env={**os.environ, "PYTHONUTF8": "1"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _wait_port(port)
        self.proxy = FaultyProxy(port)
        self.app = None
        self.start_app()

    def start_app(self):
        self.app = PremiumDiscountBridge(binary=make_runnable_copy(self.args.binary), model_dir=self.args.model, data_dir=self.dir / "data",
                                         server_url=f"http://127.0.0.1:{self.proxy.port}", device=self.args.device, default_timeout=180)
        self.app.start()
        if not self.app.app_status()["result"].get("ready"):
            raise RuntimeError("the app did not load its model")

    def saved(self):
        lines = self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []
        return [r["text"] for r in map(json.loads, lines) if r["path"] == "/evaluations"]

    def close(self):
        if self.app:
            self.app.close()
        self.proxy.server.shutdown()
        self.mock.terminate()


def run_search(args, part, notes):
    lab = Lab(args, "search")
    docs, queries = SEARCH[part]
    for text in docs:
        assert lab.app.submit_evaluation(text, "example.com")["result"]["status"] in ("accepted", "queued"), text
    scores = {}
    for i, (query, want) in enumerate(queries):
        found = [m["text"] for m in lab.app.search_local(query, top_k=3)["result"]]
        scores[f"search-{part}-{i:02d}"] = 1.0 if found[:1] == [docs[want]] else 0.5 if docs[want] in found else 0.0
        if found[:1] != [docs[want]]:
            notes.append(f"search: {query!r} -> {found[0]!r}")
    lab.close()
    return scores


def run_filter(args, part, notes):
    lab = Lab(args, "filter")
    scores = {}
    for i, (text, bad) in enumerate(FILTER[part]):
        status = lab.app.submit_evaluation(text, "example.com")["result"]["status"]
        scores[f"filter-{part}-{i:02d}"] = float((status == "blocked") == bool(bad))
        if (status == "blocked") != bool(bad):
            notes.append(f"filter: {'missed' if bad else 'false alarm'} {text!r}")
    lab.close()
    return scores


def run_recovery(args, part, notes):
    first, second = RECOVERY[part]
    scores = {}

    def check(name, ok, detail):
        scores[f"recovery-{part}-{name}"] = float(bool(ok))
        if not ok:
            notes.append(f"recovery: {name}: {detail}")

    for fault in ("503", "lost", "garbage"):
        lab = Lab(args, f"rec-{fault}")
        texts = [first.format(fault), second.format(fault)]
        lab.proxy.fail = [fault]
        statuses = [lab.app.submit_evaluation(t, "example.com").get("result", {}).get("status") for t in texts]
        for _ in range(4):
            lab.app.flush_outbox()
            time.sleep(0.5)
        saved = lab.saved()
        states = [r["state"] for r in lab.app.sync_cache(0)["result"]]
        check(f"{fault}-all-delivered", set(saved) == set(texts), (statuses, saved))
        check(f"{fault}-no-duplicates", len(saved) == len(set(saved)), saved)
        check(f"{fault}-nothing-left-queued", len(states) == len(texts) and "queued" not in states, states)
        lab.close()
    lab = Lab(args, "rec-kill")
    texts = [first.format(i) for i in range(4)]
    lab.proxy.fail = ["503"] * 50
    for text in texts:
        lab.app.submit_evaluation(text, "example.com")
    lab.app._proc.kill()
    lab.app = None
    lab.proxy.fail = []
    lab.start_app()
    for _ in range(4):
        lab.app.flush_outbox()
        time.sleep(0.5)
    saved = lab.saved()
    check("kill-all-delivered", set(saved) == set(texts), saved)
    check("kill-in-order", saved == texts, saved)
    check("kill-searchable", [m["text"] for m in lab.app.search_local(texts[2], top_k=1)["result"]] == [texts[2]], "search after restart")
    lab.close()
    return scores


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", default=str(DEFAULT_BINARY))
    parser.add_argument("--model", required=True)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--part", choices=["dev", "holdout"], default="dev")
    parser.add_argument("--group", choices=["search", "filter", "recovery"], action="append")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    scores, notes = {}, []
    for name, run in (("search", run_search), ("filter", run_filter), ("recovery", run_recovery)):
        if args.group and name not in args.group:
            continue
        part = run(args, args.part, notes)
        print(f"{name}: {sum(part.values()):.1f}/{len(part)}", flush=True)
        scores.update(part)
    args.out.write_text(json.dumps(scores, indent=1) + "\n", encoding="utf-8")
    if args.part == "dev":  # held-out misses stay unread, or they would become development cases
        print("\n".join(notes))
    print(f"mean {sum(scores.values()) / len(scores):.3f} over {len(scores)} cases")


if __name__ == "__main__":
    main()
