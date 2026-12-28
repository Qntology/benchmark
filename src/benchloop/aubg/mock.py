"""A mock of the AUBG server on this machine: the HTTP calls and the stream over the games of ``games``. It says of itself that it is a mock
(``release`` 0.0.0.mock), plays on our own island, and its results are nobody's score.

The stream is JPEG or, with ``codec="h264"``, what the document describes; ``rules.realtime.video_codec`` announces it.

Not mocked, as nothing public says how they behave: waiting for a
machine beyond ``queue_s``, maintenance, applications, and the refunds of games.
"""
from __future__ import annotations

import io
import json
import queue
import re
import secrets
import struct
import sys
import threading
import time
import wave
from collections import deque
from collections.abc import Callable
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

from PIL import Image

from . import video, ws
from .games import Paused, Running
from .rules import HIGH, MOST_BODY, RATE, STEP_S, WIDE, Refused, samples, session_rules
from .worlds import World

TOKEN = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
BUDGETS = ("low", "medium", "high", "xhigh", "max", "custom")
CREATE = {"map", "label", "client_token", "track", "agent", "client", "setting", "region", "rtt_hint_ms", "media"}
AGENT = {"model", "provider", "harness", "harness_version", "self_hosted", "reasoning_budget", "reasoning_budget_tokens"}


def utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def coded(rgb: bytes, form: str, quality: int = 80) -> bytes:
    out = io.BytesIO()
    Image.frombytes("RGB", (WIDE, HIGH), rgb).save(out, form, **({"quality": quality, "subsampling": "4:2:0"} if form == "JPEG" else {"compress_level": 1}))
    return out.getvalue()


def wav(sound: bytes) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(2), file.setsampwidth(2), file.setframerate(RATE)
        file.writeframes(sound)
    return out.getvalue()


class Bucket:
    """So many at once, so many a second."""

    def __init__(self, rate: float, burst: float) -> None:
        self.rate, self.burst, self.held, self.at, self.lock = rate, burst, burst, time.monotonic(), threading.Lock()

    def takes(self, n: float = 1) -> bool:
        with self.lock:
            now = time.monotonic()
            self.held, self.at = min(self.burst, self.held + (now - self.at) * self.rate), now
            if self.held < n:
                return False
            self.held -= n
            return True


class Session:
    def __init__(self, server: MockServer, asked: dict[str, Any]) -> None:
        self.server, self.asked, self.id = server, asked, "s-mock-" + secrets.token_hex(8)
        self.setting, self.created, self.lock = asked.get("setting", "standard"), utc(), threading.RLock()
        self.rules = session_rules(self.setting, **server.rules_over.get(self.setting, {}))
        if self.setting == "realtime" and server.codec != "jpeg":
            self.rules["realtime"] = {**self.rules["realtime"], "video_codec": server.codec}
        if self.setting == "standard" and (asked.get("media") or {}).get("step_frames"):
            self.rules["media"] = {**self.rules["media"], "step_frames": asked["media"]["step_frames"]}
        self.files: dict[str, tuple[str, bytes]] = {}
        self.of_acts: list[list[str]] = []
        self.game: Paused | Running | None = None
        self.ended_early: str | None = None
        self.receipt: Any = None
        self.running = threading.Event()  # an act is being played
        self.streams: list[Stream] = []
        self.rtt: list[float] = []
        self.words, self.volume = Bucket(60, 600), Bucket(256 * 1024, 4 * 1024 * 1024)  # all connections of a session share them
        self.unconfirmed = server.unconfirmed
        threading.Thread(target=self._start, daemon=True).start()

    def _start(self) -> None:
        time.sleep(self.server.queue_s)
        world = self.server.make_world()
        with self.lock:
            if self.ended_early:
                return
            self.game = Paused(world, self.rules, time.monotonic, self.keep) if self.setting == "standard" else Running(world, self.rules, time.monotonic)
        if self.setting == "realtime":
            threading.Thread(target=self._clock, daemon=True).start()

    @property
    def state(self) -> str:
        return self.game.state if self.game else "done" if self.ended_early else "queued"

    @property
    def reason(self) -> str | None:
        return self.game.reason if self.game else self.ended_early

    @property
    def open(self) -> bool:
        return self.state not in ("done", "failed")

    def keep(self, obs_id: str, media: dict[str, Any]) -> dict[str, Any]:
        """Puts pictures and sound under names nobody can guess, and says where they are."""
        def put(kind: str, data: bytes) -> str:
            name = secrets.token_hex(10) + {"image/png": ".png", "image/jpeg": ".jpg", "audio/wav": ".wav", "application/json": ".json"}[kind]
            self.files[name] = (kind, data)
            return f"{self.server.base}/sessions/{self.id}/files/{name}?t=mock"
        out: dict[str, Any] = {"image": put("image/png", coded(media["picture"], "PNG"))}
        if not media["sound"]:
            return out
        since, step = media["since"], media["step"]
        out["audio"] = put("audio/wav", wav(media["sound"]))
        steps, first = [], 0
        for number in range(since, step):
            steps.append({"step": number + 1, "first_sample": first, "samples": samples(1, number), "invalid": False})
            first += samples(1, number)
        out["audio_layout"] = put("application/json", json.dumps({"sample_rate": RATE, "channels": 2, "steps": steps}).encode())
        shown = media["frames"]
        frames = [{"step": number, "url": put("image/jpeg", coded(picture, "JPEG"))} for number, picture in shown]
        out["act_frames"] = {"count": max(step - since - 1, 0), "steps": [since + 1, step] if step > since else None, "sheet": None, "sheet_steps": [], "last": out["image"], "frames": frames}
        if shown:
            picked = [shown[i * len(shown) // min(16, len(shown))] for i in range(min(16, len(shown)))]
            sheet = Image.new("RGB", (1024, 144 * ((len(picked) + 3) // 4)))
            for i, (_, picture) in enumerate(picked):
                sheet.paste(Image.frombytes("RGB", (WIDE, HIGH), picture).resize((256, 144)), (i % 4 * 256, i // 4 * 144))
            data = io.BytesIO()
            sheet.save(data, "JPEG")
            out["act_frames"].update(sheet=put("image/jpeg", data.getvalue()), sheet_steps=[number for number, _ in picked])
        # Only the newest ten acts keep their single frames.
        self.of_acts.append([frame["url"].rsplit("/", 1)[1].partition("?")[0] for frame in frames])
        for name in self.of_acts.pop(0) if len(self.of_acts) > 10 else []:
            self.files.pop(name, None)
        return out

    def view(self) -> dict[str, Any]:
        game = self.game
        return {"session_id": self.id, "label": self.asked["label"], "map": "sanhok", "track": "t1", "state": self.state, "ending": False, "reason": self.reason, "created": self.created,
                "queue_position": 1 if self.state == "queued" else None, "machine_start": None, "paused": None, "step": game.world.step if game else None, "acts_used": game.acts if game else 0,
                "wall_s": time.monotonic() - game.begun if game else None, "wall_cap_s": self.rules["wall_cap_s"], "decision_seconds_left": max(game.left(), 0.0) if isinstance(game, Paused) and not game.over else None,
                "match_id": None, "rules": self.rules, "setting": self.setting, "region": "seoul", "latency": game.latency(self.rtt) if isinstance(game, Running) else None, "env_version": 0,
                "board_id": None, "end_note": "MOCK: this game was played on this machine and is nobody's score."}

    def result(self) -> dict[str, Any]:
        if self.open:
            raise Refused(409, "not_done", "the game is not over", state=self.state)
        return {"session_id": self.id, "state": self.state, "reason": self.reason, "rerun_eligible": self.reason in ("operator_stop", "infra_failure"), "outcome": self.game.outcome() if self.game else None,
                "metric_set": "mock", "setting": self.setting, "region": "seoul", "latency": self.game.latency(self.rtt) if isinstance(self.game, Running) else None, "env_version": 0,
                "release": self.rules["release"], "end_note": self.view()["end_note"]}

    def end(self, reason: str) -> None:
        with self.lock:
            if self.game:
                self.game.end(reason)
            else:
                self.ended_early = "participant_end"

    # ------------------------------------------------------------------ the clock of a game that does not wait

    def _clock(self) -> None:
        game, every, begun = self.game, max(round(30 / self.rules["realtime"]["stream_fps"]), 1), time.monotonic()
        assert isinstance(game, Running)
        # One encoder for the whole game: who connects in between begins in the middle of a second, before the next key frame.
        encoder = video.Encoder(self.rules["realtime"]["stream_fps"]) if self.rules["realtime"]["video_codec"] == "h264" else None
        said, pinged, sent = begun, begun, 0
        while True:
            due = begun + (game.at + 1) * STEP_S / self.server.speed
            if (early := due - time.monotonic()) > 0:
                time.sleep(early)
            with self.lock:
                if game.over:
                    break
                tick, picture, sound = game.tick((game.at + 1) % every == 0)
                self.behind = max(getattr(self, "behind", 0.0), time.monotonic() - due)
                streams = list(self.streams)
            unit = encoder.feed(picture) if picture and encoder else coded(picture, "JPEG", self.server.quality) if picture and streams else None
            sent += picture is not None
            shown = struct.pack("!BI", 1, tick) + unit if unit and sent not in self.server.left_out else None
            now = time.monotonic()
            for stream in streams:
                if shown:
                    stream.put(shown)
                stream.put(struct.pack("!BI", 2, tick) + sound, sound=True)
                if now - said >= 5:
                    stream.say({"type": "stats", "tick": tick, "latency": game.latency(self.rtt)})
                if now - pinged >= self.rules["realtime"]["ping_interval_s"]:
                    stream.ping()
            said, pinged = now if now - said >= 5 else said, now if now - pinged >= self.rules["realtime"]["ping_interval_s"] else pinged
        for stream in list(self.streams):
            stream.say({"type": "ended", "state": game.state, "reason": game.reason})
            stream.put(None)


class Stream:
    """One connection of a session. What is to be sent waits in line, as it does on a real one: who reads slowly sees old pictures."""

    def __init__(self, session: Session, socket: ws.Socket) -> None:
        self.session, self.socket, self.line, self.sound_waits = session, socket, queue.Queue(), 0
        self.pings: dict[int, float] = {}
        self.mute = False  # the line says nothing more and does not break: a network that lost it

    def put(self, data: bytes | str | None, sound: bool = False) -> None:
        self.sound_waits += sound
        if self.sound_waits > 60:  # two seconds behind the sound
            self.socket.close(1013, "sound_behind")
            self.socket.drop()
            return
        self.line.put((data, sound))

    def say(self, message: dict[str, Any]) -> None:
        self.put(json.dumps(message))

    def ping(self) -> None:
        number = len(self.pings) + 1
        self.pings[number] = time.monotonic()
        self.say({"type": "ping", "id": number, "t_server_ms": time.time() * 1000})

    def _send(self) -> None:
        try:
            while (item := self.line.get())[0] is not None:
                data, sound = item
                self.sound_waits -= sound
                if self.mute:
                    continue
                time.sleep(self.session.server.one_way_s) if self.session.server.one_way_s and not sound else None
                self.socket.text(data) if isinstance(data, str) else self.socket.send(ws.BINARY, data)
            self.socket.close(4000, "ended")
        except ws.Closed:
            pass

    def run(self) -> None:
        session, game = self.session, self.session.game
        assert isinstance(game, Running)
        self.say({"type": "hello", "session_id": session.id, "server_time": utc(), "start_tick": game.at, "rules": session.rules})
        with session.lock:
            session.streams.append(self)
            game.shown = True
        self.ping()
        threading.Thread(target=self._send, daemon=True).start()
        try:
            while True:
                kind, data = self.socket.receive()
                if self.mute:
                    continue
                if not session.words.takes() or not session.volume.takes(len(data)):
                    self.socket.close(1008, "rate_limited")
                    break
                try:
                    message = json.loads(data) if kind == ws.TEXT else None
                except ValueError:
                    message = None
                if not isinstance(message, dict):
                    continue
                if message.get("type") == "pong" and (sent := self.pings.pop(message.get("id"), None)):
                    session.rtt.append((time.monotonic() - sent) * 1000)
                elif message.get("type") == "act":
                    time.sleep(session.server.one_way_s)
                    with session.lock:
                        answer = game.act(message)
                    self.say(answer)
                elif message.get("type") == "end":
                    with session.lock:
                        game.end("agent_timeout" if message.get("reason") == "agent_timeout" else "participant_end")
        except ws.Closed:
            pass
        finally:
            with session.lock:
                if self in session.streams:
                    session.streams.remove(self)
            self.line.put((None, False))


class Listener(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request: Any, address: Any) -> None:
        """A client that is gone is no error of the server; anything else is shown."""
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, address)


class MockServer:
    """``with MockServer(make_world) as server: server.base_url, server.key``. ``speed`` runs the clock of a running game faster.
    ``faults``: a list of (part of a path, status, times): so many calls fail that way before one is answered. ``one_way_s``: the network."""

    def __init__(self, make_world: Callable[[], World], *, games: int = 10, queue_s: float = 0.0, speed: float = 1.0, one_way_s: float = 0.0, quality: int = 80,
                 settings: tuple[str, ...] = ("standard", "realtime"), rules_over: dict[str, dict[str, Any]] | None = None, port: int = 0, base: str = "/v0", codec: str = "jpeg") -> None:
        self.make_world, self.queue_s, self.speed, self.one_way_s, self.quality, self.rules_over, self.codec = make_world, queue_s, speed, one_way_s, quality, rules_over or {}, codec
        self.key, self.settings, self.games_left, self.revoked = "mock-" + secrets.token_hex(12), settings, games, False
        self.sessions: dict[str, Session] = {}
        self.by_token: dict[str, Session] = {}
        self.faults: list[list[Any]] = []
        self.closes: list[tuple[int, str]] = []  # how the next streams close right after the upgrade
        self.unconfirmed = 0  # how often a result first reads "not available", while it is confirmed
        self.base = base
        self.left_out: set[int] = set()  # pictures of the stream that are not sent, by their number from 1
        self.calls: list[tuple[str, str, int]] = []
        self.rate, self.lock = Bucket(20, 200), threading.RLock()
        self.recent: deque[float] = deque()  # the calls of the last five minutes
        self.firewall = ""  # a word the network in front of the server refuses
        self.http = Listener(("127.0.0.1", port), type("Handler", (Handler,), {"mock": self}))
        self.base_url = f"http://127.0.0.1:{self.http.server_address[1]}{base}"

    def __enter__(self) -> MockServer:
        threading.Thread(target=self.http.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        for session in self.sessions.values():
            session.end("operator_stop")
        self.http.shutdown()
        self.http.server_close()

    def quota(self) -> dict[str, Any]:
        return {"sessions_at_once": 1, "wall_cap_s": 28800, "games_left": self.games_left, "expires_at": None, "settings": list(self.settings)}

    def start(self, asked: Any) -> tuple[int, dict[str, Any]]:
        if not isinstance(asked, dict):
            raise Refused(400, "bad_request", "the body is not a JSON object")
        if unknown := sorted(set(asked) - CREATE):
            raise Refused(422, "unknown_field", f"{unknown[0]!r} is no field of a start")
        if not isinstance(asked.get("client_token"), str) or not TOKEN.match(asked["client_token"]) or not isinstance(asked.get("label"), str) or not 1 <= len(asked["label"]) <= 120:
            raise Refused(422, "bad_request", "a start needs a label and a client_token of 8 to 128 characters")
        with self.lock:
            if known := self.by_token.get(asked["client_token"]):
                return 200, {"session_id": known.id, "state": known.state}
            agent = asked.get("agent")
            if not isinstance(agent, dict) or not agent.get("model") or not agent.get("harness"):
                raise Refused(422, "bad_request", "a start must declare agent.model and agent.harness")
            if set(agent) - AGENT or agent.get("reasoning_budget") not in (None, *BUDGETS):
                raise Refused(422, "bad_request", "agent holds a field or a reasoning_budget that is not known")
            setting = asked.get("setting", "standard")
            if setting not in ("standard", "realtime") or asked.get("map", "sanhok") != "sanhok":
                raise Refused(422, "bad_request", "setting is standard or realtime, map is sanhok")
            if asked.get("region", "auto") not in ("auto", "seoul"):
                raise Refused(403, "region_not_allowed", "this key plays in seoul")
            if setting not in self.settings:
                raise Refused(403, "setting_not_permitted", f"this key plays only {', '.join(self.settings)}")
            if busy := next((s for s in self.sessions.values() if s.open), None):
                raise Refused(409, "session_open", "the key has an open game", session_id=busy.id, state=busy.state)
            if self.games_left <= 0:
                raise Refused(403, "quota_exhausted", "no games left")
            self.games_left -= 1
            session = Session(self, asked)
            self.sessions[session.id] = self.by_token[asked["client_token"]] = session
            return 202, {"session_id": session.id, "state": "queued"}


class Handler(BaseHTTPRequestHandler):
    mock: MockServer
    protocol_version = "HTTP/1.1"

    def log_message(self, *_: Any) -> None:
        pass

    def do_GET(self) -> None:  # noqa: N802
        self._answer("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._answer("POST")

    def _reply(self, status: int, body: dict[str, Any] | bytes, kind: str = "application/json", **headers: str) -> None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.mock.calls.append((self.command, urlsplit(self.path).path, status))
        try:
            self.send_response(status)
            for name, value in {"Content-Type": kind, "Content-Length": str(len(data)), "AUBG-Wire-Version": "aubg-wire/0.1", **headers}.items():
                self.send_header(name.replace("_", "-"), value)
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            self.close_connection = True

    def _answer(self, method: str) -> None:
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if size > MOST_BODY:
                self.close_connection = True
                raise Refused(413, "too_large", "the body is over 256 KB")
            raw = self.rfile.read(size) if size else b""
            path, _, query = self.path.partition("?")
            if not path.startswith(self.mock.base + "/"):
                raise Refused(404, "not_found", "no such path")
            path = "/v0" + path[len(self.mock.base):]
            if self._walled(raw):
                return self._reply(403, b"<html>Request blocked</html>", "text/html")
            for fault in self.mock.faults:
                if fault[0] in path and fault[2] > 0:
                    fault[2] -= 1
                    if fault[1] == 0:  # the answer is lost on its way, after the server did what was asked
                        self._route(method, path, parse_qs(query), raw, lost=True)
                        self.close_connection = True
                        self.connection.close()
                        return
                    if fault[1] in (200, 403):  # the page of a proxy or of a firewall
                        return self._reply(fault[1], b"<html>not the API</html>", "text/html")
                    raise Refused(fault[1], "unavailable", "a fault that was asked for")
            self._route(method, path, parse_qs(query), raw)
        except Refused as error:
            self._reply(error.status, error.body(), **({"Retry_After": "1"} if error.status in (429, 503) else {}))
        except (BrokenPipeError, ConnectionError):
            self.close_connection = True

    def _walled(self, raw: bytes) -> bool:
        """The network in front of the server: 3,000 calls in five minutes, and words it does not like. Its no has no code."""
        now, recent = time.monotonic(), self.mock.recent
        with self.mock.lock:
            recent.append(now)
            while recent[0] < now - 300:
                recent.popleft()
            return len(recent) > 3000 or bool(self.mock.firewall) and self.mock.firewall.encode() in raw

    def _session(self, name: str) -> Session:
        if not (session := self.mock.sessions.get(name)):
            raise Refused(404, "not_found", "no such session")
        return session

    def _route(self, method: str, path: str, query: dict[str, list[str]], raw: bytes, lost: bool = False) -> None:
        mock, reply = self.mock, (lambda *a, **k: None) if lost else self._reply
        said = self.headers.get("Authorization", "")
        if (method, path) == ("GET", "/v0/maintenance"):
            return reply(200, {"active": False, "ends_at": None, "next_start": None, "next_end": None, "daily": None, "note": None, "paused": []})
        if not said.startswith("Bearer "):
            raise Refused(401, "key_missing", "send your key as Authorization: Bearer")
        if mock.revoked or said[7:] != mock.key:
            raise Refused(401, "key_revoked" if mock.revoked else "key_invalid", "this key does not play")
        if not mock.rate.takes():
            raise Refused(429, "rate_limited", "over 20 requests a second")
        def body() -> Any:
            try:
                return json.loads(raw) if raw else {}
            except ValueError as error:
                raise Refused(400, "bad_request", "the body is not JSON") from error
        def wait(most: float, default: float) -> float:
            try:
                value = float(query.get("wait", [default])[0])
            except ValueError as error:
                raise Refused(422, "bad_request", "wait is a number of seconds") from error
            if not 0 <= value <= most:
                raise Refused(422, "bad_request", f"wait is 0 to {most}")
            return value
        if (method, path) == ("GET", "/v0/me"):
            open_ones = [s.view() for s in mock.sessions.values() if s.open]
            return reply(200, {"name": "mock", "quota": mock.quota(), "session": open_ones[0] if open_ones else None, "sessions": open_ones, "wire_version": "aubg-wire/0.1", "server_time": utc(),
                               "region": "seoul", "pending_starts": [], "maintenance": None, "key_id": "gk-mock", "client_latest": None})
        if (method, path) == ("POST", "/v0/sessions"):
            return reply(*mock.start(body()))
        parts = path.split("/")
        if len(parts) < 4 or parts[:3] != ["", "v0", "sessions"]:
            raise Refused(404, "not_found", "no such path")
        session, rest = self._session(parts[3]), "/".join(parts[4:])
        if (method, rest) == ("GET", ""):
            with session.lock:
                return reply(200, session.view())
        if method == "GET" and rest.startswith("files/"):
            if not (file := session.files.get(rest[6:])):
                raise Refused(404, "not_found", "no such file")
            return reply(200, file[1], file[0])
        if (method, rest) == ("GET", "result"):
            with session.lock:
                found = session.result()
                if session.unconfirmed > 0 and found["outcome"]:
                    session.unconfirmed -= 1
                    found["outcome"] = {"available": False}
                return reply(200, found)
        if (method, rest) == ("POST", "receipt"):
            if len(raw) > 4096:
                raise Refused(413, "too_large", "a receipt is at most 4096 bytes")
            if not isinstance(body(), dict) or body().get("session_id") != session.id:
                raise Refused(422, "bad_request", "not a receipt of this session")
            if session.receipt is not None:
                raise Refused(409, "bad_request", "this game has its receipt")
            session.receipt = body()
            return reply(204, b"")
        if (method, rest) == ("POST", "end"):
            asked = body() if isinstance(body(), dict) else {}
            if query.get("only_if") == ["queued"] and session.state != "queued":
                raise Refused(409, "not_queued", "the game has left the queue", state=session.state)
            reason = asked.get("reason")
            if reason is not None and (reason != "agent_timeout" or session.setting != "realtime"):
                raise Refused(403, "setting_not_permitted", "only an Asynchronous game may be ended with agent_timeout")
            session.end(reason or "participant_end")
            return reply(200, {"state": session.state, "reason": session.reason, "ending": False, "end_note": session.view()["end_note"]})
        if rest == "stream" and method == "GET":
            return self._stream(session)
        if (method, rest) not in (("GET", "observation"), ("POST", "act")):
            raise Refused(404, "not_found", "no such path")
        if session.setting == "realtime":
            raise Refused(409, "wrong_setting", "an Asynchronous game is played over the stream")
        if rest == "observation":
            until = time.monotonic() + wait(session.rules["observation_max_wait_s"], 60)
            while session.game is None and session.open and time.monotonic() < until:
                time.sleep(0.02)
            if session.game is None:
                return reply(200, {"done": True, "state": "done", "reason": session.reason} if not session.open else {"waiting": False, "state": session.state, "ending": False, "machine_start": None})
            if (flying := getattr(session, "flying", None)) and not flying["done"].is_set():
                raise Refused(503, "unavailable", "not ready: observe again")
            with session.lock:
                return reply(200, session.game.observation())
        if session.game is None:
            raise Refused(409, "not_playing", "the game has not begun", state=session.state)
        self._act(session, raw, wait(session.rules["act_wait_s"], session.rules["act_wait_s"]), reply)

    def _act(self, session: Session, raw: bytes, patience: float, reply: Callable[..., None]) -> None:
        """Plays the act in a thread of its own; who asks again meanwhile with the same bytes waits for the same reply."""
        with session.server.lock:
            flying = getattr(session, "flying", None)
            if flying and not flying["done"].is_set():
                if flying["raw"] != raw:
                    raise Refused(409, "act_in_flight", "another act for this frame is being played")
            else:
                flying = session.flying = {"raw": raw, "done": threading.Event(), "reply": None}  # type: ignore[attr-defined]
                def play() -> None:
                    time.sleep(session.server.act_takes_s)
                    try:
                        with session.lock:
                            flying["reply"] = (200, session.game.act(raw))  # type: ignore[union-attr]
                    except Refused as error:
                        flying["reply"] = error
                    finally:
                        flying["done"].set()
                threading.Thread(target=play, daemon=True).start()
        if not flying["done"].wait(patience):
            return reply(202, {"pending": True, "obs_id": session.game.obs_id, "detail": "the act still plays; send the same body again"})  # type: ignore[union-attr]
        if isinstance(flying["reply"], Refused):
            if session.reason == "security_violation":
                self.mock.revoked = True
            raise flying["reply"]
        return reply(*flying["reply"])

    def _stream(self, session: Session) -> None:
        key = self.headers.get("Sec-WebSocket-Key")
        if not key or "websocket" not in self.headers.get("Upgrade", "").lower():
            raise Refused(422, "bad_request", "this path is a WebSocket")
        if len(session.streams) >= 2:
            raise Refused(429, "rate_limited", "two streams at once for a session")
        self.send_response(101)
        for name, value in (("Upgrade", "websocket"), ("Connection", "Upgrade"), ("Sec-WebSocket-Accept", ws.accept_of(key))):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.flush()
        self.close_connection = True
        socket = ws.Socket(self.connection, client=False)
        if self.mock.closes:
            return socket.close(*self.mock.closes.pop(0))
        if session.setting != "realtime" or session.game is None:
            return socket.close(4409, "wrong_setting" if session.setting != "realtime" else "not_playing")
        if session.game.over:
            return socket.close(4000, "ended")
        Stream(session, socket).run()
        if session.reason == "security_violation":
            self.mock.revoked = True


MockServer.act_takes_s = 0.0  # type: ignore[attr-defined]  # tests make an act last, to meet a 202
