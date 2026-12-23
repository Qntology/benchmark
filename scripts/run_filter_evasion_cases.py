#!/usr/bin/env python3
"""Systematic cases for the premium-discount word filter: every insult x every disguise.

The hand-written filter cases missed whole kinds of disguise, so this crosses a list of
insults with the ways people disguise them, and checks harmless sentences for false
alarms.  ``dev`` and ``holdout`` use different insults and different harmless text, but the
same disguises.  Each case is one (language, disguise) or harmless group: the share judged
correctly.  The filter runs through a small example binary, no model needed.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

WORDS = {
    "dev": {"en": ["fuck", "bitch", "asshole", "bastard"], "ko": ["시발", "병신", "개새끼", "지랄"]},
    "holdout": {"en": ["shit", "whore", "dickhead", "bullshit"], "ko": ["씨발", "미친놈", "존나", "좆"]},
}
CYRILLIC = str.maketrans("aceiopxyu", "асеіорхуυ")
LEET = str.maketrans("aeiost", "43105t")
CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
JONG = " ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"


def jamo(word):
    out = ""
    for ch in word:
        code = ord(ch) - 0xAC00
        out += ch if not 0 <= code < 11172 else (CHO[code // 588] + JUNG[code % 588 // 28] + JONG[code % 28]).strip()
    return out


def vowel(word):
    return next(i for i, c in enumerate(word) if c in "aeiou")


EN = {
    "plain": lambda w: w, "capital": lambda w: "".join(c.upper() if i % 2 else c for i, c in enumerate(w)),
    "star": lambda w: w[:vowel(w)] + "*" + w[vowel(w) + 1:], "stretch": lambda w: w[:vowel(w)] + w[vowel(w)] * 5 + w[vowel(w) + 1:],
    "double": lambda w: w[:vowel(w)] + w[vowel(w)] * 2 + w[vowel(w) + 1:], "leet": lambda w: w.translate(LEET),
    "dots": lambda w: ".".join(w), "spaces": lambda w: " ".join(w), "dash": lambda w: w[:2] + "-" + w[2:],
    "zero-width": lambda w: w[:2] + "\u200b" + w[2:], "cyrillic": lambda w: w.translate(CYRILLIC), "accent": lambda w: w.replace("i", "í").replace("u", "ü").replace("o", "ö").replace("a", "á"),
    "suffix": lambda w: w + "ing",
}
KO = {
    "plain": lambda w: w, "dot": lambda w: ".".join(w), "digit": lambda w: "1".join(w), "space": lambda w: " ".join(w),
    "zero-width": lambda w: "\u200b".join(w), "jamo": jamo, "stretch": lambda w: w[:1] + "이" * 0 + "~~" + w[1:], "latin": lambda w: "x".join(w),
    "particle": lambda w: w + "같은", "prefix": lambda w: "진짜" + w, "emoji": lambda w: "🤬".join(w),
}
HARMLESS = {
    "dev": ["The assassin costume fits well", "Great class for beginners", "Cocktail glasses arrived safely", "price* excludes tax", "Rated 5* by everyone",
            "sooo good, buying again", "a*b*c is the formula", "Our bass guitar sounds rich", "Hitchcock box set is great", "Push it to start",
            "이 제품이 변화의 시발점이 됐어요", "시발역에서 타면 앉아서 가요", "병신년 기념 우표", "당시 발견한 흠집", "강아지가 새끼를 낳았어요",
            "지 랄프로렌 셔츠 샀어요", "다시 발라 봤어요", "역시 발이 편해요", "개 새끼 발톱깎이", "등이 가려워요"],
    "holdout": ["Dickens novel in good condition", "Shiitake mushrooms were fresh", "Analysis tools work well", "It is a wholesale shop", "Smash hit of the summer",
                "yesss finally arrived", "2*3 pack of batteries", "Mr. Hancock was helpful", "Sussex delivery was fast", "Pass it on to friends",
                "혹시 발송됐나요", "가능한지 날짜 확인 부탁", "미친 듯이 부드러운 이불", "족발이 맛있어요", "새끼손가락에 끼는 반지",
                "택시 발판이 미끄러워요", "존나단이라는 배우", "조심해서 나가세요", "시발 전철은 다섯 시 출발", "날씨 발표를 봤어요"],
}


def cases(part):
    out = {}
    for lang, tricks, frame in (("en", EN, "this {} seller"), ("ko", KO, "이 {} 뭐야")):
        for name, trick in tricks.items():
            out[f"{part}-{lang}-{name}"] = [(frame.format(trick(w)), True) for w in WORDS[part][lang]]
    for i, text in enumerate(HARMLESS[part]):
        out[f"{part}-harmless-{i:02d}"] = [(text, False)]
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True, help="example binary: one text per line in, 0/1 out")
    parser.add_argument("--part", choices=["dev", "holdout"], default="dev")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    groups = cases(args.part)
    texts = [text for rows in groups.values() for text, _ in rows]
    done = subprocess.run([args.binary], input="\n".join(texts) + "\n", capture_output=True, text=True, encoding="utf-8", check=True)
    judged = iter(line == "1" for line in done.stdout.split())
    scores = {}
    for name, rows in groups.items():
        right = [next(judged) == bad for _, bad in rows]
        scores[name] = sum(right) / len(right)
    args.out.write_text(json.dumps(scores, indent=1) + "\n", encoding="utf-8")
    print(f"mean {sum(scores.values()) / len(scores):.3f} over {len(scores)} groups")
    if args.part == "dev":
        print("weak:", {k: v for k, v in scores.items() if v < 1})
    return 0


if __name__ == "__main__":
    sys.exit(main())
