"""A stand-in for premium-discount's server: it keeps what is sent and gives the same answer when the same thing is sent again.

It follows the messages of ``apps/core/src/api.rs``, limits nobody and calls no other machine. It is for runs that only
need somebody to take the texts, and for tests. What the project's own server does is shown by ``pd_server``, which has
the same commands.
"""
from __future__ import annotations

import hashlib
import json
import math
import threading
import uuid
from collections import Counter
from collections.abc import Mapping, Sequence
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

GUEST = "0x" + "0" * 39 + "1"


class Server:
    """``with Server() as server: …`` listens at ``server.url``. ``close`` makes it unreachable, ``open`` brings it back at the same address."""

    def __init__(self, ranks: bool = True) -> None:
        self.ranks, self._matrix = ranks, ()  # without ranks it only takes the question; whoever asked compares by itself
        self.lock = threading.Lock()
        self.kept: dict[str, dict[str, Any]] = {}  # request -> what the server says about it, with the text and its vector
        self.asked: Counter[str] = Counter()       # request -> how often it was sent
        self.refused: list[str] = []
        self.unwanted: set[str] = set()
        self.questions: list[list[float]] = []     # the vectors it was asked with, as the app sent them
        self.port = 0
        self.http: ThreadingHTTPServer | None = None
        self.open()

    def open(self) -> None:
        if self.http is None:
            self.http = ThreadingHTTPServer(("127.0.0.1", self.port), _handler(self))
            self.http.daemon_threads = True
            self.port = self.http.server_address[1]
            threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self) -> None:
        if self.http is not None:
            self.http.shutdown()
            self.http.server_close()
            self.http = None

    def __enter__(self) -> Server:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def url(self, person: int = 1) -> str:
        return f"http://127.0.0.1:{self.port}/p{person}"

    def rude(self, texts: Sequence[str]) -> None:
        self.unwanted |= {text.strip() for text in texts}

    def wait(self, milliseconds: int) -> None:
        """Nothing has to pass here: every answer is there at once."""

    def has(self) -> list[dict[str, Any]]:
        return [{"id": row["id"] if row["status"] == "stored" else None, "text": row["text"], "times": self.asked[request]} for request, row in self.kept.items()]

    def answer(self, path: str, query: Mapping[str, str], body: Mapping[str, Any]) -> tuple[int, dict[str, Any]]:
        with self.lock:
            if path == "/evaluations":
                return self.save(body)
            if path == "/evaluations/search":
                return 200, {"matches": self.search(body)}
            if path == "/evaluations/status" and query.get("request_id") in self.kept:
                return 200, {**self.public(self.kept[query["request_id"]]), "reason": None}
            if path == "/evaluations/verdicts":
                return 200, {"verdicts": [{"id": i, "tier": "unrated", "grade": None, "rank": None, "value": 0.0, "evidence": 0.0, "up": 0, "down": 0, "level": None, "reasons": ["low_evidence"], "recipe": "none", "updated_at": None} for i in query.get("ids", "").split(",") if i]}
            return 404, {"error": f"no {path}"}

    def save(self, body: Mapping[str, Any]) -> tuple[int, dict[str, Any]]:
        request, text, vector = str(body.get("request_id") or ""), str(body.get("text") or ""), body.get("vector") or []
        self.asked[request] += 1
        length = math.sqrt(sum(value * value for value in vector))
        if not request or not text or body.get("text_hash") != hashlib.sha256(text.encode()).hexdigest() or not math.isfinite(length) or abs(length - 1) > 0.01:
            self.refused.append(request)
            return 400, {"error": "the text, its hash or its vector is wrong"}
        if request not in self.kept:
            new = str(uuid.uuid4())
            above = next((row for row in self.kept.values() if row["id"] == body.get("ref")), None)
            self.kept[request] = {"id": new, "root": above["root"] if above else new, "ref": body.get("ref"), "from": body.get("from") or GUEST, "status": "rejected" if text.strip() in self.unwanted else "stored", "to": body.get("to"), "cc": body.get("cc"), "text": text, "vector": vector}
        return 200, self.public(self.kept[request])

    def nearest(self, asked: Sequence[float], count: int) -> list[str]:
        """The texts nearest to a vector, every one of them compared: what an index would have to find."""
        import numpy as np
        rows = [row for row in self.kept.values() if row["status"] == "stored"]
        if len(rows) != len(self._matrix):
            self._matrix = np.asarray([row["vector"] for row in rows], dtype=np.float32)
        order = np.argsort(-(self._matrix @ np.asarray(asked, dtype=np.float32)), kind="stable")[:count] if rows else []
        return [rows[at]["text"] for at in order]

    def search(self, body: Mapping[str, Any]) -> list[dict[str, Any]]:
        asked = body.get("vector") or []
        self.questions.append(list(asked))
        if not self.ranks:
            return []
        rows = [row for row in self.kept.values() if row["status"] == "stored" and all(body.get(key) in (None, row[key]) for key in ("cc", "root", "ref", "to"))]
        scored = sorted(((sum(a * b for a, b in zip(asked, row["vector"])), row) for row in rows), key=lambda pair: -pair[0])
        return [{"id": row["id"], "score": score, "cc": row["cc"], "root": row["root"], "ref": row["ref"], "to": row["to"], "verdict": None} for score, row in scored[:int(body.get("topK") or 10)]]

    @staticmethod
    def public(row: Mapping[str, Any]) -> dict[str, Any]:
        return {key: row[key] for key in ("id", "root", "ref", "from", "status")}


def _handler(server: Server) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):  # one connection for each request, so that a closed server is really out of reach
        def reply(self, body: Mapping[str, Any]) -> None:
            address = urlsplit(self.path)
            status, said = server.answer("/" + address.path.split("/", 2)[-1], {key: values[0] for key, values in parse_qs(address.query).items()}, body)
            data = json.dumps(said).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            self.reply({})

        def do_POST(self) -> None:
            data = self.rfile.read(int(self.headers.get("content-length") or 0))
            self.reply(json.loads(data) if data else {})

        def log_message(self, *_: object) -> None:
            pass

    return Handler
