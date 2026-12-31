"""The mock AUBG server and the adapter: one test for each rule of docs/api.md. Everything stays on this machine."""
from __future__ import annotations

import importlib
import json
import os
import sys
import threading
import time
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from benchloop.aubg import adapter, games, mock, rules, video, worlds, ws  # noqa: E402

OFFICIAL = Path(os.environ.get("AUBG_CLIENT", Path(__file__).resolve().parents[2] / "AUBG-main")) / "run" / "src" / "aubg"


def official(name: str):
    """A module of the official client. Its package would import httpx, which is not here, so the package itself is an empty one."""
    if not OFFICIAL.is_dir():
        raise unittest.SkipTest("the official client is not beside this repository")
    if "aubg" not in sys.modules:
        package = types.ModuleType("aubg")
        package.__path__ = [str(OFFICIAL)]
        sys.modules["aubg"] = package
    try:
        return importlib.import_module(f"aubg.{name}")
    except ModuleNotFoundError as error:
        raise unittest.SkipTest(f"the official client needs {error.name}") from error


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def paused(ends_after: int = 10**9, **over):
    world, clock = worlds.Made(ends_after), Clock()
    return world, clock, games.Paused(world, rules.session_rules("standard", **over), clock)


def running(ends_after: int = 10**9, ticks: int = 10):
    world = worlds.Made(ends_after)
    game = games.Running(world, rules.session_rules("realtime"), Clock())
    for _ in range(ticks):
        game.tick()
    return world, game


def body(game, chunk, **more) -> bytes:
    return json.dumps({"obs_id": game.obs_id, "reasoning": "r", "chunk": chunk, **more}).encode()


def act(name, seen, steps=10, **more):
    return {"type": "act", "act_id": name, "seen_tick": seen, "reasoning": "", "chunk": [{"keys": ["w"], "repeat": steps}], **more}


GOOD = [[{"keys": ["w", "LeftShift"], "dx": 512, "dy": -128, "repeat": 300}], [{}], [{"buttons": ["0", "1"]}], [{"scroll": 1}], [{"repeat": 1}] * 200, [{"keys": ["LeftAlt", "w"]}]]
BAD = [
    ("bad_chunk", []), ("bad_chunk", [{}] * 201), ("bad_chunk", [{"repeat": 0}]), ("bad_chunk", [{"dx": 1.5}]), ("bad_chunk", [{"dx": True}]), ("bad_chunk", [{"keys": "w"}]), ("bad_chunk", ["w"]),
    ("unknown_field", [{"hold": 1}]), ("steps_out_of_range", [{"repeat": 301}]), ("steps_out_of_range", [{"repeat": 200}, {"repeat": 101}]),
    ("unknown_key", [{"keys": ["W"]}]), ("unknown_key", [{"buttons": ["3"]}]), ("unknown_key", [{"keys": ["Escape"]}]), ("duplicate_input", [{"keys": ["w", "w"]}]), ("duplicate_input", [{"buttons": ["0", "0"]}]),
    ("mouse_cap", [{"dx": 513}]), ("mouse_cap", [{"dy": -129}]), ("mouse_cap", [{"scroll": 2}]),
    ("system_input", [{"keys": ["LeftAlt", "Tab"]}]), ("system_input", [{"keys": ["LeftControl", "Escape"]}]), ("system_input", [{"keys": ["LeftWin"]}]), ("system_input", [{"dx": 9999}, {"keys": ["LeftAlt", "Space"]}]),
]


class ActTest(unittest.TestCase):
    """What an act may hold."""

    def setUp(self) -> None:
        self.rules = rules.session_rules("standard")

    def test_good_chunks_pass_and_each_bad_one_is_refused_by_its_own_name(self) -> None:
        for chunk in GOOD:
            rules.check_chunk(chunk, self.rules)
        for code, chunk in BAD:
            with self.subTest(code=code, chunk=str(chunk)[:60]), self.assertRaises(rules.Refused) as caught:
                rules.check_chunk(chunk, self.rules)
            self.assertEqual(caught.exception.code, code)

    def test_limits_are_read_from_the_rules_of_the_session(self) -> None:
        tight = rules.session_rules("standard", max_dx_per_step=40, steps_per_act=[1, 5])
        for chunk in ([{"dx": 41}], [{"repeat": 6}]):
            with self.assertRaises(rules.Refused):
                rules.check_chunk(chunk, tight)

    def test_the_body_of_an_act(self) -> None:
        good = {"obs_id": "000001", "chunk": [{}]}
        rules.check_act(good, self.rules)
        cases = [("old_act_form", {**good, "keys": ["w"]}), ("unknown_field", {**good, "note": 1}), ("bad_obs_id", {**good, "obs_id": "x"}), ("bad_obs_id", {**good, "obs_id": 1}),
                 ("reasoning_too_long", {**good, "reasoning": "가" * 5462}), ("unknown_field", {**good, "usage": {"cost": 1}}), ("bad_request", {**good, "usage": {"calls": "1"}}), ("bad_request", []),
                 ("bad_request", {**good, "reasoning_kind": "guess"}), ("bad_request", {**good, "reasoning": "\ud800"})]
        for code, sent in cases:
            with self.subTest(code=code), self.assertRaises(rules.Refused) as caught:
                rules.check_act(sent, self.rules)
            self.assertEqual(caught.exception.code, code)
        rules.check_act({**good, "reasoning": "가" * 5461}, self.rules)  # 16383 bytes
        with self.assertRaises(rules.Refused):
            rules.check_act({**good, "usage": {"calls": 1}}, rules.session_rules("standard", optional_act_fields=[]))

    def test_a_second_of_sound_is_exactly_32000_samples(self) -> None:
        for step in (0, 1, 7, 29):
            self.assertEqual(rules.samples(30, step), 32_000)
            self.assertEqual(sum(rules.samples(1, step + i) for i in range(30)), 32_000)


class PausedTest(unittest.TestCase):
    """Synchronous: the game stands still until we answer."""

    def test_the_world_waits_and_an_act_plays_exactly_its_steps(self) -> None:
        world, clock, game = paused()
        clock.now = 100
        self.assertEqual(game.observation()["step"], 0)
        reply = game.act(body(game, [{"keys": ["w"], "repeat": 7}, {"repeat": 2}]))
        self.assertEqual((reply["step"], world.step, reply["done"]), (9, 9, False))
        self.assertEqual([held[0] for held in world.held], [("w",)] * 7 + [()] * 2)
        self.assertEqual(reply["decision_seconds_left"], 110)

    def test_the_same_bytes_get_the_same_reply_and_play_once(self) -> None:
        world, _, game = paused()
        raw = body(game, [{"repeat": 5}])
        self.assertEqual(game.act(raw), game.act(raw))
        self.assertEqual((world.step, game.acts), (5, 1))
        with self.assertRaises(rules.Refused) as caught:
            game.act(raw.replace(b'"r"', b'"s"'))
        self.assertEqual((caught.exception.code, world.step), ("obs_stale", 5))

    def test_a_missed_decision_plays_one_step_and_the_sixteenth_in_a_row_ends_the_game(self) -> None:
        world, clock, game = paused()
        late = body(game, [{"keys": ["w"]}])
        clock.now = 110.5
        with self.assertRaises(rules.Refused) as caught:
            game.act(late)
        self.assertEqual((caught.exception.code, world.step, world.held), ("obs_expired", 1, [((), (), 0)]))
        self.assertAlmostEqual(game.observation()["decision_seconds_left"], 109.5)
        clock.now = 110 * 15 + 1
        self.assertFalse(game.observation()["done"])
        self.assertEqual(game.misses, 15)
        clock.now = 110 * 16 + 1
        self.assertEqual(game.observation()["reason"], "agent_timeout")
        self.assertEqual(world.step, 15)

    def test_an_act_in_time_begins_the_count_of_misses_again(self) -> None:
        _, clock, game = paused()
        clock.now = 110 * 14 + 1
        game.observation()
        game.act(body(game, [{}]))
        clock.now += 110 * 15 + 1
        self.assertFalse(game.observation()["done"])

    def test_the_second_system_key_ends_the_game_without_an_outcome(self) -> None:
        world, _, game = paused()
        # The same bytes again after a lost answer are not a second one; any other act is.
        for state, keys in (("playing", ["LeftAlt", "Tab"]), ("playing", ["LeftAlt", "Tab"]), ("done", ["LeftWin"])):
            with self.assertRaises(rules.Refused) as caught:
                game.act(body(game, [{"keys": keys}]))
            self.assertEqual((caught.exception.code, game.state), ("system_input", state))
        self.assertEqual((game.reason, game.outcome(), world.step), ("security_violation", None, 0))

    def test_ends(self) -> None:
        _, _, game = paused(ends_after=4)
        reply = game.act(body(game, [{"repeat": 9}]))
        self.assertEqual((reply["done"], reply["reason"], reply["obs_id"]), (True, "died", None))
        self.assertEqual(game.outcome()["points"], 3)
        _, clock, game = paused(decision_budget_s=1e9)
        clock.now = 28_800
        self.assertEqual(game.observation()["reason"], "wall_cap")
        _, _, game = paused(game_time_cap_s=0.2)
        self.assertEqual(game.act(body(game, [{"repeat": 9}]))["reason"], "game_time_cap")
        game = paused()[2]
        game.end("participant_end")
        self.assertEqual((game.outcome()["points"], game.outcome()["survival_censored"]), (None, True))


class RunningTest(unittest.TestCase):
    """Asynchronous: the game never waits."""

    def test_an_act_plays_from_the_tick_after_it_came_and_leaves_an_empty_tick_behind(self) -> None:
        world, game = running()
        answer = game.act(act("a", 8))
        self.assertEqual([answer[k] for k in ("type", "received_tick", "applied_tick", "end_tick")], ["act_ack", 10, 11, 21])
        self.assertAlmostEqual(answer["delay_ms"], 100)
        for _ in range(11):
            game.tick()
        self.assertEqual([bool(held[0]) for held in world.held], [False] * 10 + [True] * 10 + [False])
        self.assertEqual(game.act(act("b", 21))["applied_tick"], 22)

    def test_an_act_before_the_last_has_ended_or_on_an_older_picture_is_refused_with_the_tick_to_wait_for(self) -> None:
        world, game = running()
        game.act(act("a", 10))
        game.tick()
        early = game.act(act("b", 11))
        self.assertEqual((early["type"], early["code"], early["end_tick"]), ("act_refused", "act_in_flight", 21))
        for _ in range(12):
            game.tick()
        self.assertEqual(game.act(act("c", 20))["code"], "act_in_flight")  # late enough, but decided on an old picture
        self.assertEqual(game.act(act("d", 21))["type"], "act_ack")
        self.assertEqual(sum(bool(held[0]) for held in world.held), 10)

    def test_what_comes_too_late_to_the_game_is_skipped_and_the_end_stays(self) -> None:
        world, game = running()
        game.on_the_way = 4
        answer = game.act({**act("a", 10), "chunk": [{"dx": n + 1} for n in range(10)]})
        self.assertEqual((answer["applied_tick"], answer["end_tick"]), (11, 21))
        for _ in range(11):
            game.tick()
        self.assertEqual([held[2] for held in world.held[10:]], [0, 0, 0, 0, 5, 6, 7, 8, 9, 10, 0])
        self.assertEqual(game.act(act("b", 21))["type"], "act_ack")

    def test_the_same_act_id_is_answered_again_and_not_played_again(self) -> None:
        _, game = running()
        first = game.act(act("a", 10))
        game.tick()
        self.assertEqual(game.act(act("a", 10)), first)
        self.assertEqual(game.acts, 1)

    def test_what_a_stream_refuses(self) -> None:
        _, game = running()
        silent = act("a", 10)
        del silent["reasoning"]
        for code, message in (("bad_request", silent), ("bad_request", act("a", 11)), ("bad_request", act("a b", 10)), ("bad_request", act("a" * 65, 10)), ("steps_out_of_range", act("a", 10, 301)),
                              ("unknown_field", act("a", 10, obs_id="1"))):
            with self.subTest(code=code):
                self.assertEqual(game.act(message)["code"], code)
        self.assertEqual(game.acts, 0)

    def test_one_act_a_tick_and_the_second_system_key_ends_it(self) -> None:
        _, game = running()
        game.act(act("a", 10, 1))
        self.assertEqual(game.act(act("b", 10, 1))["code"], "rate_limited")
        for name in ("c", "d"):
            game.tick()
            game.act({**act(name, game.at), "chunk": [{"keys": ["LeftAlt", "F4"]}]})
        self.assertEqual(game.reason, "security_violation")

    def test_the_picture_of_the_end_tick_is_the_first_with_the_whole_act_in_it(self) -> None:
        _, game = running()
        end = game.act(act("a", 10))["end_tick"]
        while True:
            tick, picture, _ = game.tick()
            if tick == end:
                break
        self.assertEqual(worlds.step_shown(picture), end - 1)  # steps 11 to 20 are played


class OfficialClientTest(unittest.TestCase):
    """The official client's own code on what is written here. Skipped where that client is not on the machine."""

    def test_its_check_of_an_act_agrees_on_every_chunk(self) -> None:
        its, models = official("act"), official("wire.models")
        found = models.Rules.model_validate(rules.session_rules("standard"))

        listed = models.Rules.model_validate(rules.session_rules("standard", refuse_escape=False))

        def check(chunk) -> None:
            # Of LeftControl+Escape its client names the key first when the session does not list Escape. The mock counts it as the shortcut it is.
            by = listed if any(isinstance(e, dict) and "LeftControl" in e.get("keys", ()) for e in chunk) else found
            its.prepare_act(models.ActRequest.model_validate({"obs_id": "000001", "reasoning": "", "chunk": chunk}), by, split_mouse=False)
        for chunk in GOOD:
            check(chunk)
        named = 0
        for code, chunk in BAD:
            # A wrong shape is refused by its model before a code is given to it; everything else has to bear the same code.
            with self.subTest(code=code, chunk=str(chunk)[:60]), self.assertRaises(ValueError) as caught:
                check(chunk)
            if isinstance(caught.exception, its.ActValidationError):
                # With two faults in one act the mock names the system key, wherever it stands: a server that counts them would.
                self.assertIn(caught.exception.code, ("mouse_cap", code) if len(chunk) == 2 and code == "system_input" else (code,), str(chunk)[:80])
                named += 1
        self.assertGreaterEqual(named, 12)

    def test_every_answer_reads_as_its_models_say(self) -> None:
        models, stream = official("wire.models"), official("wire.stream")
        with mock.MockServer(worlds.Made) as server:
            api = adapter.Api(server.base_url, server.key)
            models.Me.model_validate(api.call("GET", "/me"))
            session = api.start("standard", "m", "h", "1")
            seen = api.call("GET", f"/sessions/{session}/observation?wait=5")
            models.Observation.model_validate(seen)
            view = models.SessionView.model_validate(api.call("GET", f"/sessions/{session}"))
            self.assertEqual(view.state, "playing")
            reply = api.call("POST", f"/sessions/{session}/act", json.dumps({"obs_id": seen["obs_id"], "chunk": [{"repeat": 9}]}).encode())
            self.assertIsNotNone(models.ActReply.model_validate(reply).next_observation())
            layout = models.AudioLayout.model_validate(json.loads(api.file(reply["audio_layout"])))
            self.assertEqual(len(layout.steps), 9)
            models.EndReply.model_validate(api.call("POST", f"/sessions/{session}/end", b"{}"))
            models.Result.model_validate(api.call("GET", f"/sessions/{session}/result"))
            with self.assertRaises(adapter.Problem) as caught:
                api.call("GET", "/sessions/none")
            models.ErrorBody.model_validate(caught.exception.body)

    def test_every_word_on_the_stream_reads_as_its_models_say_both_ways(self) -> None:
        stream, said, heard = official("wire.stream"), [], []
        send = ws.Socket.text

        def listen(socket, message):
            (said if socket.client else heard).append(json.loads(message))
            send(socket, message)
        ws.Socket.text = listen
        try:
            with mock.MockServer(lambda: worlds.Made(170)) as server:
                play(server, "realtime", Walker(), adapter.Running)
        finally:
            ws.Socket.text = send
        for message in heard:
            stream.parse_server_message(message)
        for message in said:
            stream.parse_client_message(message)
        self.assertLessEqual({"hello", "ping", "act_ack", "ended", "stats"}, {message["type"] for message in heard})
        self.assertLessEqual({"act", "pong"}, {message["type"] for message in said})
        self.assertEqual(stream.unpack_media(b"\x01\x00\x00\x00\x07x"), (1, 7, b"x"))
        _, waiting = running()
        waiting.act(act("a", 10))
        stream.parse_server_message(waiting.act(act("b", 10)))


class Walker:
    """A player that reads the step off each picture and walks ten steps."""

    def __init__(self, chunk=None, takes_s: float = 0.0) -> None:
        self.chunk, self.takes_s, self.seen, self.gone, self.sound = chunk or [{"keys": ["w"], "repeat": 10}], takes_s, [], [], []
        self.steps = []

    def answer(self, rgb, sound, gone, step):
        self.steps.append(step)
        self.seen.append(worlds.step_shown(rgb)), self.gone.append(gone), self.sound.append(sound)
        time.sleep(self.takes_s)
        return self.chunk, "walks"


def play(server, setting, player, kind, **more):
    api = adapter.Api(server.base_url, server.key, sleep=lambda s: time.sleep(min(s, 0.02)))
    rows = []
    game = kind(api, player, rows.append)
    session = api.start(setting, "m", "h", "1")
    return game, rows, game.play(session, **more), server.sessions[session]


class SynchronousAdapterTest(unittest.TestCase):
    def test_a_whole_game_with_every_frame_answered_once(self) -> None:
        with mock.MockServer(lambda: worlds.Made(95), queue_s=0.05) as server:
            player = Walker()
            game, rows, result, session = play(server, "standard", player, adapter.Paused)
        self.assertEqual((result["reason"], result["official"], player.seen), ("died", False, list(range(0, 95, 10))))
        self.assertEqual(player.gone, [0] + [10] * 9)
        self.assertEqual([len(s) // 4 for s in player.sound[1:4]], [rules.samples(10, step) for step in (0, 10, 20)])
        self.assertEqual((len(rows), game.guarded, session.game.acts), (10, 0, 10))

    def test_an_answer_lost_on_the_way_and_a_server_that_is_not_ready_cost_nothing(self) -> None:
        with mock.MockServer(lambda: worlds.Made(45)) as server:
            server.faults = [["/act", 0, 1], ["/act", 503, 2], ["/observation", 500, 1], ["/files/", 502, 7], ["/act", 200, 1], ["/observation", 503, 7]]
            player = Walker()
            _, _, result, session = play(server, "standard", player, adapter.Paused)
        self.assertEqual((player.seen, session.game.acts, result["reason"]), ([0, 10, 20, 30, 40], 5, "died"))

    def test_an_act_that_lasts_is_asked_for_again_with_the_same_bytes(self) -> None:
        with mock.MockServer(lambda: worlds.Made(15), rules_over={"standard": {"act_wait_s": 0.05}}) as server:
            server.act_takes_s = 0.2
            _, _, _, session = play(server, "standard", Walker(), adapter.Paused)
            self.assertIn(202, [status for _, path, status in server.calls if path.endswith("/act")])
        self.assertEqual((session.game.acts, session.game.world.step), (2, 15))

    def test_what_would_be_refused_never_leaves_the_adapter(self) -> None:
        with mock.MockServer(lambda: worlds.Made(3)) as server:
            game, rows, _, session = play(server, "standard", Walker([{"keys": ["LeftAlt", "Tab"]}]), adapter.Paused)
        self.assertEqual((game.guarded, session.game.system_inputs, rows[0]["why"]), (3, 0, "held back: system_input"))

    def test_another_base_path_and_a_result_that_is_confirmed_later(self) -> None:
        with mock.MockServer(lambda: worlds.Made(25), base="/api/bench/v0") as server:
            server.unconfirmed = 2
            _, _, result, session = play(server, "standard", Walker(), adapter.Paused)
        self.assertEqual((session.game.acts, result["outcome"]["available"]), (3, True))

    def test_a_game_under_way_is_not_joined_with_all_its_silence(self) -> None:
        with mock.MockServer(lambda: worlds.Made(1200)) as server:
            api = adapter.Api(server.base_url, server.key)
            session, player = api.start("standard", "m", "h", "1"), Walker()
            for _ in range(3):
                seen = api.call("GET", f"/sessions/{session}/observation?wait=5")
                api.call("POST", f"/sessions/{session}/act", json.dumps({"obs_id": seen["obs_id"], "chunk": [{"repeat": 300}]}).encode())
            adapter.Paused(api, player).play(session, most_acts=2)
        self.assertEqual((player.steps, player.gone), ([900, 910], [0, 10]))

    def test_while_an_act_plays_there_is_no_picture_to_see(self) -> None:
        with mock.MockServer(worlds.Made) as server:
            api = adapter.Api(server.base_url, server.key)
            session = api.start("standard", "m", "h", "1")
            seen = api.call("GET", f"/sessions/{session}/observation?wait=5")
            server.act_takes_s = 0.4
            raw = json.dumps({"obs_id": seen["obs_id"], "chunk": [{}]}).encode()
            thread = threading.Thread(target=api.call, args=("POST", f"/sessions/{session}/act", raw))
            thread.start()
            time.sleep(0.15)
            self.assertEqual(api.once("GET", f"/v0/sessions/{session}/observation?wait=0", None, 5)[0], 503)
            thread.join()

    def test_a_firewall_that_dislikes_its_words_gets_the_act_without_them(self) -> None:
        with mock.MockServer(lambda: worlds.Made(15)) as server:
            server.firewall = "walks"
            _, _, result, session = play(server, "standard", Walker(), adapter.Paused)
        self.assertEqual((session.game.acts, result["reason"]), (2, "died"))

    def test_it_never_calls_faster_than_allowed(self) -> None:
        self.assertLessEqual(adapter.BURST + 300 * adapter.A_SECOND, 3000)
        api = adapter.Api("http://127.0.0.1:9/v0", "k")
        api.held = 2.0
        begun = time.monotonic()
        for _ in range(5):
            api.pace()
        self.assertGreater(time.monotonic() - begun, 2 / adapter.A_SECOND)
        with mock.MockServer(worlds.Made) as server:
            server.recent.extend([time.monotonic()] * 3000)
            slept = []
            with self.assertRaises(adapter.Problem) as caught:
                adapter.Api(server.base_url, server.key, slept.append).call("GET", "/me", tries=2)
            self.assertEqual((caught.exception.status, caught.exception.code, slept), (403, None, [adapter.WALL_S]))

    def test_it_goes_on_in_the_game_that_is_open(self) -> None:
        with mock.MockServer(worlds.Made) as server:
            api = adapter.Api(server.base_url, server.key)
            first = api.start("standard", "m", "h", "1")
            self.assertEqual(api.start("standard", "m", "h", "1"), first)
            self.assertEqual(server.games_left, 9)


class AsynchronousAdapterTest(unittest.TestCase):
    def test_a_whole_game_where_no_act_is_refused(self) -> None:
        with mock.MockServer(lambda: worlds.Made(120)) as server:
            game, rows, result, session = play(server, "realtime", Walker(takes_s=0.05), adapter.Running)
        self.assertEqual(result["reason"], "died")
        self.assertGreaterEqual(session.game.acts, 5)
        # On a busy machine the match is over before the last act is answered; every one before it was taken.
        self.assertIn((rows[-1]["answer"] or {"type": "act_ack"})["type"], {"act_ack"})
        self.assertEqual({row["answer"]["type"] for row in rows[:-1]}, {"act_ack"})
        # Each is decided on a picture that shows the whole act before it.
        for before, after in zip(rows, rows[1:]):
            self.assertGreaterEqual(after["tick"], before["answer"]["end_tick"])

    def test_it_sees_the_newest_picture_and_all_the_sound(self) -> None:
        with mock.MockServer(lambda: worlds.Made(150)) as server:
            player = Walker(takes_s=0.2)
            _, rows, _, _ = play(server, "realtime", player, adapter.Running)
        first = rows[0]["tick"] - player.gone[0]
        self.assertEqual([row["tick"] - 1 for row in rows], player.seen[:len(rows)])
        self.assertEqual(sum(player.gone[:len(rows)]), rows[-1]["tick"] - first)
        heard = [int.from_bytes(sound[-2:], "little") for sound in player.sound[1:]]
        self.assertEqual(heard, [seen - 1 for seen in player.seen[1:]])  # the last sound belongs to the step before the picture

    def test_it_connects_again_and_the_match_went_on(self) -> None:
        with mock.MockServer(lambda: worlds.Made(150)) as server:
            def cut() -> None:
                time.sleep(1.5)
                for session in server.sessions.values():
                    for stream in list(session.streams):
                        stream.socket.drop()
            threading.Thread(target=cut, daemon=True).start()
            game, rows, result, _ = play(server, "realtime", Walker(), adapter.Running)
        self.assertEqual((result["reason"], game.lost >= 1), ("died", True))
        self.assertGreater(rows[-1]["tick"], 100)

    def test_too_many_late_decisions_end_it_as_a_timeout(self) -> None:
        with mock.MockServer(worlds.Made, rules_over={"realtime": {"decision_budget_s": 0.01, "max_misses_in_row": 2}}) as server:
            _, rows, result, _ = play(server, "realtime", Walker(takes_s=0.03), adapter.Running)
        self.assertEqual((result["reason"], rows), ("agent_timeout", []))

    def test_a_silent_line_is_a_lost_one(self) -> None:
        real = {**rules.session_rules("realtime")["realtime"], "ping_interval_s": 0.1}  # three pings of silence, one second at least
        with mock.MockServer(lambda: worlds.Made(150), rules_over={"realtime": {"realtime": real}}) as server:
            threading.Timer(1.0, lambda: [setattr(stream, "mute", True) for session in server.sessions.values() for stream in session.streams]).start()
            game, rows, result, _ = play(server, "realtime", Walker(), adapter.Running)
        self.assertEqual((result["reason"], game.lost), ("died", 1))
        self.assertGreater(rows[-1]["tick"], 100)

    def test_messages_it_does_not_know_are_left_out(self) -> None:
        with mock.MockServer(lambda: worlds.Made(60)) as server:
            def babble() -> None:
                for session in server.sessions.values():
                    for stream in session.streams:
                        for words in ('{"note": 1}', "[]", "{", "7", '{"type": "ping"}', '{"type": "news"}'):
                            stream.put(words)
                        stream.put(b"")
            threading.Timer(0.5, babble).start()
            game, rows, result, _ = play(server, "realtime", Walker(), adapter.Running)
        self.assertEqual((result["reason"], game.lost, game.unread), ("died", 0, 6))
        self.assertGreater(len(rows), 2)

    def test_streams_that_close_at_once_are_opened_again_with_growing_pauses(self) -> None:
        with mock.MockServer(lambda: worlds.Made(150)) as server:
            server.closes = [(1012, "restart"), (1013, "later"), (4409, "not_playing")]
            begun = time.monotonic()
            _, rows, result, _ = play(server, "realtime", Walker(), adapter.Running)
        self.assertEqual(result["reason"], "died")
        self.assertGreater(rows[0]["tick"], 60)  # 0.5 + 1 + 2 s
        self.assertGreater(time.monotonic() - begun, 3.5)

    def test_a_no_of_the_network_in_front_is_waited_out_and_a_no_of_the_server_is_said(self) -> None:
        with mock.MockServer(lambda: worlds.Made(60)) as server:
            server.faults = [["/stream", 403, 1]]
            adapter.Running.wall_s, was = 0.05, adapter.Running.wall_s
            try:
                _, rows, result, _ = play(server, "realtime", Walker(), adapter.Running)
            finally:
                adapter.Running.wall_s = was
        self.assertEqual((result["reason"], len(rows) > 1), ("died", True))
        with mock.MockServer(worlds.Made) as server, self.assertRaises(ws.Closed) as caught:
            server.closes = [(4401, "key_revoked")]
            play(server, "realtime", Walker(), adapter.Running)
        self.assertEqual(caught.exception.reason, "key_revoked")

    def test_the_end_goes_by_a_call_when_the_stream_is_away(self) -> None:
        class Cuts(Walker):
            def answer(self, *seen):
                if len(self.seen) == 2:
                    for session in server.sessions.values():
                        server.closes = [(1012, "")] * 50
                        for stream in list(session.streams):
                            stream.socket.drop()
                    time.sleep(0.1)
                return super().answer(*seen)
        with mock.MockServer(worlds.Made) as server:
            game, rows, result, _ = play(server, "realtime", Cuts(), adapter.Running, most_acts=3)
            self.assertIn(200, [status for _, path, status in server.calls if path.endswith("/end")])
        self.assertEqual((result["reason"], rows[-1]["answer"]), ("participant_end", None))

    def test_a_player_that_fails_leaves_no_stream_open(self) -> None:
        class Fails(Walker):
            def answer(self, *seen):
                raise RuntimeError("no eyes")
        with mock.MockServer(worlds.Made) as server:
            with self.assertRaises(RuntimeError):
                play(server, "realtime", Fails(), adapter.Running)
            time.sleep(0.2)
            self.assertEqual([session.streams for session in server.sessions.values()], [[]])

    def test_who_joins_a_game_under_way_does_not_hear_all_that_was(self) -> None:
        with mock.MockServer(lambda: worlds.Made(90)) as server:
            api = adapter.Api(server.base_url, server.key)
            session = api.start("realtime", "m", "h", "1")
            time.sleep(1.5)
            player = Walker()
            adapter.Running(api, player).play(session)
        self.assertLess(player.gone[0], 10)
        self.assertGreater(player.steps[0], 40)

    def test_a_codec_it_cannot_read_is_said_before_the_stream_is_opened(self) -> None:
        coded = {**rules.session_rules("realtime")["realtime"], "video_codec": "av1"}
        with mock.MockServer(worlds.Made, rules_over={"realtime": {"realtime": coded}}) as server:
            with self.assertRaises(NotImplementedError):
                play(server, "realtime", Walker(), adapter.Running)
            self.assertFalse(any(session.game.shown for session in server.sessions.values()))


@unittest.skipUnless(video.can_read(), "the package av is not on this machine")
class VideoTest(unittest.TestCase):
    """H.264 as the public document describes the stream."""

    @staticmethod
    def pictures(count: int) -> list[bytes]:
        world, out = worlds.Made(), []
        for _ in range(count):
            out.append(world.picture())
            world.play([{}])
        return out

    def test_the_stream_is_as_described_and_every_picture_comes_back_at_once(self) -> None:
        encoder, decoder = video.Encoder(30), video.Decoder(30)
        stream = [encoder.feed(picture) for picture in self.pictures(65)]
        self.assertEqual([n for n, unit in enumerate(stream) if video.is_key(unit)], [0, 30, 60])
        self.assertEqual(set(video.units(stream[1])), {1})
        for n, unit in enumerate(stream):
            self.assertEqual(worlds.step_shown(video.rgb(decoder.feed(unit, n))), n)
        self.assertEqual((decoder.waited, decoder.faults), (0, 0))

    def test_colours_come_back_though_the_stream_does_not_name_them(self) -> None:
        for colour in ((255, 0, 0), (0, 255, 0), (0, 0, 255), (16, 16, 16), (235, 235, 235), (200, 120, 40)):
            back = video.rgb(video.Decoder(30).feed(video.Encoder(30).feed(bytes(colour) * (1024 * 576)), 0))
            middle = back[(288 * 1024 + 512) * 3:][:3]
            self.assertLess(max(abs(a - b) for a, b in zip(colour, middle)), 6, f"{colour} came back as {tuple(middle)}")

    def test_it_begins_at_a_key_frame_and_never_goes_on_over_a_gap_or_a_fault(self) -> None:
        encoder = video.Encoder(30)
        stream = [encoder.feed(picture) for picture in self.pictures(95)]
        late = video.Decoder(30)
        self.assertEqual([n for n in range(10, 40) if late.feed(stream[n], n) is not None], list(range(30, 40)))
        gap = video.Decoder(30)
        said = [n for n in range(95) if not 12 <= n < 20 and gap.feed(stream[n], n) is not None]
        self.assertEqual(said, [*range(12), *range(30, 95)])
        broken = video.Decoder(30)
        said = [n for n in range(65) if (frame := broken.feed(stream[n] if n != 40 else b"\0\0\0\1\x65" + b"\xff" * 40, n)) is not None and worlds.step_shown(video.rgb(frame)) == n]
        self.assertTrue(set(range(40)) <= set(said) and set(range(60, 65)) <= set(said))
        wrong = [n for n in range(41, 60) if n not in said]
        self.assertGreaterEqual(broken.faults + broken.waited + len(said), 60, wrong)

    def test_a_whole_game_over_h264_sees_the_right_step(self) -> None:
        with mock.MockServer(lambda: worlds.Made(150), codec="h264") as server:
            player = Walker(takes_s=0.05)
            game, rows, result, _ = play(server, "realtime", player, adapter.Running)
        self.assertEqual((result["reason"], {row["answer"]["type"] for row in rows}, game.unread), ("died", {"act_ack"}, 0))
        self.assertEqual([row["tick"] - 1 for row in rows], player.seen[:len(rows)])

    def test_after_a_lost_line_and_after_left_out_pictures_it_waits_for_a_key_frame(self) -> None:
        with mock.MockServer(lambda: worlds.Made(210), codec="h264") as server:
            server.left_out = set(range(100, 108))
            threading.Timer(1.5, lambda: [stream.socket.drop() for session in server.sessions.values() for stream in list(session.streams)]).start()
            player = Walker()
            game, rows, result, _ = play(server, "realtime", player, adapter.Running)
        self.assertEqual((result["reason"], game.lost), ("died", 1))
        self.assertEqual([row["tick"] - 1 for row in rows], player.seen[:len(rows)])  # not one picture that was put together wrongly
        self.assertGreater(game.decoder.waited, 5)
        self.assertGreater(rows[-1]["tick"], 180)

    def test_the_official_decoder_sees_the_same(self) -> None:
        theirs = official("video").VideoDecoder()
        ours, encoder = video.Decoder(30), video.Encoder(30)
        for n, picture in enumerate(self.pictures(35)):
            unit = encoder.feed(picture)
            tick, jpeg = theirs.decode(unit, "h264", n)
            self.assertEqual((tick, worlds.step_shown(adapter.rgb_of(jpeg))), (n, worlds.step_shown(video.rgb(ours.feed(unit, n)))))


class ServerTest(unittest.TestCase):
    def code(self, call) -> str:
        with self.assertRaises(adapter.Problem) as caught:
            call()
        return caught.exception.code

    def test_keys_starts_and_settings(self) -> None:
        with mock.MockServer(worlds.Made, settings=("standard",), games=1) as server:
            api = adapter.Api(server.base_url, server.key)
            self.assertEqual(self.code(lambda: adapter.Api(server.base_url, "other").call("GET", "/me")), "key_invalid")
            asked = {"label": "x", "client_token": "12345678", "agent": {"model": "m", "harness": "h"}}
            start = lambda **over: api.call("POST", "/sessions", json.dumps({**asked, **over}).encode())  # noqa: E731
            self.assertEqual(self.code(lambda: start(agent={"model": "m"})), "bad_request")
            self.assertEqual(self.code(lambda: start(note=1)), "unknown_field")
            self.assertEqual(self.code(lambda: start(setting="realtime")), "setting_not_permitted")
            self.assertEqual(self.code(lambda: start(region="virginia")), "region_not_allowed")
            first = start()["session_id"]
            self.assertEqual(start()["session_id"], first)
            self.assertEqual(self.code(lambda: start(client_token="87654321")), "session_open")
            self.assertEqual(self.code(lambda: api.call("GET", f"/sessions/{first}/result")), "not_done")
            self.assertEqual(self.code(lambda: api.call("POST", f"/sessions/{first}/end", b'{"reason": "agent_timeout"}')), "setting_not_permitted")
            api.call("POST", f"/sessions/{first}/end", b"{}")
            self.assertEqual(self.code(lambda: start(client_token="87654321")), "quota_exhausted")
            self.assertEqual(self.code(lambda: api.call("POST", "/sessions", b"x" * 300_000, tries=1)), "too_large")

    def test_a_game_that_runs_is_not_played_over_http_and_the_key_dies_of_a_second_system_key(self) -> None:
        with mock.MockServer(worlds.Made) as server:
            api = adapter.Api(server.base_url, server.key)
            running_one = api.start("realtime", "m", "h", "1")
            self.assertEqual(self.code(lambda: api.call("GET", f"/sessions/{running_one}/observation?wait=0")), "wrong_setting")
            api.call("POST", f"/sessions/{running_one}/end", b"{}")
            session = api.start("standard", "m", "h", "1")
            seen = api.call("GET", f"/sessions/{session}/observation?wait=5")
            for key in ("LeftWin", "RightWin"):
                raw = json.dumps({"obs_id": seen["obs_id"], "chunk": [{"keys": [key]}]}).encode()
                self.assertEqual(self.code(lambda: api.call("POST", f"/sessions/{session}/act", raw)), "system_input")
            self.assertEqual(self.code(lambda: api.call("GET", "/me")), "key_revoked")

    def test_only_the_newest_ten_acts_keep_their_single_frames(self) -> None:
        with mock.MockServer(worlds.Made) as server:
            api, urls = adapter.Api(server.base_url, server.key), []
            session = api.start("standard", "m", "h", "1")
            server.sessions[session].rules["media"]["step_frames"] = "all"
            seen = api.call("GET", f"/sessions/{session}/observation?wait=5")
            server.sessions[session].game.every = True
            for _ in range(12):
                seen = api.call("POST", f"/sessions/{session}/act", json.dumps({"obs_id": seen["obs_id"], "chunk": [{"repeat": 2}]}).encode())
                urls.append(seen["act_frames"]["frames"][0]["url"])
            self.assertEqual(self.code(lambda: api.file(urls[0])), "not_found")
            self.assertTrue(api.file(urls[-1]))

    def test_it_listens_only_on_this_machine(self) -> None:
        with mock.MockServer(worlds.Made) as server:
            self.assertEqual(server.http.server_address[0], "127.0.0.1")


class OnlyHereTest(unittest.TestCase):
    """No official game is played: the adapter has no way to another machine."""

    def test_every_other_address_is_refused_before_a_socket_is_opened(self) -> None:
        for url in ("https://api.aubg.krafton.ai/v0", "http://example.com/v0", "https://127.0.0.1/v0", "http://127.0.0.1.example.com/v0", "http://127.0.0.1@example.com/v0"):
            with self.subTest(url=url), self.assertRaises(adapter.NotThisMachine):
                adapter.Api(url, "k")

    def test_a_file_on_another_host_does_not_get_the_key(self) -> None:
        api = adapter.Api("http://127.0.0.1:9/v0", "k")
        for address in ("http://example.com/v0/x", "//example.com/x", "http://127.0.0.1:10/v0/x"):
            with self.subTest(address=address), self.assertRaises(adapter.NotThisMachine):
                api.file(address)


class WebSocketTest(unittest.TestCase):
    def test_the_example_of_the_standard_and_sizes_at_the_borders(self) -> None:
        import socket
        self.assertEqual(ws.accept_of("dGhlIHNhbXBsZSBub25jZQ=="), "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=")
        left, right = socket.socketpair()
        client, server = ws.Socket(left, client=True), ws.Socket(right, client=False)
        for size in (0, 1, 125, 126, 65535, 65536, 200_001):
            data = os.urandom(size)
            for a, b in ((client, server), (server, client)):
                sender = threading.Thread(target=a.send, args=(ws.BINARY, data))
                sender.start()
                self.assertEqual(b.receive(), (ws.BINARY, data))
                sender.join()
        client.close(4000, "ended")
        with self.assertRaises(ws.Closed) as caught:
            server.receive()
        self.assertEqual((caught.exception.code, caught.exception.reason), (4000, "ended"))
        left.close(), right.close()


if __name__ == "__main__":
    unittest.main()
