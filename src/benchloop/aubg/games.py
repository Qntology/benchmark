"""The two kinds of game, without a socket. ``now`` is a clock in seconds that is handed in, so that a test can let 110 seconds go by at once."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from typing import Any

from .rules import ACT_ID, STEP_S, Refused, check_act, check_chunk, check_words, steps_of
from .worlds import World

NOTHING = {"keys": [], "buttons": [], "dx": 0, "dy": 0, "scroll": 0, "repeat": 1}
MEASURED = ("won", "placement", "kills", "survival_s", "damage_dealt", "points")


class Game:
    """What both kinds share: how it ends and what the result says."""

    def __init__(self, world: World, rules: Mapping[str, Any], now: Callable[[], float]) -> None:
        self.world, self.rules, self.now = world, rules, now
        self.begun, self.state, self.reason, self.acts, self.system_inputs, self.shown = now(), "playing", None, 0, 0, False
        self.forbidden: dict[str, str] = {}  # acts with a system key that were answered already

    @property
    def over(self) -> bool:
        return self.state != "playing"

    def end(self, reason: str) -> None:
        if not self.over:
            self.state, self.reason = "failed" if reason == "infra_failure" else "done", reason

    def look_for_end(self) -> None:
        if self.world.over:
            self.end("won" if self.world.outcome()["won"] else "died")
        elif self.world.step * STEP_S >= self.rules["game_time_cap_s"]:
            self.end("game_time_cap")
        elif self.now() - self.begun >= self.rules["wall_cap_s"]:
            self.end("wall_cap")

    def refuses(self, error: Refused, name: Any, whole: str) -> Refused:
        """A system key is counted; the second ends the game, and the key is revoked. The same act sent again after a lost answer is not a second one."""
        if error.code == "system_input" and self.forbidden.get(str(name)) != whole:
            self.forbidden[str(name)] = whole
            self.system_inputs += 1
            if self.system_inputs > 1:
                self.end("security_violation")
        return error

    def outcome(self) -> dict[str, Any] | None:
        """Null is "not measured", never zero. A game stopped before its end has a place among those still alive, and no points."""
        if self.reason == "security_violation":
            return None
        if self.reason in ("operator_stop", "infra_failure"):
            return {"available": False}
        found = self.world.outcome()
        out = {"available": True, "placement_range": None, "survival_censored": False, **{name: found[name] for name in MEASURED}}
        if self.reason in ("participant_end", "agent_timeout", "wall_cap") and not found["died"]:
            out.update(won=False, points=None, survival_censored=True, placement=found["placement"] if found["placement"] > 1 else None)
        return out


class Paused(Game):
    """Synchronous: the game stands still until the act for its frame comes, 110 s at most."""

    def __init__(self, world: World, rules: Mapping[str, Any], now: Callable[[], float], keep: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None) -> None:
        super().__init__(world, rules, now)
        # ``keep`` turns the raw pictures and sound of a reply into files and gives the reply their addresses.
        self.keep = keep or (lambda obs_id, media: {})
        self.number, self.misses, self.replies, self.every = 0, 0, {}, rules["media"]["step_frames"] == "all"
        self.offer(b"", self.world.step, [])

    def offer(self, sound: bytes, since: int, frames: list[tuple[int, bytes]]) -> None:
        self.number += 1
        self.obs_id, self.offered = f"{self.number:06d}", self.now()
        self.media = self.keep(self.obs_id, {"picture": self.world.picture(), "sound": sound, "since": since, "step": self.world.step, "frames": frames})

    def left(self) -> float:
        return self.rules["decision_budget_s"] - (self.now() - self.offered)

    def pass_time(self) -> None:
        """Decisions that were not made in time: each plays one step without input, and the frame after it is offered."""
        while not self.over and self.left() <= 0:
            late = self.offered + self.rules["decision_budget_s"]
            self.misses += 1
            if self.misses > self.rules["max_misses_in_row"]:
                self.end("agent_timeout")
                return
            since = self.world.step
            sound = self.world.play([NOTHING])
            self.look_for_end()
            if not self.over:
                self.offer(sound, since, [])
                self.offered = late
        self.look_for_end()

    def observation(self) -> dict[str, Any]:
        self.pass_time()
        if self.over:
            return {"done": True, "state": self.state, "reason": self.reason}
        self.shown = True
        return {"obs_id": self.obs_id, "step": self.world.step, "image": None, "audio": None, "audio_layout": None, **{k: v for k, v in self.media.items() if k != "act_frames"},
                "decision_seconds_left": self.left(), "done": False, "reason": None}

    def act(self, raw: bytes) -> dict[str, Any]:
        """Applied once for each frame and body: the same bytes again get the same reply, and nothing plays twice."""
        try:
            body = json.loads(raw)
        except ValueError as error:
            raise Refused(400, "bad_request", "the body is not JSON") from error
        same = hashlib.sha256(raw).hexdigest()
        obs_id = body.get("obs_id") if isinstance(body, Mapping) else None
        if isinstance(obs_id, str) and self.replies.get(obs_id, ("",))[0] == same:
            return self.replies[obs_id][1]
        waited_for = self.obs_id
        self.pass_time()
        if self.over:
            raise Refused(409, "not_playing", "the game is over", state=self.state)
        try:
            steps = check_act(body, self.rules)
        except Refused as error:
            raise self.refuses(error, obs_id, same) from None
        if obs_id != self.obs_id:
            expired = obs_id == waited_for
            raise Refused(409, "obs_expired" if expired else "obs_stale", "the time for this frame ran out" if expired else "another frame waits for a decision", obs_id=self.obs_id)
        since, sound, frames = self.world.step, b"", []
        if self.every:
            for number, step in enumerate(steps_of(body["chunk"]), 1):
                sound += self.world.play([step])
                if self.world.over:
                    break
                if number < steps:  # the last one is the reply's own frame
                    frames.append((self.world.step, self.world.picture()))
        else:
            sound = self.world.play(body["chunk"])
        self.acts, self.misses = self.acts + 1, 0
        self.look_for_end()
        reply = {"ok": True, "nominal_time_s": self.world.step * STEP_S, "done": self.over, "reason": self.reason, "act_frames": None, "obs_id": None, "step": None, "image": None,
                 "audio": None, "audio_layout": None, "decision_seconds_left": None}
        old = self.obs_id
        self.offer(sound, since, frames)
        if self.over:
            reply.update({k: v for k, v in self.media.items() if k != "image"})
        else:
            reply.update(obs_id=self.obs_id, step=self.world.step, decision_seconds_left=self.left(), **self.media)
        self.replies[old] = (same, reply)
        return reply


class Running(Game):
    """Asynchronous, version 9, ``action_end``: the clock never waits. :meth:`tick` is called once for every tick of the clock."""

    def __init__(self, world: World, rules: Mapping[str, Any], now: Callable[[], float]) -> None:
        super().__init__(world, rules, now)
        self.at = 0  # the current tick
        self.plan: list[dict[str, Any]] = []
        self.on_the_way = 0  # ticks an accepted act needs from the server to the game: its steps for ticks that passed meanwhile are lost
        self.free_at, self.last_received, self.accepted, self.delays = 0, -1, {}, []

    def tick(self, picture: bool = True) -> tuple[int, bytes | None, bytes]:
        """The next tick begins: its number, the picture as it stands when it begins, and the sound of its step. What was held in it shows on
        the picture of the tick after it, so the picture of ``end_tick`` is the first with the whole act in it."""
        self.at += 1
        seen = self.world.picture() if picture else None
        sound = self.world.play([self.plan.pop(0) if self.plan else NOTHING])
        self.look_for_end()
        return self.at, seen, sound

    def act(self, message: Mapping[str, Any]) -> dict[str, Any]:
        """The answer to an ``act``: an ``act_ack`` or an ``act_refused``."""
        act_id = message.get("act_id")
        if isinstance(act_id, str) and act_id in self.accepted:
            return self.accepted[act_id]
        try:
            if not isinstance(act_id, str) or not ACT_ID.match(act_id):
                raise Refused(422, "bad_request", "act_id is 1 to 64 letters, digits, dots, colons and dashes")
            if unknown := sorted(set(message) - {"type", "act_id", "seen_tick", "reasoning", "chunk", "reasoning_kind", "reasoning_compacted", "usage"}):
                raise Refused(422, "unknown_field", f"{unknown[0]!r} is no field of an act")
            if self.over:
                raise Refused(409, "not_playing", "the game is over")
            check_words(message, self.rules, must=True)
            seen = message.get("seen_tick")
            if isinstance(seen, bool) or not isinstance(seen, int) or not 0 <= seen <= self.at:
                raise Refused(422, "bad_request", f"seen_tick is the tick of a frame that was shown, at most {self.at}")
            steps = check_chunk(message.get("chunk"), self.rules)
            if self.last_received == self.at:
                raise Refused(429, "rate_limited", "one act a tick")
            if self.at < self.free_at or seen < self.free_at:
                raise Refused(409, "act_in_flight", f"the previous act plays until tick {self.free_at}: decide on a frame of tick {self.free_at} or later", end_tick=self.free_at)
        except Refused as error:
            self.refuses(error, act_id, json.dumps(message, sort_keys=True))
            return {"type": "act_refused", "act_id": act_id if isinstance(act_id, str) else "", "code": error.code, "detail": error.detail, "end_tick": error.more.get("end_tick")}
        applied = self.at + 1
        self.last_received, self.free_at, self.acts = self.at, applied + steps, self.acts + 1
        # The rest plays at its planned ticks and ``end_tick`` stays (api.md: "the steps whose ticks have passed are skipped").
        late = min(self.on_the_way, steps)
        self.plan = [NOTHING] * late + steps_of(message["chunk"])[late:]
        delay = (applied - seen) * STEP_S * 1000
        self.delays.append(delay)
        self.accepted[act_id] = {"type": "act_ack", "act_id": act_id, "seen_tick": seen, "received_tick": self.at, "applied_tick": applied, "delay_ms": delay, "end_tick": self.free_at}
        return self.accepted[act_id]

    def latency(self, rtt: list[float] = ()) -> dict[str, Any]:  # type: ignore[assignment]
        def at(values: list[float], part: float) -> float | None:
            return sorted(values)[min(int(len(values) * part), len(values) - 1)] if values else None
        return {"region": "seoul", "rtt_ms_p50": at(list(rtt), 0.5), "rtt_ms_p95": at(list(rtt), 0.95), "rtt_samples": len(rtt), "act_delay_ms_p50": at(self.delays, 0.5),
                "act_delay_ms_p95": at(self.delays, 0.95), "acts": self.acts}
