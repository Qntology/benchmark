"""python scripts/pairs.py BEFORE.jsonl AFTER.jsonl FIELD [--missing 90] : the same places done in two ways, and whether anybody had looked at them before."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import pairs  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("field")
    parser.add_argument("--missing", type=float, help="counts where a row has none")
    parser.add_argument("--booked", help="the words by which harness/seeds.json set exactly these places aside for this comparison")
    args = parser.parse_args()
    known = [span for part in json.loads((ROOT / "harness" / "seeds.json").read_text(encoding="utf-8")).values() for span in part]
    found = pairs.compare(*(pairs.rows(file.read_text(encoding="utf-8")) for file in (args.before, args.after)), args.field, args.missing, known, args.booked)
    print(pairs.says(found, args.field))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
