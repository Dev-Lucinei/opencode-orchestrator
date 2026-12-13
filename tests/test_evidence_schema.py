"""Teste de fixture do schema evidence.v1 (decisão B/I9)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMA = REPO_ROOT / "schemas" / "evidence.v1.schema.json"
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "evidence" / "evidence-v1-smoke-pass.json"
VALIDATOR = REPO_ROOT / "scripts" / "validate-contract-schemas.py"


def test_evidence_schema_is_well_formed_json():
    obj = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert obj.get("$id", "").endswith("evidence.v1.schema.json")
    assert obj.get("title")
    assert obj.get("properties", {}).get("schema_version", {}).get("const") == "evidence.v1"
    # seam de captura exigido (I9)
    assert "captured_at" in obj.get("required", [])
    assert "captured_at" in obj.get("properties", {})


def test_evidence_fixture_matches_minimum_shape():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    required = schema["required"]
    for k in required:
        assert k in fixture, f"fixture sem campo obrigatório: {k}"
    assert fixture["schema_version"] == "evidence.v1"
    assert fixture["result"] in {"pass", "fail", "blocked"}
    assert isinstance(fixture["no_external_submit"], bool)
    assert isinstance(fixture["steps"], list) and fixture["steps"]
    assert fixture["target"]["fingerprint_real_ou_lacuna"]
    # seam presente
    assert fixture["captured_at"]


def test_evidence_fixture_passes_contract_validator_cli():
    cmd = [sys.executable, str(VALIDATOR), "--type", "evidence", "--input", str(FIXTURE), "--json"]
    r = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["ok"] is True
    assert data["schema"]["loaded"] is True
    assert data["schema"]["path"].endswith("evidence.v1.schema.json")
