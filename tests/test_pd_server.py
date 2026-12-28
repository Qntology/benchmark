import hashlib
import json
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import pd_server  # noqa: E402

CHECKOUT = ROOT.parent / "premium-discount"
MODULES = CHECKOUT / "scripts" / "workers-diff" / "node_modules"
READY = (MODULES / "miniflare").is_dir() and all((CHECKOUT / "workers" / name / "build" / "index_bg.wasm").is_file() for name in ("www", "cron"))


def send(server, path, body, person=1):
    request = urllib.request.Request(server.url(person) + path, data=json.dumps(body).encode(), headers={"content-type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=20) as reply:
        return json.loads(reply.read())


def text(number, said):
    return {"request_id": f"test-request-{number:08d}", "cc": "a.example", "text": said, "text_hash": hashlib.sha256(said.encode()).hexdigest(), "vector": [float(i == number % 768) for i in range(768)]}


@unittest.skipUnless(READY, "premium-discount's built workers and miniflare are not next to this repository")
class ProjectServerTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        self.server = self.enterContext(pd_server.Server(CHECKOUT, CHECKOUT, MODULES, self.folder))

    def test_a_text_is_stored_once_by_the_job_and_a_rude_one_is_not(self):
        self.server.rude(["unkind"])
        first = send(self.server, "/evaluations", text(1, "quiet"))
        self.assertEqual((first["status"], send(self.server, "/evaluations", text(1, "quiet"))["id"]), ("pending", first["id"]))
        send(self.server, "/evaluations", text(2, "unkind"), person=2)
        self.assertEqual([row["id"] for row in self.server.has()], [None, None])
        self.server.wait(pd_server.MINUTE)
        self.assertEqual([(row["text"], row["id"], row["times"]) for row in self.server.has()], [("quiet", first["id"], 2), ("unkind", None, 1)])
        found = send(self.server, "/evaluations/search", {"vector": text(1, "")["vector"], "topK": 5}, person=2)["matches"]
        self.assertEqual([match["id"] for match in found], [first["id"]], "somebody else finds it, and the rude one is not there")

    def test_the_server_limits_one_person_until_a_minute_has_passed(self):
        self.server.wait(0)
        self.server.wait(pd_server.MINUTE - self.server.now % pd_server.MINUTE)  # the server counts by the minute of the clock; begun late in one, the texts fell into two (2026-12-28)
        for number in range(20):
            send(self.server, "/evaluations", text(number, f"text {number}"))
        with self.assertRaises(urllib.error.HTTPError) as error:
            send(self.server, "/evaluations", text(20, "text 20"))
        self.assertEqual(error.exception.code, 429)
        error.exception.close()
        send(self.server, "/evaluations", text(21, "text 21"), person=2)
        self.server.wait(pd_server.MINUTE + 1000)
        send(self.server, "/evaluations", text(20, "text 20"))

    def test_the_job_gives_verdicts_that_a_search_can_ask_for(self):
        ids = []
        for number in range(12):  # a place has a baseline from ten evaluations on
            ids.append(send(self.server, "/evaluations", text(number, f"text {number}"), person=1 + number // 6)["id"])
        self.server.leap(pd_server.MINUTE * 30_000_000)
        for person in range(3, 7):
            token = f"{person:064x}"
            self.server.signed_in(f"{person:040x}", token=token, email=f"p{person}@example.org")
            for number, id_ in enumerate(ids):
                request = urllib.request.Request(self.server.url(person) + "/evaluations/votes", data=json.dumps({"request_id": f"vote-{person:04d}-{number:010d}", "id": id_, "value": 1 if number < 4 else -1 if number >= 8 or person < 5 else 1, "kind": "vote"}).encode(),
                                                 headers={"content-type": "application/json", "x-oauth-hash": f"{person:040x}", "x-oauth-token": token})
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=20) as reply:
                    self.assertTrue(json.loads(reply.read())["counted"])
        self.server.leap(pd_server.MINUTE * 30_000_010, turns=2)
        found = send(self.server, "/evaluations/search", {"vector": text(0, "")["vector"], "topK": 12, "cc": "a.example", "tier": "premium"}, person=9)["matches"]
        self.assertEqual({match["id"] for match in found}, set(ids[:4]))

    def test_a_closed_server_cannot_be_reached_and_keeps_what_it_has(self):
        send(self.server, "/evaluations", text(1, "quiet"))
        self.server.close()
        with self.assertRaises(urllib.error.URLError):
            send(self.server, "/evaluations", text(2, "loud"))
        self.server.open()
        self.assertEqual(len(self.server.has()), 1)
        self.assertEqual([path for path in self.folder.rglob("cf.json")], [], "it asked nobody where this machine stands")


if __name__ == "__main__":
    unittest.main()
