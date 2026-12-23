import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from mw2_evidence import claims_of, facts_of, judge, passages_of  # noqa: E402

ANSWER = """## Example Phone
- **Price:** 499 dollars ([source](https://shop.example/a)).
- Released on May 3, 2025 [Example News](https://news.example/b), https://shop.example/a

Some closing words without a link.
"""


def test_every_linked_line_becomes_a_claim_under_its_heading():
    claims = claims_of(ANSWER)
    assert [c["urls"] for c in claims] == [["https://shop.example/a"], ["https://news.example/b"]]
    assert claims[0]["claim"].startswith("Example Phone: ") and "499 dollars" in claims[0]["claim"]
    assert "http" not in " ".join(c["claim"] for c in claims)


def test_passages_overlap_and_cover_the_page():
    words = [f"w{i}" for i in range(200)]
    passages = passages_of(" ".join(words))
    assert passages[0].split()[0] == "w0" and passages[-1].split()[-1] == "w199"
    assert set(passages[0].split()) & set(passages[1].split())
    assert passages_of("") == []


def test_the_best_passage_and_the_missing_facts_are_named():
    pages = {"u1": "The phone costs 499 dollars in every shop", "u2": None}
    vectors = {"The phone costs 499 dollars in every shop": (1.0, 0.0)}
    report = judge([{"claim": "Example Phone costs 599 dollars", "urls": ["u1", "u2"]}], pages,
                   lambda texts, role: [vectors.get(t, (0.8, 0.6)) for t in texts])
    readable, unreadable = report[0]["pages"]
    assert abs(report[0]["score"] - 0.8) < 1e-9 and readable["passage"].startswith("The phone")
    assert readable["absent"] == ["599", "Example Phone"]
    assert not unreadable["readable"] and unreadable["score"] is None


def test_facts_are_numbers_and_names():
    assert facts_of("Marie Curie won in 1903 and 1911, 2 prizes") == ["1903", "1911", "2", "Marie Curie"]


def test_a_page_that_fits_better_is_named():
    pages = {"wrong": "about shipping and returns", "right": "the phone weighs 200 grams"}
    vectors = {"about shipping and returns": (0.0, 1.0), "the phone weighs 200 grams": (1.0, 0.0)}
    claims = [{"claim": "It weighs 200 grams", "urls": ["wrong"]}, {"claim": "Returns are free", "urls": ["right"]}]
    report = judge(claims, pages, lambda texts, role: [vectors.get(t, (1.0, 0.0)) for t in texts])
    assert report[0]["elsewhere"]["url"] == "right" and report[0]["elsewhere"]["score"] > report[0]["score"]


def test_thousands_separators_do_not_hide_a_number():
    report = judge([{"claim": "It is 324,358 metres", "urls": ["u"]}], {"u": "distance 324358"}, lambda texts, role: [(1.0,)] * len(texts))
    assert report[0]["pages"][0]["absent"] == []
