"""Plays one game on either track of a server that speaks AUBG's wire, with a player that gets a picture and sound and gives a chunk.

It refuses every address that is not this machine. An official game can only be begun by the user: the key is theirs, the terms are theirs to
accept, the first game fixes model, harness and effort, and there is no practice game. Until they say so there is no switch for it here.
"""
from __future__ import annotations

import base64
import http.client
import io
import json
import secrets
import socket
import threading
import time
import wave
from collections import Counter
from collections.abc import Callable
from typing import Any, Protocol
from urllib.parse import urljoin, urlsplit

from PIL import Image

from . import video, ws
from .rules import HIGH, WIDE, Refused, check_chunk, samples

HERE = ("127.0.0.1", "localhost", "::1")
NAME = "louis-vision-adapter"
VERSION = "1"
NEUTRAL = [{"repeat": 1}]
AGAIN = (429, 500, 502, 503, 504)
# 20 a second in bursts of 200, and 3,000 in any five minutes with all calls together: this many at once and a second never meet either limit.
BURST, A_SECOND = 200, 9.0
FIRST_PAUSE_S = 0.25
HOLD_S = 16 * 110.0  # a silent Synchronous game is held so long
MOST_GONE = 300  # steps of silence or sound that are handed over after a gap
WALL_S = 180.0  # how long the network in front of the server is left alone after it refused a call


class NotThisMachine(ValueError):
    pass


class Problem(Exception):
    """The server's no."""

    def __init__(self, status: int, body: dict[str, Any]) -> None:
        self.status, self.code, self.body = status, body.get("code"), body
        super().__init__(f"{status} {self.code}: {body.get('detail')}")


class Player(Protocol):
    def answer(self, rgb: bytes, sound: bytes, gone: int, step: int) -> tuple[list[dict[str, Any]], str]:
        """``rgb``: 1024x576. ``sound``: s16le, left and right, since the last picture it answered; ``gone``: the steps since then, ten seconds at most;
        ``step``: of the match. Gives a chunk and what it does."""


def only_here(base_url: str) -> None:
    parts = urlsplit(base_url)
    if parts.scheme != "http" or parts.hostname not in HERE:
        raise NotThisMachine(f"{parts.hostname}: this adapter plays only on this machine. An official game is the user's to begin")


class Api:
    """The calls, with the document's rule for trying again: the same bytes, a pause that grows, never after a refusal that has a code."""

    def __init__(self, base_url: str, key: str, sleep: Callable[[float], None] = time.sleep) -> None:
        only_here(base_url)
        self.base, self.key, self.sleep, self.tries = base_url.rstrip("/"), key, sleep, 0
        self.held, self.at, self.waited_s, self.lock = float(BURST), time.monotonic(), 0.0, threading.Lock()
        parts = urlsplit(self.base)
        self.host, self.port, self.path = parts.hostname or "", parts.port or 80, parts.path

    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.key}", "User-Agent": f"{NAME}/{VERSION}", "AUBG-Wire-Version": "aubg-wire/0.1"}

    def pace(self) -> None:
        """Waits until another call is allowed."""
        with self.lock:
            now = time.monotonic()
            self.held, self.at = min(float(BURST), self.held + (now - self.at) * A_SECOND) - 1, now
            wait = max(-self.held / A_SECOND, 0.0)
            self.waited_s += wait
        if wait:
            time.sleep(wait)

    def once(self, method: str, target: str, body: bytes | None, timeout: float) -> tuple[int, dict[str, str], bytes]:
        line = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        try:
            line.request(method, target, body, {**self.headers(), **({"Content-Type": "application/json"} if body is not None else {})})
            reply = line.getresponse()
            return reply.status, {name.lower(): value for name, value in reply.getheaders()}, reply.read()
        finally:
            line.close()

    def call(self, method: str, target: str, body: bytes | None = None, *, hold: float = 0.0, tries: int = 5, timeout: float = 330, once: bool = False, whole: bool = False) -> Any:
        """The JSON or the bytes of the answer. ``target`` is below the base; ``whole``: from the root of the server.

        ``hold``: seconds the server waits for us. So long a lost network is tried again, and what is not an answer of this API (a page of a proxy, a
        redirect) is a lost network too. Only a 500 keeps its five tries. ``once``: a no without a code comes back at once."""
        path, begun, tried = target if whole else self.path + target, time.monotonic(), 0
        while True:
            tried += 1
            self.pace()
            pause, patient = min(0.25 * 2 ** (tried - 1), 10.0), True
            try:
                status, headers, data = self.once(method, path, body, timeout)
            except (OSError, http.client.HTTPException) as error:
                lost: Exception = error
            else:
                kind = headers.get("content-type", "")
                said, reads = None, True
                if data and "json" in kind:
                    try:
                        said = json.loads(data)
                    except ValueError:
                        reads = False
                if status == 202 and method == "POST" and path.endswith("/act"):
                    tried = 0
                    continue  # still played: the same bytes again
                if 200 <= status < 300 and reads and "html" not in kind:
                    return said if "json" in kind else data
                problem = Problem(status, said if isinstance(said, dict) else {"detail": "not an answer of this API"})
                if status >= 400 and problem.code and (status not in AGAIN or problem.code == "maintenance"):
                    raise problem
                if 400 <= status < 500 and not problem.code and status != 429:
                    if once:
                        raise problem
                    pause = WALL_S  # the word of the network in front of the server: every call stops for some minutes
                try:
                    pause = max(pause, float(headers.get("retry-after") or 0))
                except ValueError:
                    pass
                lost, patient = problem, status != 500
            if tried >= tries and not (patient and time.monotonic() - begun < hold):
                raise lost
            self.tries += 1
            self.sleep(pause)

    def file(self, address: str, hold: float = 0.0) -> bytes:
        """Only an address the server gave, and only on the server itself: the key goes nowhere else."""
        whole = urlsplit(urljoin(self.base + "/", address))
        if (whole.scheme, whole.hostname, whole.port or 80) != ("http", self.host, self.port):
            raise NotThisMachine(f"a file on another host: {whole.hostname}")
        data = self.call("GET", whole.path + (f"?{whole.query}" if whole.query else ""), hold=hold, whole=True)
        return data if isinstance(data, bytes) else json.dumps(data).encode()

    def start(self, setting: str, model: str, harness: str, version: str, effort: str | None = None) -> str:
        """A new game, or the one that is still open."""
        asked = {"map": "sanhok", "label": "local mock run", "client_token": secrets.token_hex(12), "track": "t1", "setting": setting, "region": "auto",
                 "agent": {"model": model, "harness": harness, "harness_version": version, "self_hosted": True, **({"reasoning_budget": effort} if effort else {})},
                 "client": {"name": NAME, "version": VERSION}, "media": {"step_frames": "sheet_last"}}
        try:
            return self.call("POST", "/sessions", json.dumps(asked).encode())["session_id"]
        except Problem as problem:
            if problem.code == "session_open":
                return problem.body["session_id"]
            raise


def rgb_of(picture: bytes) -> bytes:
    image = Image.open(io.BytesIO(picture)).convert("RGB")
    return (image if image.size == (WIDE, HIGH) else image.resize((WIDE, HIGH), Image.Resampling.BILINEAR)).tobytes()


def fit_sound(sound: bytes, steps: int, step: int) -> bytes:
    """As long as the steps it belongs to: silence before what is missing, the oldest cut off when there is more."""
    wanted = samples(steps, max(step - steps, 0)) * 4
    return bytes(wanted - len(sound)) + sound if len(sound) < wanted else sound[len(sound) - wanted:]


class Game:
    """What both tracks share: asking the player, keeping what it says lawful, and the record."""

    def __init__(self, api: Api, player: Player, record: Callable[[dict[str, Any]], None] | None = None, model: str = "local") -> None:
        self.api, self.player, self.record, self.model = api, player, record or (lambda row: None), model
        self.guarded, self.decided = 0, 0

    def ask(self, rules: dict[str, Any], rgb: bytes, sound: bytes, gone: int, step: int) -> tuple[list[dict[str, Any]], str, dict[str, Any]]:
        """Nothing the server would refuse is ever sent: a second system shortcut would end the game and cost the key."""
        begun = time.monotonic()
        gone = min(gone, MOST_GONE)
        try:
            chunk, why = self.player.answer(rgb, fit_sound(sound, gone, step), gone, step)
            check_chunk(chunk, rules)
        except Refused as error:
            self.guarded += 1
            chunk, why = NEUTRAL, f"held back: {error.code}"
        self.decided += 1
        usage = {"provider": "self_hosted", "model": self.model, "calls": 1, "model_wall_s": round(time.monotonic() - begun, 4), "billing": "self_hosted"}
        return chunk, why[:2000], usage if "usage" in rules["optional_act_fields"] else {}

    def result(self, session: str, wait_s: float = 300) -> dict[str, Any]:
        until = time.monotonic() + wait_s
        while True:
            try:
                found = self.api.call("GET", f"/sessions/{session}/result", hold=wait_s)
            except Problem as problem:
                if problem.code != "not_done" or time.monotonic() > until:
                    raise
            else:
                if (found.get("outcome") or {"available": True})["available"] or found["reason"] in ("operator_stop", "infra_failure") or time.monotonic() > until:
                    return {**found, "official": False}  # this machine's
            time.sleep(0.2)


class Paused(Game):
    """Synchronous."""

    def play(self, session: str, most_acts: int = 10**9) -> dict[str, Any]:
        view = self.api.call("GET", f"/sessions/{session}", hold=HOLD_S)
        if view.get("setting", "standard") != "standard":
            raise ValueError("this game does not wait: it is played over the stream")
        rules, before, seen = view["rules"], None, None
        hold = max(rules["max_misses_in_row"] * rules["decision_budget_s"], 1.0)
        while self.decided < most_acts:
            if seen is None:
                seen = self.api.call("GET", f"/sessions/{session}/observation?wait=25", hold=hold)
                if seen.get("done"):
                    break
                if seen.get("obs_id") is None:  # still in the queue
                    seen = None
                    continue
            rgb, sound = rgb_of(self.api.file(seen["image"], hold)), b""
            if seen.get("audio"):
                with wave.open(io.BytesIO(self.api.file(seen["audio"], hold))) as file:
                    sound = file.readframes(file.getnframes())
            # Who joins a game that is under way has nothing to remember of it.
            gone = seen["step"] - (seen["step"] if before is None else before)
            chunk, why, usage = self.ask(rules, rgb, sound, gone, seen["step"])
            body = {"obs_id": seen["obs_id"], "reasoning": why, "chunk": chunk, **({"usage": usage} if usage else {})}
            asked = time.monotonic()
            try:
                reply = self.act(session, body, hold)
            except Problem as problem:
                if problem.code in ("obs_stale", "obs_expired", "act_in_flight"):
                    seen = None
                    continue
                if problem.code == "not_playing":
                    break
                raise
            self.record({"track": "synchronous", "step": seen["step"], "chunk": chunk, "why": why, "took_s": round(time.monotonic() - asked, 3), "left_s": round(seen["decision_seconds_left"], 1), **usage})
            before, seen = seen["step"], None if reply["done"] else reply
            if reply["done"]:
                break
        else:
            self.api.call("POST", f"/sessions/{session}/end", b"{}", hold=hold)
        return self.result(session)

    def act(self, session: str, body: dict[str, Any], hold: float) -> dict[str, Any]:
        """The game waits for us: as long as the server holds it, the same bytes go out again."""
        target = f"/sessions/{session}/act"
        try:
            return self.api.call("POST", target, json.dumps(body).encode(), hold=hold, once=True)
        except Problem as problem:
            if problem.code or problem.status != 403:
                raise
        # A firewall reads the words of an act and may refuse them, every time: the act goes without them.
        return self.api.call("POST", target, json.dumps({name: value for name, value in body.items() if name != "reasoning"}).encode(), hold=hold)


class Newest:
    """What the reader of the stream has: the newest picture with its tick, and all sound that was not used yet, tick by tick."""

    def __init__(self) -> None:
        self.ready, self.picture, self.tick, self.sound = threading.Condition(), b"", -1, {}  # the picture: a JPEG, or one that came out of the decoder
        self.answers: dict[str, dict[str, Any]] = {}
        self.over: dict[str, Any] | None = None
        self.broken: Exception | None = None  # why the reader gave up while the game may go on
        self.begun: int | None = None  # the tick of the first connection

    @property
    def done(self) -> bool:
        return self.over is not None or self.broken is not None

    def sound_until(self, begin: int, end: int) -> bytes:
        """The sound of the ticks from ``begin`` to before ``end``, the last ten seconds at most. A tick that never came is silent for as long."""
        with self.ready:
            out = b"".join(self.sound.get(tick) or bytes(samples(1, tick) * 4) for tick in range(max(begin, end - MOST_GONE), end))
            for tick in [tick for tick in self.sound if tick < end]:
                del self.sound[tick]
        return out


class Running(Game):
    """Asynchronous, ``action_end``: a reader of its own keeps the newest picture; the next act is decided on a picture of ``end_tick`` or later."""

    socket: ws.Socket | None = None
    wall_s = WALL_S
    silence_s = 15.0
    decoder: video.Decoder | None = None

    def connect(self, session: str) -> ws.Socket:
        self.api.pace()  # an upgrade is a call like any other
        key = ws.new_key()
        sock = socket.create_connection((self.api.host, self.api.port), timeout=10)
        try:
            lines = [f"GET {self.api.path}/sessions/{session}/stream HTTP/1.1", f"Host: {self.api.host}:{self.api.port}", "Upgrade: websocket", "Connection: Upgrade", f"Sec-WebSocket-Key: {key}",
                     "Sec-WebSocket-Version: 13", *(f"{name}: {value}" for name, value in self.api.headers().items())]
            sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
            head = b""
            while b"\r\n\r\n" not in head:
                got = sock.recv(4096)
                if not got or len(head) > 65536:
                    raise ws.Closed()
                head += got
            head, _, rest = head.partition(b"\r\n\r\n")
            words = head.split(None, 2)
            if len(words) < 2 or not words[1].isdigit():
                raise ws.Closed(1002, "not HTTP")
            if words[1] != b"101":
                try:
                    said = json.loads(rest)
                except ValueError:
                    said = None
                raise Problem(int(words[1]), said if isinstance(said, dict) else {"detail": "not an answer of this API"})
            if ws.accept_of(key).encode() not in head:
                raise ws.Closed(1002, "not a WebSocket")
        except BaseException:
            sock.close()
            raise
        # A line that says nothing is a lost one: pictures and sound come every tick and a ping every few seconds.
        sock.settimeout(self.silence_s)
        return ws.Socket(sock, client=True, already=rest)

    def hear(self, line: ws.Socket, newest: Newest) -> None:
        """One message. What cannot be read is left out, as new kinds of messages may come at any time."""
        kind, data = line.receive()
        try:
            if kind == ws.BINARY:
                medium, tick = data[0], int.from_bytes(data[1:5], "big")
                # Every picture of H.264 has to be read, also while the player decides: the next ones build on it.
                shown = data[5:] if medium == 1 and self.decoder is None else self.decoder.feed(data[5:], tick) if medium == 1 and self.decoder else None
                with newest.ready:
                    if shown is not None and tick > newest.tick:
                        newest.picture, newest.tick = shown, tick
                    elif medium == 2:
                        newest.sound[tick] = data[5:]
                    newest.ready.notify_all()
                return
            message = json.loads(data)
            what = message["type"]
            if what == "ping":
                line.text(json.dumps({"type": "pong", "id": message["id"]}))
            with newest.ready:
                if what == "ended":
                    newest.over = message
                elif what in ("act_ack", "act_refused"):
                    newest.answers[message["act_id"]] = message
                elif what == "hello":
                    self.rules, self.greeted = message["rules"], True
                    newest.begun = message["start_tick"] if newest.begun is None else newest.begun
                newest.ready.notify_all()
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            self.unread += 1

    def read(self, session: str, newest: Newest) -> None:
        """Reads until the game is over, and connects again when the line breaks, however often: the match goes on without us and counts."""
        pause = FIRST_PAUSE_S
        try:
            while not newest.done and not self.stop.is_set():
                self.greeted, line = False, None
                try:
                    line = self.connect(session)
                    if self.decoder:
                        self.decoder.forget()
                    self.socket = line
                    while not newest.over:
                        self.hear(line, newest)
                except (OSError, ws.Closed) as closed:
                    code, reason = getattr(closed, "code", 1006), getattr(closed, "reason", "")
                    if code == 4000:
                        newest.over = newest.over or {"state": "done", "reason": None}
                    elif code in (4401, 4404) or code == 4409 and reason != "not_playing":
                        newest.broken = closed
                except Problem as problem:
                    if problem.status in (401, 403, 404) and problem.code:
                        newest.broken = problem
                    elif 400 <= problem.status < 500 and problem.status != 429:
                        self.stop.wait(self.wall_s)  # the network in front of the server says nothing about the game
                finally:
                    self.socket = None
                    if line:
                        self.lost += not newest.over and not self.stop.is_set()
                        line.drop()
                    with newest.ready:
                        newest.ready.notify_all()
                if not newest.done:
                    pause = FIRST_PAUSE_S if self.greeted else min(pause * 2, 10.0)
                    self.stop.wait(pause)
        except Exception as error:  # noqa: BLE001  whoever waits for a picture has to hear of it
            newest.broken = error
        finally:
            with newest.ready:
                newest.ready.notify_all()

    def play(self, session: str, most_acts: int = 10**9) -> dict[str, Any]:
        while (view := self.api.call("GET", f"/sessions/{session}", hold=HOLD_S))["state"] in ("queued", "starting"):
            time.sleep(0.25)
        self.rules = view["rules"]
        if view.get("setting") != "realtime":
            raise ValueError("this game waits for its acts: it is played over HTTP")
        # Before the stream is opened: a game nobody ever connected to is given back, one whose stream was opened is not.
        codec = self.rules["realtime"]["video_codec"]
        if codec != "jpeg" and not (codec == "h264" and video.can_read()):
            raise NotImplementedError(f"the stream is {codec}: reading it needs a decoder (the package av for h264), which is not on this machine")
        self.decoder = video.Decoder(self.rules["realtime"]["stream_fps"], self.rules["realtime"]["tick_hz"]) if codec == "h264" else None
        self.silence_s = max(3 * (self.rules["realtime"].get("ping_interval_s") or 5.0), 1.0)
        self.stop, self.lost, self.unread, newest = threading.Event(), 0, 0, Newest()
        reader = threading.Thread(target=self.read, args=(session, newest), daemon=True)
        reader.start()
        try:
            self.decide(session, newest, most_acts)
        finally:
            self.stop.set()
            if line := self.socket:
                line.close()
                line.drop()
            reader.join(5)
        if newest.broken:
            raise newest.broken
        return self.result(session)

    def decide(self, session: str, newest: Newest, most_acts: int) -> None:
        free_at, heard, misses, mark = 1, None, 0, secrets.token_hex(4)
        while self.decided < most_acts:
            with newest.ready:
                newest.ready.wait_for(lambda: newest.done or newest.begun is not None and newest.tick >= free_at and newest.tick > (heard or 0), timeout=30)
                if newest.done:
                    return
                if newest.begun is None or newest.tick < free_at or newest.tick <= (heard or 0):
                    continue
                picture, tick = newest.picture, newest.tick
            # The picture of a tick is as it stands when the tick begins: what sounded before it belongs to it.
            heard = newest.begun if heard is None else heard
            sound, gone, begun = newest.sound_until(heard, tick), tick - heard, time.monotonic()
            chunk, why, usage = self.ask(self.rules, rgb_of(picture) if isinstance(picture, bytes) else video.rgb(picture), sound, gone, tick)
            heard = tick
            if time.monotonic() - begun > self.rules["decision_budget_s"]:
                misses += 1
                if misses > self.rules["max_misses_in_row"]:
                    return self.end(session, newest, "agent_timeout")
                continue
            misses = 0
            act = {"type": "act", "act_id": f"{mark}-{self.decided}", "seen_tick": tick, "reasoning": why, "chunk": chunk, **({"usage": usage} if usage else {})}
            answer = self.send(act, newest)
            if answer and answer.get("end_tick"):
                free_at = answer["end_tick"]
            self.record({"track": "asynchronous", "tick": tick, "chunk": chunk, "why": why, "answer": answer, **usage})
        self.end(session, newest)

    def end(self, session: str, newest: Newest, reason: str | None = None) -> None:
        """Over the stream, and by a call of its own when the stream is away or stays silent: an open game would block the key."""
        named = {"reason": reason} if reason else {}
        if self.say({"type": "end", **named}):
            with newest.ready:
                if newest.ready.wait_for(lambda: newest.over is not None, timeout=3):
                    return
        self.api.call("POST", f"/sessions/{session}/end", json.dumps(named).encode(), hold=60)

    def say(self, message: dict[str, Any]) -> bool:
        line = self.socket
        try:
            if line:
                line.text(json.dumps(message))
            return line is not None
        except ws.Closed:
            return False

    def send(self, act: dict[str, Any], newest: Newest, patience: float = 3.0) -> dict[str, Any] | None:
        """The answer to an act; ``None`` when the line broke first. Then nobody knows whether it plays, and it is not sent again: it was decided on a
        picture that is old by now. If it does play, the next act is refused with the tick to wait for."""
        line = self.socket
        if not self.say(act):
            return None
        with newest.ready:
            newest.ready.wait_for(lambda: act["act_id"] in newest.answers or newest.done or self.socket is not line, timeout=patience)
            return newest.answers.pop(act["act_id"], None)


class LouisVision:
    """Our player in a runtime of its own. It gets the picture and the sound and nothing else. ``app`` is a client as in ``meaning_world.App``."""

    def __init__(self, app: Any, rules: str = "official_like") -> None:
        self.app, self.spent, self.pictures, self.risks = app, [], None, Counter()
        reply = app.call("battle_guest", rules=rules)
        self.senses = (reply.get("result") or {}).get("senses", reply.get("error"))

    def answer(self, rgb: bytes, sound: bytes, gone: int, step: int) -> tuple[list[dict[str, Any]], str]:
        reply = self.app.call("battle_answer", rgb_base64=base64.b64encode(rgb).decode(), audio_base64=base64.b64encode(sound).decode(), gone=gone, step=step)
        if not reply.get("ok"):
            raise RuntimeError(f"battle_answer: {reply.get('error')}")
        said = reply["result"]
        self.spent.append(said["spent_ms"])
        self.pictures = said.get("pictures")  # a second, by the danger it sees; an older program does not say
        self.risks[said.get("risk")] += 1
        return tidy(said["chunk"]), in_words(said["chunk"])


def tidy(chunk: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Without the fields that say nothing."""
    empty = {"keys": [], "buttons": [], "dx": 0, "dy": 0, "scroll": 0, "repeat": 1}
    return [{name: value for name, value in entry.items() if value != empty[name]} for entry in chunk]


def in_words(chunk: list[dict[str, Any]]) -> str:
    """What the act does, read off the act itself. The player is a program with small nets and has no other reasoning to give."""
    keys = {key for entry in chunk for key in entry.get("keys", ())}
    does = [words for words, true in (("fires", any("0" in entry.get("buttons", ()) for entry in chunk)), ("runs", {"w", "LeftShift"} <= keys), ("walks", "w" in keys and "LeftShift" not in keys),
                                      ("opens or closes the map", "m" in keys), ("takes or gets in", "f" in keys), ("loads", "r" in keys), ("heals", "GraveAccent" in keys), ("lies down or gets up", "z" in keys)) if true]
    turn = sum(entry.get("dx", 0) * entry.get("repeat", 1) for entry in chunk)
    does += [f"turns {'right' if turn > 0 else 'left'} by {abs(turn) * 90 // 2000} degrees"] if abs(turn) > 40 else []
    return ", ".join(does) or "waits and listens"


