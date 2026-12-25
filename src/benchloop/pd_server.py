"""premium-discount's own server on this machine: the project's worker, its job and its tables (``scripts/pd_server.mjs``).

Nothing leaves the machine. Time is the scenario's: ``wait`` lets minutes pass on the server, and its job runs once in each.
"""
from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

PROGRAM = Path(__file__).resolve().parents[2] / "scripts" / "pd_server.mjs"
MINUTE = 60_000


class Server:
    """``checkout`` has the sources, ``built`` a checkout with the built workers, ``modules`` a node_modules with miniflare."""

    def __init__(self, checkout: Path, built: Path, modules: Path, work: Path) -> None:
        work.mkdir(parents=True, exist_ok=True)
        self.node = subprocess.Popen(["node", str(PROGRAM), *(str(path.resolve()) for path in (checkout, built, modules, work))], cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
        self.port = 0
        self.now = 0
        self.answer()
        self.open()

    def answer(self) -> dict[str, Any]:
        assert self.node.stdout
        line = self.node.stdout.readline()
        if not line:
            raise RuntimeError("the server ended")
        said = json.loads(line)
        if "error" in said:
            raise RuntimeError(f"the server says {said['error'][:600]}")
        return said

    def do(self, what: str, **args: Any) -> dict[str, Any]:
        assert self.node.stdin
        self.node.stdin.write(json.dumps({"do": what, **args}) + "\n")
        self.node.stdin.flush()
        return self.answer()

    def open(self) -> None:
        self.port = self.do("open")["port"]

    def close(self) -> None:
        self.do("close")

    def __enter__(self) -> Server:
        return self

    def __exit__(self, *_: object) -> None:
        if self.node.poll() is None and self.node.stdin:
            self.node.stdin.write('{"do":"end"}\n')
            self.node.stdin.close()
            self.node.wait(timeout=60)
        if self.node.stdout:
            self.node.stdout.close()

    def url(self, person: int = 1) -> str:
        return f"http://127.0.0.1:{self.port}/p{person}"

    def rude(self, texts: Sequence[str]) -> None:
        self.do("rude", texts=list(texts))

    def wait(self, milliseconds: int) -> None:
        """Time passes there. The job runs every minute, as Cloudflare starts it."""
        self.now = self.now or self.do("cron")["now"]
        until = self.now + milliseconds
        while self.now // MINUTE < until // MINUTE:
            self.now = (self.now // MINUTE + 1) * MINUTE
            self.do("now", at=self.now)
            self.do("cron")
        self.now = until
        self.do("now", at=until)

    def leap(self, moment: int, turns: int = 0) -> None:
        """Goes to a later moment without living through every minute on the way, then lets the job run until nothing waits, and ``turns`` times more."""
        self.now = moment
        self.do("now", at=moment)
        for _ in range(200):
            waiting = self.do("sql", sql="SELECT (SELECT count(*) FROM eval_queue WHERE state IN ('pending', 'processing')) + (SELECT count(*) FROM verdict_dirty) AS n")["rows"][0]["n"]
            if not waiting:
                if not turns:
                    return
                turns -= 1
            self.do("cron")
        raise RuntimeError(f"{waiting} things still wait after 200 turns of the job")

    def signed_in(self, session: str, **what: str) -> None:
        """The mail service has seen a mail of this session."""
        self.do("session", hash=session, **what)

    def has(self) -> list[dict[str, Any]]:
        """Every text that was sent: how often, and its id if the server has stored it."""
        ids = {row["request_id"]: row["id"] for row in self.do("sql", sql='SELECT "id", "request_id" FROM evaluations')["rows"]}
        return [{"id": ids.get(row["request"]), "text": row["text"], "times": row["times"], "person": row["person"]} for row in self.do("sent")["sent"]]
