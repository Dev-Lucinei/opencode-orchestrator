"""Testes para scripts/validate-gates-matrix.py (B1 - anti-drift matriz §5.3)."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "validate-gates-matrix.py"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT), *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def _copy_repo_artifacts(tmp: Path) -> None:
    (tmp / "docs").mkdir(parents=True, exist_ok=True)
    (tmp / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (tmp / "scripts" / "githooks").mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / "docs/ARCHITECTURE.md", tmp / "docs/ARCHITECTURE.md")
    shutil.copy2(REPO_ROOT / "Makefile", tmp / "Makefile")
    shutil.copy2(REPO_ROOT / ".github/workflows/ci.yml", tmp / ".github/workflows/ci.yml")
    shutil.copy2(REPO_ROOT / "scripts/githooks/pre-commit", tmp / "scripts/githooks/pre-commit")


def test_positive_current_repo():
    r = run_cli("--root", str(REPO_ROOT), "--verbose")
    assert r.returncode == 0, f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert "OK:" in r.stdout


def test_negative_drift_lint_skip_flags_missing_in_ci(tmp_path: Path):
    _copy_repo_artifacts(tmp_path)
    ci = tmp_path / ".github/workflows/ci.yml"
    text = ci.read_text(encoding="utf-8")
    # remove skip flags from lint_prompts command to create drift
    mutated = text.replace(
        "python3 scripts/lint_prompts.py --root . --verbose --portable --skip-r12 --skip-r13 --skip-sot",
        "python3 scripts/lint_prompts.py --root . --verbose",
        1,
    )
    assert mutated != text, "fixture mutation did not apply"
    ci.write_text(mutated, encoding="utf-8")

    r = run_cli("--root", str(tmp_path))
    assert r.returncode == 1, f"expected drift detection, got rc={r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    out = r.stdout + r.stderr
    assert "CI lint_prompts" in out
    assert "--skip-r12" in out or "--skip-r13" in out or "--portable" in out


def test_negative_drift_contract_validator_not_report_only_in_ci(tmp_path: Path):
    _copy_repo_artifacts(tmp_path)
    ci = tmp_path / ".github/workflows/ci.yml"
    text = ci.read_text(encoding="utf-8")
    mutated = text.replace(
        "      - name: Contract validators (report-only)\n        continue-on-error: true\n",
        "      - name: Contract validators (report-only)\n",
        1,
    )
    assert mutated != text, "fixture mutation did not apply"
    ci.write_text(mutated, encoding="utf-8")

    r = run_cli("--root", str(tmp_path))
    assert r.returncode == 1, f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    out = r.stdout + r.stderr
    assert "continue-on-error" in out


def test_negative_missing_required_gate_row(tmp_path: Path):
    _copy_repo_artifacts(tmp_path)
    arch = tmp_path / "docs/ARCHITECTURE.md"
    text = arch.read_text(encoding="utf-8")
    # Remove pytest row from matrix
    lines = []
    removed = False
    for line in text.splitlines(keepends=True):
        if line.startswith("| pytest |") and not removed:
            removed = True
            continue
        lines.append(line)
    assert removed, "pytest row not found in fixture"
    arch.write_text("".join(lines), encoding="utf-8")

    r = run_cli("--root", str(tmp_path))
    assert r.returncode == 1, f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert "pytest" in (r.stdout + r.stderr).lower()
