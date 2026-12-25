import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import document_fields  # noqa: E402

MODULES = ("generate_relational", "render", "score_relational", "langs")
WORLD = {
    "langs.py": "LABELS_SHIFT = {'total': {'en': 'Amount due'}}\n",
    "render.py": "import langs as Lg\nSHIFT = False\nFORMATS = {'invoice': ('pdf', 'xlsx')}\n",
    "generate_relational.py": """import json, render
def generate(folder, seed):
    folder.mkdir(parents=True, exist_ok=True)
    print('noise')
    kinds = [{'doc_id': f'D{i}', 'ext': ext, 'path': f'docs/D{i}.{ext}'} for i, ext in enumerate(render.FORMATS['invoice'])]
    (folder / 'manifest.jsonl').write_text('\\n'.join(map(json.dumps, kinds)), encoding='utf-8')
    (folder / 'drawn.json').write_text(json.dumps([seed, render.SHIFT, render.Lg.LABELS_SHIFT['total']['en']]), encoding='utf-8')
""",
}


class DocumentFieldsTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.records = [{"doc_id": "D0", "fields": {"total": 7, "note": "x"}, "required": {"total": 7}, "links": {"order": "O1"}},
                        {"doc_id": "D1", "fields": {"total": 9}, "required": {"total": 9}}]

    def write(self, name, lines):
        (self.folder / name).write_text("\n".join(json.dumps(line) for line in lines) + "\n", encoding="utf-8")
        return self.folder / name

    def test_every_language_gets_a_label_or_the_field_keeps_its_own(self):
        for lang, names in {"en": {"total": ["Sum", "All in"], "note": ["Remark"]}, "ko": {"total": ["합산", "총계"], "note": []}}.items():
            (self.folder / f"{lang}.json").write_text(json.dumps(names), encoding="utf-8")
        self.assertEqual(document_fields.other_labels(self.folder, 0), {"total": {"en": "Sum", "ko": "합산"}})
        self.assertEqual(document_fields.other_labels(self.folder, 3)["total"], {"en": "All in", "ko": "총계"}, "a turn beyond the drafts starts again")
        self.assertEqual(document_fields.other_labels(self.folder / "none", 0), {})

    def test_only_the_words_change_and_the_generator_is_left_as_it_was(self):
        world = self.folder / "SyntheticData" / "relational"
        world.mkdir(parents=True)
        for name, text in WORLD.items():
            (world / name).write_text(text, encoding="utf-8")
        held = {name: sys.modules.pop(name) for name in MODULES if name in sys.modules}
        self.addCleanup(lambda: ([sys.modules.pop(name, None) for name in MODULES], sys.modules.update(held), sys.path.remove(str(world))))
        out = self.folder / "out"
        self.assertEqual(document_fields.draw(self.folder, out, {"total": {"en": "Sum"}}), 2)
        self.assertEqual(json.loads((out / "drawn.json").read_text()), ["diag", True, "Sum"], "the development seed, never a sealed one")
        self.assertEqual([row["ext"] for row in document_fields.rows(out / "plan.jsonl")], ["docx", "xlsx"], "every machine can write the formats")
        render = sys.modules["render"]
        self.assertEqual((render.SHIFT, render.FORMATS["invoice"], render.Lg.LABELS_SHIFT["total"]["en"]), (False, ("pdf", "xlsx"), "Amount due"))

    def test_a_question_nobody_answered_is_a_wrong_one(self):
        self.write("queries.jsonl", [{"id": "q1", "split": "diag", "relevant": ["D0", "D1"]}, {"id": "q2", "split": "diag", "relevant": ["D1"]},
                                     {"id": "q3", "split": "diag", "relevant": ["D0"]}, {"id": "q4", "split": "check", "relevant": ["D0"]}])
        answers = self.write("s.jsonl", [{"id": "q1", "hits": [{"doc_id": "D1"}]}, {"id": "q2", "hits": [{"doc_id": "D0"}, {"doc_id": "D1"}]}])
        self.assertEqual(document_fields.found_first(self.folder, answers, "diag"), [("q1", True), ("q2", False), ("q3", False)])
        self.assertEqual(document_fields.found_first(self.folder, answers, "check"), [("q4", False)])

    def test_what_a_document_does_not_say_is_counted_too(self):
        self.write("records.jsonl", self.records)

        def judged(world, answers):
            said = {row["id"]: row["facts"]["key_values"] for row in document_fields.rows(answers)}
            return [{"id": row["doc_id"], "cls_ok": True, "data_lang": "en", "fields": {name: said[row["doc_id"]].get(name) == value for name, value in row["fields"].items()},
                     "required": {name: said[row["doc_id"]].get(name) == value for name, value in row["required"].items()}} for row in self.records if row["doc_id"] in said]

        good = [{"id": "D0", "facts": {"key_values": {"total": 7, "order": "O1", "doc_date": "2026-01-01"}}}, {"id": "D1", "facts": {"key_values": {"total": 9, "reg_no": "ext. 2041"}}}]
        found = document_fields.count(self.folder, self.write("a.jsonl", good), judged)
        # A link and the date of the document are no inventions; the phone extension taken for a company number is one.
        self.assertEqual(found, {"kind": (2, 2), "fields": (2, 3), "required": (2, 2), "clean": (1, 2)})
        self.assertEqual(document_fields.lost(judged(self.folder, self.folder / "a.jsonl")), {"en note": 1})
        silent = document_fields.count(self.folder, self.write("b.jsonl", good[:1]), judged)
        self.assertEqual(silent["clean"], (1, 2), "a document nobody read is not a clean one")
        self.assertEqual(document_fields.failed(self.folder, self.folder / "a.jsonl", judged), {"kind": [], "required": [], "clean": ["D1 says more"]})
        self.assertEqual(document_fields.failed(self.folder, self.folder / "b.jsonl", judged), {"kind": ["D1"], "required": [], "clean": ["D1 unread"]})


if __name__ == "__main__":
    unittest.main()
