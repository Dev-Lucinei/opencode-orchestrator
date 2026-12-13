import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate-fsm-contract.py"
CONTRACT = ROOT / "contracts" / "fsm.v1.json"
SCHEMA = ROOT / "schemas" / "fsm.v1.schema.json"
FSM_SOT = ROOT / "references" / "fsm-orchestrator.md"
BUDGET_SOT = ROOT / "references" / "orcamento-contexto-adaptativo.md"


def run(args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_validate_fsm_contract_real_contract_passes():
    r = run([
        "--contract", str(CONTRACT),
        "--schema", str(SCHEMA),
        "--fsm-sot", str(FSM_SOT),
        "--budget-sot", str(BUDGET_SOT),
    ])
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "OK validate-fsm-contract" in r.stdout


def test_validate_fsm_contract_detects_invalid_contract(tmp_path=None):
    import tempfile, os
    bad = json.loads(CONTRACT.read_text(encoding="utf-8"))
    bad["states"] = ["F_IN", "F_CTX"]  # invalido
    td = Path(tempfile.mkdtemp())
    p = td / "bad.json"
    p.write_text(json.dumps(bad), encoding="utf-8")
    r = run([
        "--contract", str(p),
        "--schema", str(SCHEMA),
        "--fsm-sot", str(FSM_SOT),
        "--budget-sot", str(BUDGET_SOT),
    ])
    out = r.stdout + r.stderr
    assert r.returncode == 1, out
    assert "FAIL validate-fsm-contract" in out


def test_validate_fsm_contract_detects_drift(tmp_path=None):
    import tempfile
    drift = json.loads(CONTRACT.read_text(encoding="utf-8"))
    # drift mínimo: muda max P9 sem atualizar SoT
    drift["episode_budget_p9"]["max"] = 99
    td = Path(tempfile.mkdtemp())
    p = td / "drift.json"
    p.write_text(json.dumps(drift), encoding="utf-8")
    r = run([
        "--contract", str(p),
        "--schema", str(SCHEMA),
        "--fsm-sot", str(FSM_SOT),
        "--budget-sot", str(BUDGET_SOT),
    ])
    out = r.stdout + r.stderr
    assert r.returncode == 1, out
    assert "episode_budget_p9.max" in out


def test_fsm_sot_precedence_p0_p5_monotonic():
    """Guarda anti-regressao: secao 4.4 deve manter precedencia P0..P5 monotonicamente (I2)."""
    import re
    text = FSM_SOT.read_text(encoding="utf-8")
    items = re.findall(r"^\d+\.\s+\*\*`P(\d+)`", text, flags=re.MULTILINE)
    assert items == ["0", "1", "2", "3", "4", "5"], (
        f"precedencia 4.4 nao monotonic/canonica: P{items} (esperado P0..P5 em ordem)"
    )
