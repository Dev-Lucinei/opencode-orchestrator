"""Testes negativos de wiring: cada validador wired aceita a fixture válida e
rejeita a inválida. Determinístico, sem rede.

Cobre os 4 scripts antes órfãos (loop enforcement-observability):
validate-fsm-guards.py, validate-event-log.py, append-event-log.py,
validate-ext-registry.py.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"
FIXTURES = REPO_ROOT / "tests" / "fixtures"

VALIDATOR_CASES = [
    pytest.param(
        SCRIPTS / "validate-fsm-guards.py",
        FIXTURES / "fsm-guards" / "valid.json",
        FIXTURES / "fsm-guards" / "invalid.json",
        id="fsm-guards",
    ),
    pytest.param(
        SCRIPTS / "validate-event-log.py",
        FIXTURES / "event-log" / "valid.jsonl",
        FIXTURES / "event-log" / "invalid.jsonl",
        id="event-log",
    ),
    pytest.param(
        SCRIPTS / "validate-ext-registry.py",
        FIXTURES / "ext-registry" / "valid.jsonl",
        FIXTURES / "ext-registry" / "invalid.jsonl",
        id="ext-registry",
    ),
]


def _run(script: Path, input_path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), "--input", str(input_path)],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("script,valid,invalid", VALIDATOR_CASES)
def test_valid_fixture_passes(script: Path, valid: Path, invalid: Path):
    assert valid.is_file(), f"fixture válida ausente: {valid}"
    r = _run(script, valid)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize("script,valid,invalid", VALIDATOR_CASES)
def test_invalid_fixture_fails(script: Path, valid: Path, invalid: Path):
    assert invalid.is_file(), f"fixture inválida ausente: {invalid}"
    r = _run(script, invalid)
    assert r.returncode != 0, r.stdout + r.stderr


def test_append_dry_run_does_not_write_real_log(tmp_path: Path):
    event = FIXTURES / "event-log" / "append-event.json"
    assert event.is_file(), f"fixture de evento ausente: {event}"
    event_id = json.loads(event.read_text(encoding="utf-8"))["event_id"]
    log = tmp_path / "dryrun.jsonl"

    r = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "append-event-log.py"),
            "--event",
            str(event),
            "--log",
            str(log),
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data.get("ok") is True and data.get("dry_run") is True
    assert data.get("event_id") == event_id
    # --dry-run não pode gravar o evento no log real.
    assert not log.exists() or event_id not in log.read_text(encoding="utf-8")
