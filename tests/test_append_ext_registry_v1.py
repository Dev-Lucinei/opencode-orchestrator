"""Exercício da CLI append-ext-registry-v1.py (FM-V-08).

Evidência de implementação (não apenas existência): exercita happy path
(append/dry-run em registry temporário), caso de erro de validação (evento
inválido) e diagnóstico de validador ausente, confirmando exit code e payload
JSON. Determinístico, sem rede, sem shell=True. O validador é resolvido
explicitamente via `--validator` para não depender de `~/.opencode`.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "append-ext-registry-v1.py"
REPO_VALIDATOR = REPO_ROOT / "scripts" / "validate-ext-registry.py"
FIXTURE_VALID = REPO_ROOT / "tests" / "fixtures" / "ext-registry" / "valid.jsonl"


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
    assert REPO_VALIDATOR.is_file(), f"validador ausente: {REPO_VALIDATOR}"
    assert FIXTURE_VALID.is_file(), f"fixture ausente: {FIXTURE_VALID}"


def test_append_ext_registry_dry_run_happy_path_fm_v_08(tmp_path: Path) -> None:
    """FM-V-08: dry-run com evento válido retorna ok sem escrever no registry."""
    _require_runtime_deps()
    event = _load_valid_event()
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(event, ensure_ascii=False), encoding="utf-8")
    registry = tmp_path / "registry.jsonl"
    registry.write_text("", encoding="utf-8")

    r = _run(
        [
            "--event",
            str(event_path),
            "--registry",
            str(registry),
            "--validator",
            str(REPO_VALIDATOR),
            "--dry-run",
        ]
    )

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

    r = _run(
        [
            "--event",
            str(event_path),
            "--registry",
            str(registry),
            "--validator",
            str(REPO_VALIDATOR),
        ]
    )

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

    r = _run(
        [
            "--event",
            str(event_path),
            "--registry",
            str(registry),
            "--validator",
            str(REPO_VALIDATOR),
        ]
    )

    assert r.returncode != 0, r.stdout + r.stderr
    payload = json.loads(r.stdout)
    assert payload.get("ok") is False
    assert payload.get("error") == "validation_failed"
    # Não deve escrever no registry.
    assert registry.read_text(encoding="utf-8") == ""


def test_append_ext_registry_validator_not_found(tmp_path: Path) -> None:
    """Validador ausente: script falha com diagnóstico (validator_not_found)."""
    _require_runtime_deps()
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    copied_script = scripts_dir / "append-ext-registry-v1.py"
    shutil.copy2(SCRIPT, copied_script)

    home_dir = tmp_path / "home"
    home_dir.mkdir(parents=True, exist_ok=True)
    nohome_dir = tmp_path / "nohome"
    nohome_dir.mkdir(parents=True, exist_ok=True)

    nonexistent_validator = tmp_path / "nonexistent-validator.py"
    event = _load_valid_event()
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(event, ensure_ascii=False), encoding="utf-8")
    registry = tmp_path / "registry.jsonl"
    registry.write_text("", encoding="utf-8")

    env = {
        **os.environ,
        "HOME": str(home_dir),
        "OPENCODE_HOME": str(nohome_dir),
    }

    r = subprocess.run(
        [
            sys.executable,
            str(copied_script),
            "--event",
            str(event_path),
            "--registry",
            str(registry),
            "--validator",
            str(nonexistent_validator),
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        check=False,
    )

    assert r.returncode == 1, r.stdout + r.stderr
    payload = json.loads(r.stdout)
    assert payload.get("ok") is False
    assert payload.get("error") == "validator_not_found"
    tried = payload.get("tried_paths")
    assert isinstance(tried, list) and tried
    assert str(nonexistent_validator) in tried
    # Nada deve ter sido apendado.
    assert registry.read_text(encoding="utf-8") == ""
