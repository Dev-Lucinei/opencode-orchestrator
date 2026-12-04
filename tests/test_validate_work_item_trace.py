"""Testes para validação de Work Item Trace v1 (S6, extensão compatível DP-4)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "validate-contract-schemas.py"
SCHEMA = REPO_ROOT / "schemas" / "work-item-trace.v1.schema.json"
PILOT = REPO_ROOT / "docs" / "proposals" / "pilots" / "s1-work-item-trace.v1.json"


def run_validate(input_path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--type", "work-item-trace", "--input", str(input_path), "--json"],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_ROOT,
    )


def base_trace() -> dict:
    return {
        "schema_version": "work-item-trace.v1",
        "trace_id": "trace-test-v1",
        "work_item": {"id": "WI-1", "title": "Teste", "type": "task"},
        "flow": {"name": "f", "entrypoint": "e", "objective": "o"},
        "classification": {
            "normative": "[LACUNA]",
            "verifiable": "cmd",
            "runtime_enforced": "[LACUNA runtime]",
        },
        "steps": [
            {
                "id": "S1",
                "name": "passo",
                "status": "done",
                "evidence_refs": [{"kind": "cmd", "value": "python3 -m pytest -q"}],
            }
        ],
        "summary": {
            "status": "done",
            "outcome": "ok",
            "evidence_refs": [{"kind": "file", "value": "README.md"}],
            "limitations": ["[LACUNA processual] limite"],
        },
        "refs": {
            "typed_evidence_spec": {"kind": "file", "value": "references/evidencia-tipificada.md"},
            "dp4_contract": {"kind": "file", "value": "references/contrato-resumo-subagentes.md"},
        },
    }


def test_pilot_example_is_valid():
    assert PILOT.exists(), f"pilot ausente: {PILOT}"
    r = run_validate(PILOT)
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["ok"] is True
    assert data["schema"]["loaded"] is True
    assert data["schema"]["path"].endswith("work-item-trace.v1.schema.json")


def test_schema_file_exists():
    assert SCHEMA.exists()
    obj = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert obj["title"] == "WorkItemTraceV1"
    assert obj["properties"]["schema_version"]["const"] == "work-item-trace.v1"


def test_minimal_valid_trace(tmp_path):
    p = tmp_path / "trace.json"
    p.write_text(json.dumps(base_trace()), encoding="utf-8")
    r = run_validate(p)
    assert r.returncode == 0, r.stdout + r.stderr


def test_missing_required_field_fails(tmp_path):
    obj = base_trace()
    del obj["summary"]
    p = tmp_path / "trace.json"
    p.write_text(json.dumps(obj), encoding="utf-8")
    r = run_validate(p)
    assert r.returncode != 0
    data = json.loads(r.stdout)
    assert any("$.summary" in e for e in data["errors"])


def test_invalid_typed_ref_kind_fails(tmp_path):
    obj = base_trace()
    obj["summary"]["evidence_refs"] = [{"kind": "BAD KIND", "value": "x"}]
    p = tmp_path / "trace.json"
    p.write_text(json.dumps(obj), encoding="utf-8")
    r = run_validate(p)
    assert r.returncode != 0
    data = json.loads(r.stdout)
    assert any("kind" in e for e in data["errors"])


def test_unknown_top_level_field_fails(tmp_path):
    obj = base_trace()
    obj["unexpected"] = True
    p = tmp_path / "trace.json"
    p.write_text(json.dumps(obj), encoding="utf-8")
    r = run_validate(p)
    assert r.returncode != 0
    data = json.loads(r.stdout)
    assert any("unknown fields" in e for e in data["errors"])


def test_summary_evidence_refs_cannot_be_empty(tmp_path):
    obj = base_trace()
    obj["summary"]["evidence_refs"] = []
    p = tmp_path / "trace.json"
    p.write_text(json.dumps(obj), encoding="utf-8")
    r = run_validate(p)
    assert r.returncode != 0
    data = json.loads(r.stdout)
    assert any("evidence_refs" in e for e in data["errors"])


def test_invalid_status_fails(tmp_path):
    obj = base_trace()
    obj["summary"]["status"] = "completed"
    p = tmp_path / "trace.json"
    p.write_text(json.dumps(obj), encoding="utf-8")
    r = run_validate(p)
    assert r.returncode != 0
    data = json.loads(r.stdout)
    assert any("summary.status" in e for e in data["errors"])