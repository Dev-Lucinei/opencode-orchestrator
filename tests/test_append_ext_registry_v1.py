"""Exercício da CLI append-ext-registry-v1.py (FM-V-08).

Evidência de implementação (não apenas existência): exercita happy path
(append/dry-run em registry temporário) e caso de erro de validação (evento
inválido) confirmando exit code e payload JSON. Determinístico, sem rede,
sem shell=True.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "append-ext-registry-v1.py"
FIXTURE_VALID = REPO_ROOT / "tests" / "fixtures" / "ext-registry" / "valid.jsonl"

# O script hardcodeia o validador em ~/.opencode/scripts/validate-ext-registry.py.
HARD_CODED_VALIDATOR = Path.home() / ".opencode" / "scripts" / "validate-ext-registry.py"


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _load_valid_event() -> dict:
    line = FIXTURE_VALID.read_text(encoding="utf-8").strip().splitlines()[0]
    obj = json.loads(line)
    assert isinstance(obj, dict)
    return obj


def _require_runtime_deps() -> None:
    assert SCRIPT.is_file(), f"script ausente: {SCRIPT}"
    assert FIXTURE_VALID.is_file(), f"fixture ausente: {FIXTURE_VALID}"
    if not HARD_CODED_VALIDATOR.is_file():
        pytest.skip(
            "validator hardcoded ausente: "
            f"{HARD_CODED_VALIDATOR} (append-ext-registry-v1.py depende dele)"
        )


def test_append_ext_registry_dry_run_happy_path_fm_v_08(tmp_path: Path) -> None:
    """FM-V-08: dry-run com evento válido retorna ok sem escrever no registry."""
    _require_runtime_deps()
    event = _load_valid_event()
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(event, ensure_ascii=False), encoding="utf-8")
    registry = tmp_path / "registry.jsonl"
    registry.write_text("", encoding="utf-8")

    r = _run(["--event", str(event_path), "--registry", str(registry), "--dry-run"])

    assert r.returncode == 0, r.stdout + r.stderr
    payload = json.loads(r.stdout)
    assert payload.get("ok") is True
    assert payload.get("dry_run") is True
    assert payload.get("event_id") == event["event_id"]
    # dry-run não deve appendear.
    assert registry.read_text(encoding="utf-8") == ""


def test_append_ext_registry_append_happy_path_fm_v_08(tmp_path: Path) -> None:
    """FM-V-08: append real persiste evento válido em registry temporário."""
    _require_runtime_deps()
    event = _load_valid_event()
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(event, ensure_ascii=False), encoding="utf-8")
    registry = tmp_path / "registry.jsonl"
    # registry inexistente: script deve criar pai/arquivo.

    r = _run(["--event", str(event_path), "--registry", str(registry)])

    assert r.returncode == 0, r.stdout + r.stderr
    lines = [ln for ln in registry.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    stored = json.loads(lines[0])
    assert stored.get("event_id") == event["event_id"]
    assert stored.get("id") == event["id"]


def test_append_ext_registry_invalid_event_fails_validation_fm_v_08(tmp_path: Path) -> None:
    """FM-V-08: evento inválido falha validação strict (exit!=0, erro explícito)."""
    _require_runtime_deps()
    # Objeto JSON sintaticamente válido, mas que não satisfaz schema ext-registry.v1.
    bad_event = {"schema_version": "ext-registry.v1", "event_id": "bad"}
    event_path = tmp_path / "bad-event.json"
    event_path.write_text(json.dumps(bad_event, ensure_ascii=False), encoding="utf-8")
    registry = tmp_path / "registry.jsonl"
    registry.write_text("", encoding="utf-8")

    r = _run(["--event", str(event_path), "--registry", str(registry)])

    assert r.returncode != 0, r.stdout + r.stderr
    payload = json.loads(r.stdout)
    assert payload.get("ok") is False
    assert payload.get("error") == "validation_failed"
    # Não deve escrever no registry.
    assert registry.read_text(encoding="utf-8") == ""
