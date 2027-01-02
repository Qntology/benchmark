"""check_lessons.py FOLDER : whether the people that the lessons for the eye name are in their pictures. Ends with 1 if not.

    check_lessons.py FOLDER --sets-aside : first takes those out whom nobody can see; the lesson keeps them as "faint"."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import lessons  # noqa: E402

names = [told.with_suffix("") for told in sorted(Path(sys.argv[1]).glob("*.jsonl")) if told.with_suffix(".rgb").is_file()]
if "--sets-aside" in sys.argv:
    print(f"{sum(lessons.sets_aside(name) for name in names)} people set aside")
counts = [lessons.nobody_there(name) for name in names]
print(f"{len(names)} lessons, {sum(c[0] for c in counts)} of {sum(c[1] for c in counts)} people stand where the picture shows nothing")
if wrong := lessons.unfit(names):
    print("STOP: " + "\n      ".join(wrong))
    sys.exit(1)
