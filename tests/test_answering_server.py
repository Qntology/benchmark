import hashlib
import json
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.answering_server import Server  # noqa: E402


def post(server, path, body):
    request = urllib.request.Request(server.url() + path, data=json.dumps(body).encode(), headers={"content-type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=5) as reply:
        return json.loads(reply.read())


def text(request, said, vector):
    return {"request_id": request, "text": said, "text_hash": hashlib.sha256(said.encode()).hexdigest(), "vector": vector, "cc": "a.example"}


class AnsweringServerTests(unittest.TestCase):
    def setUp(self):
        self.server = self.enterContext(Server())

    def test_the_same_request_gets_the_same_answer_and_is_kept_once(self):
        first = post(self.server, "/evaluations", text("r1", "quiet", [1.0, 0.0]))
        self.assertEqual(post(self.server, "/evaluations", text("r1", "quiet", [1.0, 0.0])), first)
        self.assertEqual((len(self.server.kept), self.server.asked["r1"], first["status"]), (1, 2, "stored"))
        answer = post(self.server, "/evaluations", {**text("r2", "yes, quiet", [0.0, 1.0]), "ref": first["id"]})
        self.assertEqual((answer["root"], answer["ref"]), (first["id"], first["id"]))

    def test_a_text_that_does_not_fit_its_hash_or_has_no_length_is_refused(self):
        for wrong in ({**text("r1", "quiet", [1.0, 0.0]), "text": "loud"}, text("r2", "quiet", [0.1, 0.0]), text("r3", "quiet", [])):
            with self.assertRaises(urllib.error.HTTPError) as error:
                post(self.server, "/evaluations", wrong)
            error.exception.close()
        self.assertEqual((self.server.kept, self.server.refused), ({}, ["r1", "r2", "r3"]))

    def test_the_search_ranks_by_meaning_and_stays_in_its_place(self):
        for number, vector in enumerate(([1.0, 0.0], [0.6, 0.8], [0.0, 1.0])):
            post(self.server, "/evaluations", text(f"r{number}", f"text {number}", vector))
        found = post(self.server, "/evaluations/search", {"vector": [0.0, 1.0], "topK": 2, "cc": "a.example"})["matches"]
        ids = [row["id"] for row in self.server.kept.values()]
        self.assertEqual([match["id"] for match in found], [ids[2], ids[1]])
        self.assertEqual(post(self.server, "/evaluations/search", {"vector": [0.0, 1.0], "topK": 2, "cc": "b.example"})["matches"], [])

    def test_a_closed_server_cannot_be_reached_and_comes_back_at_the_same_address(self):
        url = self.server.url()
        post(self.server, "/evaluations", text("r1", "quiet", [1.0]))
        self.server.close()
        with self.assertRaises(urllib.error.URLError):
            post(self.server, "/evaluations", text("r2", "loud", [1.0]))
        self.server.open()
        self.assertEqual(self.server.url(), url)
        post(self.server, "/evaluations", text("r2", "loud", [1.0]))
        self.assertEqual(sorted(self.server.kept), ["r1", "r2"])


if __name__ == "__main__":
    unittest.main()
