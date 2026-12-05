"""Testes do emissor fail-open de evento F_SYN (loop enforcement-observability, volta 5).

Determinístico, sem rede, usando tmp_path. Cobre sucesso, falha (log malformado /
evento inválido) com exit 0 + aviso em stderr, e --dry-run sem escrita.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
WRAPPER = REPO_ROOT / "scripts" / "emit-fsyn-event.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(WRAPPER), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _lines(log: Path) -> list[str]:
    return [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]


def test_success_appends_valid_event(tmp_path: Path):
    log = tmp_path / "event-log.v1.jsonl"
    r = _run("--event-type", "fsyn", "--status", "done", "--scope-key", "volta5", "--log", str(log))

    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stderr == ""
    assert "[OK] event log:" in r.stdout
    lines = _lines(log)
    assert len(lines) == 1
    event = json.loads(lines[0])
    assert event["schema_version"] == "event-log.v1"
    assert event["event_type"] == "fsyn"
    assert event["entity"] == {"kind": "fsm", "id": "volta5"}
    assert event["payload"]["status"] == "done"
    assert event["actor"] == {"kind": "script", "id": "emit-fsyn-event"}
    assert event["redaction"] == {"status": "none"}
    assert event["event_id"].startswith("fsyn-")


def test_malformed_existing_log_is_fail_open(tmp_path: Path):
    log = tmp_path / "event-log.v1.jsonl"
    corrupt = "{not-json\n"
    log.write_text(corrupt, encoding="utf-8")

    r = _run("--event-type", "fsyn", "--status", "done", "--scope-key", "volta5", "--log", str(log))

    assert r.returncode == 0, r.stdout + r.stderr
    assert "[AVISO] event log:" in r.stderr
    assert "malformed_existing_log" in r.stderr
    # nada gravado de forma corrompida: conteúdo original preservado.
    assert log.read_text(encoding="utf-8") == corrupt


def test_invalid_event_is_fail_open(tmp_path: Path):
    log = tmp_path / "event-log.v1.jsonl"
    # event_type inválido (espaço/maiúsculas) => validação falha antes de escrever.
    r = _run("--event-type", "BAD TYPE", "--status", "done", "--scope-key", "x", "--log", str(log))

    assert r.returncode == 0, r.stdout + r.stderr
    assert "[AVISO] event log:" in r.stderr
    assert "validation_failed" in r.stderr
    assert not log.exists() or _lines(log) == []


def test_dry_run_does_not_write_event(tmp_path: Path):
    log = tmp_path / "event-log.v1.jsonl"
    r = _run(
        "--event-type", "fsyn", "--status", "done", "--scope-key", "volta5",
        "--log", str(log), "--dry-run",
    )

    assert r.returncode == 0, r.stdout + r.stderr
    assert "dry-run" in r.stdout
    assert not log.exists() or _lines(log) == []
