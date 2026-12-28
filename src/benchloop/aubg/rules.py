"""What a session accepts. Written from docs/api.md; tests hold it against the official client's own checks (tests/test_aubg_wire.py)."""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

KEYS = ("Space 1 2 3 4 a d e f q w s z DownArrow UpArrow LeftArrow RightArrow LeftShift RightShift LeftControl LeftAlt c x r g v Tab 5 0 6 7 8 9 m b t "
        "GraveAccent Semicolon Apostrophe Escape Minus Equal CapsLock i h").split()
BUTTONS = ["0", "1", "2"]
STEP_S = 1 / 30
RATE = 32_000  # sound, left and right in turn, s16le
WIDE, HIGH = 1024, 576
SYSTEM = {name.casefold() for name in ("LeftMeta", "RightMeta", "LeftWin", "RightWin", "LWin", "RWin", "Win", "Windows", "Meta", "Super", "Apps")}
SHORTCUTS = ((("LeftAlt", "RightAlt"), ("Tab", "Escape", "Space", "F4")), (("LeftControl", "RightControl"), ("Escape",)))
ENTRY = {"keys", "buttons", "dx", "dy", "scroll", "repeat"}
OPTIONAL = ("reasoning_kind", "reasoning_compacted", "usage")
USAGE = {"provider": str, "model": str, "calls": int, "input_tokens": int, "cached_input_tokens": int, "cache_write_input_tokens": int, "output_tokens": int,
         "reasoning_tokens": int, "image_inputs": int, "audio_seconds_in": (int, float), "usd_estimate": (int, float), "price_source": str,
         "model_wall_s": (int, float), "billing": str, "gpu_seconds": (int, float)}
ACT_ID = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")
MOST_BODY = 256 * 1024


class Refused(Exception):
    """What the server says no to: the HTTP status, the ``code`` of the error, and words."""

    def __init__(self, status: int, code: str, detail: str, **more: Any) -> None:
        super().__init__(f"{status} {code}: {detail}")
        self.status, self.code, self.detail, self.more = status, code, detail, more

    def body(self) -> dict[str, Any]:
        return {"detail": self.detail, "code": self.code, **self.more}


def session_rules(setting: str, *, bots: int = 99, fps: int = 30, refuse_escape: bool = True, **over: Any) -> dict[str, Any]:
    """``Rules`` of a session. ``over`` changes single values, as a server may: a client has to read them."""
    real = setting == "realtime"
    rules = {
        "wire_version": "aubg-wire/0.1", "release": "0.0.0.mock", "release_label": "MOCK, not AUBG", "track": "t1", "setting": setting, "map": "sanhok",
        "opponents": {"count": bots, "kind": "bot", "tag": "mock"} if real else f"{bots} bots", "client_language": "en", "action_space": "per-step-v1",
        "steps_per_act": [1, 300], "step_nominal_s": STEP_S, "max_dx_per_step": 512, "max_dy_per_step": 128,
        "keys": [key for key in KEYS if key != "Escape" or not refuse_escape], "buttons": BUTTONS, "decision_budget_s": 110.0, "max_misses_in_row": 15,
        "wall_cap_s": 3600 if real else 28800, "game_time_cap_s": 2400, "reasoning_max_bytes": 16384, "observation_max_wait_s": 120.0, "act_wait_s": 300.0,
        "optional_act_fields": ["reasoning", *OPTIONAL],
        "media": {"frame_width": WIDE, "frame_height": HIGH, "frame_format": "png", "step_frames": "all", "step_frame_format": "jpeg", "sheet_max_tiles": 16,
                  "sheet_tile": [256, 144], "audio_sample_rate": RATE, "audio_channels": 2, "audio_sample_format": "s16le"},
        "realtime": {"tick_ms": 33, "tick_hz": 30, "stream_fps": fps, "video_codec": "jpeg", "video_bitrate_kbps": 4500, "audio_codec": "pcm_s16le", "ping_interval_s": 5.0,
                     "idle_input": "release", "stream_path": "stream", "reconnect_grace_s": 60.0, "version": 9, "act_rule": "action_end"} if real else None,
    }
    return {**rules, **over}


def _whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _system(i: int, keys: Sequence[str]) -> None:
    if named := next((key for key in keys if key.casefold() in SYSTEM), None):
        raise Refused(422, "system_input", f"chunk[{i}]: {named!r} is a system key")
    for modifiers, others in SHORTCUTS:
        if any(key in keys for key in modifiers) and any(key in keys for key in others):
            raise Refused(422, "system_input", "a step holds a system shortcut such as LeftAlt+Tab; a second such act ends the game")


def _entry(i: int, entry: Any, rules: Mapping[str, Any]) -> int:
    """Checks one entry of a chunk and says how many steps it lasts."""
    if not isinstance(entry, Mapping):
        raise Refused(422, "bad_chunk", f"chunk[{i}] is not an object")
    if unknown := sorted(set(entry) - ENTRY):
        raise Refused(422, "unknown_field", f"chunk[{i}]: {unknown[0]!r} is no field of a step")
    keys, buttons, dx, dy, scroll, repeat = (entry.get(name, default) for name, default in (("keys", []), ("buttons", []), ("dx", 0), ("dy", 0), ("scroll", 0), ("repeat", 1)))
    if not (isinstance(keys, list) and isinstance(buttons, list) and all(isinstance(name, str) for name in [*keys, *buttons]) and all(map(_whole, (dx, dy, scroll, repeat)))):
        raise Refused(422, "bad_chunk", f"chunk[{i}]: a field is of the wrong type")
    if repeat < 1:
        raise Refused(422, "bad_chunk", f"chunk[{i}]: repeat is at least 1")
    _system(i, keys)
    for name in [*(key for key in keys if key not in rules["keys"]), *(button for button in buttons if button not in rules["buttons"])]:
        raise Refused(422, "unknown_key", f"chunk[{i}]: {name!r} is not in the rules")
    if len(set(keys)) < len(keys) or len(set(buttons)) < len(buttons):
        raise Refused(422, "duplicate_input", f"chunk[{i}]: a key or a button is named twice")
    if abs(dx) > rules["max_dx_per_step"] or abs(dy) > rules["max_dy_per_step"] or scroll not in (-1, 0, 1):
        raise Refused(422, "mouse_cap", f"chunk[{i}]: at most {rules['max_dx_per_step']} and {rules['max_dy_per_step']} counts a step, and one notch of the wheel")
    return repeat


def check_chunk(chunk: Any, rules: Mapping[str, Any]) -> int:
    """The steps an act lasts. It is refused as a whole and never clipped."""
    if not isinstance(chunk, list) or not 1 <= len(chunk) <= 200:
        raise Refused(422, "bad_chunk", "chunk has 1 to 200 entries")
    # A system key anywhere in the act counts, whatever else is wrong with it.
    for i, entry in enumerate(chunk):
        if isinstance(entry, Mapping) and isinstance(entry.get("keys"), list):
            _system(i, [key for key in entry["keys"] if isinstance(key, str)])
    steps = sum(_entry(i, entry, rules) for i, entry in enumerate(chunk))
    low, high = rules["steps_per_act"]
    if not low <= steps <= high:
        raise Refused(422, "steps_out_of_range", f"the act lasts {steps} steps; {low} to {high} are allowed")
    return steps


def check_words(message: Mapping[str, Any], rules: Mapping[str, Any], *, must: bool) -> None:
    """``reasoning`` and the optional fields. ``must``: on the stream an act without reasoning is refused; an empty one is not."""
    if "reasoning" not in message:
        if must:
            raise Refused(422, "bad_request", "an act on the stream must carry reasoning; it may be empty")
    elif not isinstance(message["reasoning"], str):
        raise Refused(400, "bad_request", "reasoning is a text")
    for name in ("reasoning", "reasoning_compacted"):
        if isinstance(text := message.get(name), str):
            try:
                size = len(text.encode("utf-8"))
            except UnicodeEncodeError as error:
                raise Refused(400, "bad_request", f"{name} holds half a character") from error
            if size > rules["reasoning_max_bytes"]:
                raise Refused(400, "reasoning_too_long", f"{name} is over {rules['reasoning_max_bytes']} bytes")
    for name in OPTIONAL:
        if message.get(name) is not None and name not in rules["optional_act_fields"]:
            raise Refused(422, "unknown_field", f"{name} is not announced by this session")
    if (kind := message.get("reasoning_kind")) is not None and kind not in ("raw", "summary", "self_report"):
        raise Refused(422, "bad_request", "reasoning_kind is raw, summary or self_report")
    if (usage := message.get("usage")) is not None:
        if not isinstance(usage, Mapping):
            raise Refused(422, "bad_request", "usage is an object")
        for name, value in usage.items():
            if name not in USAGE:
                raise Refused(422, "unknown_field", f"usage has no field {name!r}")
            if value is not None and (isinstance(value, bool) or not isinstance(value, USAGE[name])):
                raise Refused(422, "bad_request", f"usage.{name} is of the wrong type")


def check_act(body: Any, rules: Mapping[str, Any]) -> int:
    """The body of ``POST /act``. Says how many steps it lasts."""
    if not isinstance(body, Mapping):
        raise Refused(400, "bad_request", "the body is not a JSON object")
    if old := sorted(set(body) & {"keys", "buttons", "dx", "dy", "steps", "scroll"}):
        raise Refused(400, "old_act_form", f"{old[0]!r} belongs into an entry of chunk")
    if unknown := sorted(set(body) - {"obs_id", "reasoning", "chunk", *OPTIONAL}):
        raise Refused(422, "unknown_field", f"{unknown[0]!r} is no field of an act")
    if not isinstance(body.get("obs_id"), str) or not re.fullmatch(r"\d{1,12}", body["obs_id"]):
        raise Refused(422, "bad_obs_id", "obs_id is a text of 1 to 12 digits")
    check_words(body, rules, must=False)
    return check_chunk(body.get("chunk"), rules)


def steps_of(chunk: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Every step of a chunk by itself."""
    return [{**{name: value for name, value in entry.items() if name != "repeat"}, "repeat": 1} for entry in chunk for _ in range(entry.get("repeat", 1))]


def samples(steps: int, step: int = 0) -> int:
    """Samples of each ear in so many steps from ``step`` on: about 1,067 a step, exactly 32,000 a second."""
    return (step + steps) * RATE // 30 - step * RATE // 30
