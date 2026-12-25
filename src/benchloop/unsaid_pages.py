"""The synthetic shops as many real ones are written: boxes that do not say what they are.

A page may call its menu ``nav`` and its last lines ``footer``, and then an app can take them away without looking. Many
shops draw everything with ``div`` and class names that a program made up. Here the same pages lose those names and
nothing else, so what the frame is and what the record is stays known from the page they were drawn from.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

SAID = "header|nav|aside|footer|main|section|article"
ROLES = "banner|navigation|complementary|contentinfo|main|search|region"


def _made_up(names: re.Match[str]) -> str:
    return f'{names[1]}="{" ".join("x" + hashlib.md5(name.encode()).hexdigest()[:6] for name in names[2].split())}"'


def unsaid(html: str) -> str:
    html = re.sub(rf"<(/?)(?:{SAID})(?=[\s>])", r"<\1div", html)
    html = re.sub(rf'\srole="(?:{ROLES})"', "", html)
    return re.sub(r'(?<=\s)(class|id|for)="([^"]*)"', _made_up, html)


def write(plan: Path, out: Path, folder: Path) -> int:
    """The plan again with the changed pages in ``folder``; ``drawn_from`` is the page that says what is what."""
    folder.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(line) for line in plan.read_text(encoding="utf-8").splitlines()]
    for row in rows:
        page = Path(row["path"])
        (folder / page.name).write_text(unsaid(page.read_text(encoding="utf-8")), encoding="utf-8")
        row.update(path=(folder / page.name).as_posix(), drawn_from=page.as_posix())
    out.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    return len(rows)
