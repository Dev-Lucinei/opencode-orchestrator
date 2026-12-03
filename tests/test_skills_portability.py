"""Portability guard: skills must not contain personal absolute paths (A-011)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / "skills"

# Matches file:///home/<user> and common absolute home paths like /home/lucinei.
# Intentionally narrow to avoid false positives on generic prose; $HOME is allowed.
PERSONAL_PATH_RE = re.compile(r"file:///home/|/home/[A-Za-z0-9._-]+/")


def _skill_files() -> list[Path]:
    if not SKILLS_DIR.exists():
        return []
    return sorted(
        p
        for p in SKILLS_DIR.rglob("*")
        if p.is_file() and p.suffix in {".md", ".json", ".jsonl", ".yaml", ".yml", ".py", ".sh", ".txt"}
    )


def test_skills_have_no_personal_absolute_paths() -> None:
    offenders: list[str] = []
    for path in _skill_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        for i, line in enumerate(text.splitlines(), start=1):
            if PERSONAL_PATH_RE.search(line):
                rel = path.relative_to(ROOT)
                offenders.append(f"{rel}:{i}: {line.strip()}")
    assert not offenders, (
        "Personal absolute paths found in skills/ (A-011). "
        "Use relative paths or portable placeholders like $HOME/$AGENTS_SKILLS_HOME:\n"
        + "\n".join(offenders)
    )
