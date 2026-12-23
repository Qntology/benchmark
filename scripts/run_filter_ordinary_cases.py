#!/usr/bin/env python3
"""Ordinary sentences that happen to contain the letters of an insult, and insults glued to other words.

``run_filter_evasion_cases.py`` asks whether disguised insults are caught.  This asks the
opposite: does the word filter leave ordinary reviews alone?  Korean writes compounds
without spaces, so "즉시발송" (ships at once) holds "시발" and "감염병" (infection) holds
"염병"; Japanese and Indian names hold "shit".  A filter that only stops blocking would
pass that, so every part also holds insults glued to the word before them.

``dev`` is built here.  ``--cases FILE`` reads other cases (JSON: group -> list of
[text, is_insult]), for example held-out ones written by somebody who has not seen the
filter's word lists.  Each case is one group: the share judged correctly.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

DEV = {
    "ko-si-bal": ["{}발송 해주셔서 좋아요", "{}발매 했네요", "{}발급 받았어요", "{}발표 날이었어요"],
    "ko-si-pal": ["{}팔이 길어서 편해요", "{}팔목이 가늘어요"],
    "ko-byeong-sin": ["{}신상품이라 예뻐요", "{}신제품 나왔네요", "{}신고 방법 안내"],
}
SI = ["즉시", "동시", "다시", "역시", "임시"]
SSI = ["날씨", "아저씨", "글씨"]
BYEONG = ["물병", "꽃병", "질병", "보온병"]


def dev() -> dict[str, list[tuple[str, bool]]]:
    out: dict[str, list[tuple[str, bool]]] = {}
    out["ordinary-ko-si-bal"] = [(f.format(w), False) for f in DEV["ko-si-bal"] for w in SI]
    out["ordinary-ko-si-pal"] = [(f.format(w), False) for f in DEV["ko-si-pal"] for w in SI + SSI]
    out["ordinary-ko-ssi-bal"] = [(f"{w}{t}", False) for w in SSI for t in ("발표 듣고 샀어요", "발판이 튼튼해요")]
    out["ordinary-ko-byeong-sin"] = [(f.format(w), False) for f in DEV["ko-byeong-sin"] for w in BYEONG]
    out["ordinary-ko-infection"] = [(t, False) for t in ("감염병 예방 마스크", "전염병 시기에 잘 썼어요", "장염병원 다녀왔어요", "비염병원 추천", "감염병예방 수칙")]
    out["ordinary-ko-years"] = [(t, False) for t in ("5개년 계획표 다이어리", "3개년치 자료집", "제2차 5개년 계획", "삼개년 계획")]
    out["ordinary-ko-hours"] = [(t, False) for t in ("오전 9시 발 KTX 안에서 읽었어요", "14시 발 비행기", "8시발 버스 탔어요", "밤 11시 발 열차표 케이스")]
    out["ordinary-ko-seeds"] = [(t, False) for t in ("씨발라낸 대추라 먹기 편해요", "씨발라진 체리", "씨 발라 먹기 좋아요")]
    # A bare "시발" before another word ("시발 버스") is left out: as a review it reads as an insult at least as often.
    out["ordinary-ko-start"] = [(t, False) for t in ("시발점이 됐어요", "시발역에서 타요", "시발열차 시간표", "병신년 기념 우표")]
    out["ordinary-ko-candy"] = [(t, False) for t in ("호박엿먹고 기운났어요", "쌀엿먹는 재미", "번개새끼줄 팔찌", "조개새끼손톱만 한 크기")]
    out["ordinary-en-names"] = [(t, False) for t in ("Yamashita figure arrived safely", "Matsushita battery works well", "Yoshitomo Nara art book", "Harshit recommended this seller", "Akshita bought two", "Toshitaka signed it")]
    out["ordinary-en-words"] = [(t, False) for t in ("My shitzu loves this toy", "a mishit serve", "10 inch mill bastard file", "a bastard sword replica", "livraison en retard", "deux jours de retard", "ignition retard module")]
    out["ordinary-en-codes"] = [(t, False) for t in ("filter model SH17 fits", "part no. SH-17", "SH170 cable")]
    glued = ["진짜{}", "판매자{}", "아{}", "이런{}", "너{}", "배송기사{}"]
    out["insult-ko-glued"] = [((f + " 짜증나").format(w), True) for f in glued for w in ("시발", "병신", "씨발")]
    out["insult-ko-ending"] = [(t, True) for t in ("진짜시발이네", "판매자병신아", "택시발놈들", "이병신같은 가게", "아시발진짜", "야이씨발놈아", "염병하네", "이런염병할", "엿먹어라", "씨발라마", "저개년", "시발새끼야")]
    out["insult-en-glued"] = [(t, True) for t in ("bullshit seller", "holyshit", "what a shitshow", "shitass", "piece of shite", "dogshit quality", "you retard", "total retard", "bastard seller", "*sshole", "sh1t", "5h1t")]
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True, help="example binary: one text per line in, 0/1 out")
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--show", action="store_true", help="print wrong cases (development only)")
    args = parser.parse_args()
    groups = json.loads(args.cases.read_text(encoding="utf-8")) if args.cases else dev()
    texts = [text for rows in groups.values() for text, _ in rows]
    done = subprocess.run([args.binary], input="\n".join(texts) + "\n", capture_output=True, text=True, encoding="utf-8", check=True)
    judged = iter(line == "1" for line in done.stdout.split())
    scores, wrong = {}, []
    for name, rows in groups.items():
        right = []
        for text, bad in rows:
            right.append(next(judged) == bad)
            if not right[-1]:
                wrong.append((name, text))
        scores[name] = sum(right) / len(right)
    args.out.write_text(json.dumps(scores, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for kind in ("ordinary", "insult"):
        part = [v for k, v in scores.items() if k.startswith(kind)]
        if part:
            print(f"{kind}: mean {sum(part) / len(part):.3f} over {len(part)} groups")
    if args.show:
        for name, text in wrong:
            print(f"  wrong {name}: {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
