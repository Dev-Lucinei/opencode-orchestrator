"""Smoke tests (pytest) para a camada determinística FSM (S3 anti-drift).

Exercita o executor consultável (report-only) sem promover enforcement.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DET = ROOT / "scripts" / "deterministic"
sys.path.insert(0, str(DET))

from orchestrator_fsm import FSM, Ctx  # noqa: E402
from contract_loader import load_fsm_contract  # noqa: E402


def test_fsm_states_and_happy_path_transition():
    fsm = FSM()
    ok = fsm.event("classify", Ctx(evidence_status="current"))
    assert ok is True
    assert fsm.state == "F_CTX"


def test_fsm_blocks_invalid_transition():
    fsm = FSM()
    ok = fsm.event("dispatch", Ctx())
    assert ok is False
    assert fsm.state == "F_IN"


def test_contract_loads_and_has_expected_shape():
    c = load_fsm_contract(ROOT / "contracts" / "fsm.v1.json")
    assert c["schema_version"] == "fsm.v1"
    assert c["states"] == ["F_IN", "F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"]
    assert len(c["transitions"]) >= 11


def test_fsm_cli_smoke():
    cmd = [
        sys.executable,
        str(DET / "fsm_cli.py"),
        "--event", "classify",
        "--state", "F_IN",
        "--ctx", '{"evidence_status":"current"}',
    ]
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    payload = json.loads(r.stdout)
    assert payload["ok"] is True
    assert payload["to"] == "F_CTX"
