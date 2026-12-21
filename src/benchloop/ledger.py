from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

from .manifest import REPO_ROOT

LEDGER_PATH = REPO_ROOT / "ledger" / "loop_cards.jsonl"
GENESIS = "GENESIS"


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def compute_ledger_hash(card: dict[str, Any]) -> str:
    body = {key: value for key, value in card.items() if key != "ledger_hash"}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def read_cards(path: Path | str | None = None) -> list[dict[str, Any]]:
    ledger_path = Path(path) if path is not None else LEDGER_PATH
    if not ledger_path.exists():
        return []
    cards: list[dict[str, Any]] = []
    for line in ledger_path.read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            cards.append(json.loads(line))
    return cards


def verify_chain(cards: Iterable[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    previous = GENESIS
    for index, card in enumerate(cards):
        if card.get("ledger_prev") != previous:
            errors.append(f"card {index}: ledger_prev mismatch")
        if card.get("ledger_hash") != compute_ledger_hash(card):
            errors.append(f"card {index}: ledger_hash mismatch")
        previous = card.get("ledger_hash")
    return errors


def append_card(card: dict[str, Any], path: Path | str | None = None) -> dict[str, Any]:
    ledger_path = Path(path) if path is not None else LEDGER_PATH
    cards = read_cards(ledger_path)
    previous = cards[-1]["ledger_hash"] if cards else GENESIS
    new_card = dict(card)
    new_card["ledger_prev"] = previous
    new_card["ledger_hash"] = compute_ledger_hash(new_card)
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(canonical_json(new_card) + "\n")
    return new_card
