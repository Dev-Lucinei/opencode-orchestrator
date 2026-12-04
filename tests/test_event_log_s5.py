"""Testes determinísticos para Event Log Geral repo-local (S5).

Cobertura: schema/validação, idempotência por event_id, corrupção, replay,
concorrência com lock. Domínio separado do EXT registry.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = REPO_ROOT / "scripts" / "validate-event-log.py"
APPEND = REPO_ROOT / "scripts" / "append-event-log.py"
SCHEMA = REPO_ROOT / "schemas" / "event-log-event.v1.schema.json"


def load_validator():
    spec = importlib.util.spec_from_file_location("validate_event_log", VALIDATOR)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def load_append():
    spec = importlib.util.spec_from_file_location("append_event_log", APPEND)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def vmod():
    return load_validator()


@pytest.fixture(scope="module")
def amod():
    return load_append()


def mk_event(event_id: str = "evt-00000001", **overrides):
    e = {
        "schema_version": "event-log.v1",
        "event_id": event_id,
        "ts": "2026-12-04T12:00:00Z",
        "actor": {"kind": "agent", "id": "code-implementer"},
        "event_type": "task.updated",
        "entity": {"kind": "task", "id": "S5"},
        "payload": {"status": "in_progress"},
        "redaction": {"status": "none"},
    }
    e.update(overrides)
    return e


def run_validator(input_path: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), "--input", str(input_path), *extra],
        capture_output=True,
        text=True,
        check=False,
    )


def run_append(event: dict, log_path: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(APPEND), "--stdin", "--log", str(log_path), *extra],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        check=False,
    )


# --- schema/artifact sanity ---


def test_schema_file_exists_and_is_valid_json():
    assert SCHEMA.exists()
    obj = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert obj.get("properties", {}).get("schema_version", {}).get("const") == "event-log.v1"
    assert "event_id" in obj.get("required", [])


def test_validator_accepts_valid_event(vmod):
    errs = vmod.validate_event(mk_event(), 1, strict=True)
    assert errs == []


def test_validator_rejects_missing_required(vmod):
    e = mk_event()
    del e["event_type"]
    errs = vmod.validate_event(e, 1, strict=True)
    assert any(x.code == "MISSING_FIELD" for x in errs)


def test_validator_rejects_additional_property_strict(vmod):
    e = mk_event(unexpected="x")
    errs = vmod.validate_event(e, 1, strict=True)
    assert any(x.code == "ADDITIONAL_PROPERTY" for x in errs)


def test_validator_rejects_invalid_event_id(vmod):
    errs = vmod.validate_event(mk_event(event_id="bad id"), 1, strict=True)
    assert any(x.code == "EVENT_ID" for x in errs)


def test_validator_redaction_partial_requires_fields(vmod):
    e = mk_event(redaction={"status": "partial"})
    errs = vmod.validate_event(e, 1, strict=True)
    assert any(x.code == "REDACTION_FIELDS" for x in errs)


# --- replay / corruption ---


def test_replay_valid_log(tmp_path):
    log = tmp_path / "log.jsonl"
    events = [mk_event(f"evt-{i:08d}", ts=f"2026-12-04T12:00:0{i}Z") for i in range(3)]
    log.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events), encoding="utf-8")
    r = run_validator(log, "--strict")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["ok"] is True
    assert data["total_lines"] == 3


def test_corruption_invalid_json_detected(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text(json.dumps(mk_event("evt-00000001")) + "\n" + "{broken\n", encoding="utf-8")
    r = run_validator(log)
    assert r.returncode == 1
    data = json.loads(r.stdout)
    assert any(err["code"] == "JSON" for err in data["errors"])


def test_corruption_non_object_line_detected(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text(json.dumps(mk_event("evt-00000001")) + "\n" + json.dumps([1, 2, 3]) + "\n", encoding="utf-8")
    r = run_validator(log)
    assert r.returncode == 1
    data = json.loads(r.stdout)
    assert any(err["code"] == "TYPE" for err in data["errors"])


def test_replay_detects_duplicate_event_id(tmp_path):
    log = tmp_path / "log.jsonl"
    e = mk_event("evt-dupe0001")
    log.write_text(json.dumps(e) + "\n" + json.dumps(e) + "\n", encoding="utf-8")
    r = run_validator(log)
    assert r.returncode == 1
    data = json.loads(r.stdout)
    assert any(err["code"] == "DUP_EVENT_ID" for err in data["errors"])


# --- idempotency / append ---


def test_append_rejects_duplicate_event_id(tmp_path):
    log = tmp_path / "log.jsonl"
    e = mk_event("evt-idem0001")
    r1 = run_append(e, log, "--strict")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    r2 = run_append(e, log, "--strict")
    assert r2.returncode == 1
    data = json.loads(r2.stdout)
    assert data["error"] == "duplicate_event_id"


def test_append_rejects_malformed_existing_log(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text("{not-json\n", encoding="utf-8")
    r = run_append(mk_event("evt-afterbad"), log)
    assert r.returncode == 1
    data = json.loads(r.stdout)
    assert data["error"] == "malformed_existing_log"


def test_append_dry_run_does_not_write(tmp_path):
    log = tmp_path / "log.jsonl"
    e = mk_event("evt-dryrun01")
    r = run_append(e, log, "--dry-run")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["ok"] is True
    assert data["dry_run"] is True
    assert not log.exists() or log.read_text(encoding="utf-8") == ""


def test_append_atomic_creates_parent_and_appends(tmp_path):
    log = tmp_path / "nested" / "dir" / "log.jsonl"
    e = mk_event("evt-nested01")
    r = run_append(e, log)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    assert json.loads(lines[0])["event_id"] == "evt-nested01"


# --- concurrency ---


def _append_subprocess(event: dict, log_path: Path) -> tuple[int, dict]:
    r = run_append(event, log_path, "--strict")
    try:
        data = json.loads(r.stdout)
    except Exception:
        data = {"raw": r.stdout, "stderr": r.stderr}
    return r.returncode, data


def test_concurrency_distinct_event_ids_no_loss(tmp_path):
    log = tmp_path / "concurrent.jsonl"
    log.write_text("", encoding="utf-8")
    events = [mk_event(f"evt-conc-{i:03d}", ts=f"2026-12-04T12:00:{i:02d}Z") for i in range(20)]

    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(lambda e: _append_subprocess(e, log), events))

    codes = [c for c, _ in results]
    assert all(c == 0 for c in codes), results

    lines = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 20
    ids = [json.loads(ln)["event_id"] for ln in lines]
    assert len(ids) == len(set(ids))
    assert set(ids) == {f"evt-conc-{i:03d}" for i in range(20)}

    # replay/validation after concurrency
    r = run_validator(log, "--strict")
    assert r.returncode == 0, r.stdout + r.stderr


def test_concurrency_same_event_id_exactly_once(tmp_path):
    log = tmp_path / "idem-concurrent.jsonl"
    log.write_text("", encoding="utf-8")
    event = mk_event("evt-race-0001")

    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(lambda _: _append_subprocess(dict(event), log), range(12)))

    success = [d for c, d in results if c == 0 and d.get("ok") is True]
    dupes = [d for c, d in results if c == 1 and d.get("error") == "duplicate_event_id"]
    assert len(success) == 1, results
    assert len(dupes) == 11, results

    lines = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    assert json.loads(lines[0])["event_id"] == "evt-race-0001"


# --- optional fields / strict mode ---


def test_validator_accepts_optional_fields(vmod):
    e = mk_event(
        severity="audit",
        correlation_id="corr-001",
        causation_id="cause-001",
        retention={"class": "standard", "until": "2027-01-01T00:00:00Z", "policy_ref": "docs/event-log-spec.md"},
        refs=[{"kind": "task", "value": "S5"}],
        notes="ok",
        redaction={"status": "redacted", "redacted_fields": ["payload.secret"], "policy": "mask"},
    )
    errs = vmod.validate_event(e, 1, strict=True)
    assert errs == []


def test_validator_non_strict_allows_extra_root_field(vmod):
    e = mk_event(extra_field="ignored")
    errs = vmod.validate_event(e, 1, strict=False)
    assert not any(x.code == "ADDITIONAL_PROPERTY" for x in errs)


def test_cli_validator_stdin(tmp_path):
    e = mk_event("evt-stdin001")
    r = subprocess.run(
        [sys.executable, str(VALIDATOR), "--input", "-", "--strict"],
        input=json.dumps(e) + "\n",
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["ok"] is True


def test_append_then_validate_replay(tmp_path):
    log = tmp_path / "events.jsonl"
    for i in range(3):
        r = run_append(mk_event(f"evt-seq-{i}", ts=f"2026-12-04T10:00:0{i}Z"), log, "--strict")
        assert r.returncode == 0, r.stdout + r.stderr
    rv = run_validator(log, "--strict")
    assert rv.returncode == 0, rv.stdout + rv.stderr
    assert json.loads(rv.stdout)["total_lines"] == 3
