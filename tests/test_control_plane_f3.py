"""Testes F3 — Control Plane de promoção (M8/V2-R3)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate-control-plane-f3.py"
CONTRACT = ROOT / "contracts" / "control-plane-f3.json"
CATALOG = ROOT / "contracts" / "enforcement-points-f2.json"
RUNBOOK = ROOT / "docs" / "RUNBOOK-F3-WRAPPER-CONTROL-PLANE.md"

REQUIRED_FIELDS = [
    "path",
    "gate",
    "mode",
    "window",
    "source_log",
    "fp_definition",
    "fp_count",
    "fp_denominador",
    "latencia_p50_ms",
    "latencia_p95_ms",
    "owner",
    "aprovador",
    "decisão",
    "evidência",
]


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )


def write_contract(data: dict) -> str:
    fd, path = tempfile.mkstemp(suffix=".json")
    with open(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)
    return path


def entry_by_gate(data: dict, gate: str) -> dict:
    for e in data["entries"]:
        if e["gate"] == gate:
            return e
    raise AssertionError(f"entrada ausente: {gate}")


def test_shipped_contract_valid():
    r = run_cli("--contract", str(CONTRACT), "--catalog", str(CATALOG))
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "OK control-plane-f3" in out


def test_schema_fields_match_m8_exactly():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert data["required_fields"] == REQUIRED_FIELDS
    for e in data["entries"]:
        assert set(e.keys()) == set(REQUIRED_FIELDS), e["gate"]


def test_exit_codes_m4():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert set(data["exit_codes"].keys()) == {"0", "2", "3"}


def test_wrapper_gate_registered_in_catalog_with_enforcement_point():
    """M6: enforcement_point do wrapper registrado no catálogo (M4)."""
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    wrapper = [g for g in cat["gates"] if g["gate_name"] == "F3-gate-wrapper"]
    assert wrapper, "F3-gate-wrapper ausente do catálogo F2"
    g = wrapper[0]
    assert g["enforcement_point"]
    assert g["owner_script"] == "scripts/gate-wrapper-f3.py"
    assert g["mode_expected"] == "report-only"
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert data["wrapper_gate"]["enforcement_point"] == g["enforcement_point"]


def test_non_critical_report_only_accepted():
    """Caso negativo (aceita): gate não-crítico em report-only no caminho canônico."""
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    e = entry_by_gate(data, "F1-gate-result-v1")
    assert e["mode"] == "report-only"
    assert "F1-gate-result-v1" not in data["critical_gates"]
    r = run_cli("--contract", str(CONTRACT), "--catalog", str(CATALOG))
    assert r.returncode == 0, r.stdout + r.stderr


def test_critical_block_accepted():
    """Caso aceito: gate crítico em block (RC-B-approval / F2-command-policy)."""
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert data["critical_gates"]["RC-B-approval"] == "class-c"
    assert entry_by_gate(data, "RC-B-approval")["mode"] == "block"
    r = run_cli("--contract", str(CONTRACT), "--catalog", str(CATALOG))
    assert r.returncode == 0, r.stdout + r.stderr


def test_critical_report_only_rejected_exit_2():
    """Caso positivo (rejeita): gate crítico em report-only no caminho canônico."""
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    data["critical_gates"]["F1-gate-result-v1"] = "class-c"
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "crítico" in r.stderr and "report-only" in r.stderr
        assert "INVALID" in r.stdout
    finally:
        Path(path).unlink(missing_ok=True)


def test_critical_report_only_rejected_for_security_class():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    data["critical_gates"]["F1-counter-store-v1"] = "seguranca"
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "seguranca" in r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_promotion_without_approver_rejected():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    e = entry_by_gate(data, "F1-gate-result-v1")
    e["decisão"] = "promover"
    e["mode"] = "block"
    e["window"] = "2026-12-06/2026-12-13"
    e["source_log"] = "/tmp/opencode/f3-demo/trail.jsonl"
    e["fp_definition"] = "bloqueio sem violação real"
    e["fp_count"] = 0
    e["fp_denominador"] = 12
    e["latencia_p50_ms"] = 5.0
    e["latencia_p95_ms"] = 11.0
    # aprovador permanece null -> deve rejeitar
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "aprovador" in r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_promotion_with_incomplete_evidence_rejected():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    e = entry_by_gate(data, "F1-gate-result-v1")
    e["decisão"] = "promover"
    e["mode"] = "block"
    e["aprovador"] = "lucinei ( Classe C )"
    # window/source_log/fp/latencia continuam null -> deve rejeitar
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "evidência incompleta" in r.stderr
        assert "window" in r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_promotion_complete_accepted():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    e = entry_by_gate(data, "F1-gate-result-v1")
    e["decisão"] = "promover"
    e["mode"] = "block"
    e["window"] = "2026-12-06/2026-12-13"
    e["source_log"] = "/tmp/opencode/f3-demo/trail.jsonl"
    e["fp_definition"] = "bloqueio sem violação real"
    e["fp_count"] = 0
    e["fp_denominador"] = 12
    e["latencia_p50_ms"] = 5.0
    e["latencia_p95_ms"] = 11.0
    e["aprovador"] = "lucinei ( Classe C )"
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 0, r.stdout + r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_mode_change_without_promotion_decision_rejected():
    """Sair de report-only (catálogo) para block sem decisão=promover => exit 2."""
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    e = entry_by_gate(data, "F1-transition-gate-v1")
    e["mode"] = "block"  # decisão permanece "manter"
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "promover" in r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_disabled_requires_disabled_decision():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    e = entry_by_gate(data, "F1-class-c-approval-v2")
    assert e["mode"] == "disabled" and e["decisão"] == "desabilitar"
    e["decisão"] = "manter"
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "desabilitar" in r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_critical_class_c_gate_not_report_only():
    """M8: nenhum gate Classe C/segurança/secret-scan/write-scope fica report-only."""
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    for gate, cls in data["critical_gates"].items():
        e = entry_by_gate(data, gate)
        assert e["mode"] in ("block", "disabled"), f"{gate} ({cls}) em {e['mode']}"


def test_coverage_report_only_catalog_gates_have_entry():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    data["entries"] = [e for e in data["entries"] if e["gate"] != "F1-counter-store-v1"]
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "observação silenciosa" in r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_critical_gate_without_entry_rejected():
    """Revisão PR #30 item b: gate em critical_gates, no catálogo, mas sem
    entrada em entries => exit 2 citando o gate faltante (M8: sem observação)."""
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert "RC-B-approval" in data["critical_gates"]
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    rc_b = [g for g in cat["gates"] if g["gate_name"] == "RC-B-approval"]
    assert rc_b and rc_b[0]["mode_expected"] == "enforcing"  # não é o caso report-only
    data["entries"] = [e for e in data["entries"] if e["gate"] != "RC-B-approval"]
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "critical_gates: gate RC-B-approval sem entrada em entries" in r.stderr
        assert "INVALID" in r.stdout
    finally:
        Path(path).unlink(missing_ok=True)


def test_gate_not_in_catalog_rejected():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    e = entry_by_gate(data, "F1-gate-result-v1")
    e["gate"] = "gate-fantasma"
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "catálogo" in r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_path_mismatch_rejected():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    e = entry_by_gate(data, "F1-gate-result-v1")
    e["path"] = "scripts/outro.py"
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "owner_script" in r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_missing_required_field_rejected():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    del entry_by_gate(data, "F1-counter-store-v1")["owner"]
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "owner" in r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_invalid_critical_class_rejected():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    data["critical_gates"]["F1-gate-result-v1"] = "super-critico"
    path = write_contract(data)
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "classe inválida" in r.stderr
    finally:
        Path(path).unlink(missing_ok=True)


def test_malformed_contract_exit_3():
    fd, path = tempfile.mkstemp(suffix=".json")
    with open(fd, "w", encoding="utf-8") as fh:
        fh.write("{broken")
    try:
        r = run_cli("--contract", path, "--catalog", str(CATALOG))
        assert r.returncode == 3
    finally:
        Path(path).unlink(missing_ok=True)


def test_missing_catalog_exit_3():
    r = run_cli("--contract", str(CONTRACT), "--catalog", "/tmp/opencode/f3-demo/nao-existe.json")
    assert r.returncode == 3


def test_runbook_v2_r8_minimum_fields():
    """V2-R8: runbook mínimo versionado da F3 em docs/."""
    assert RUNBOOK.is_file(), f"runbook ausente: {RUNBOOK}"
    text = RUNBOOK.read_text(encoding="utf-8")
    required = [
        "Propósito",
        "Pré-req",
        "Comandos",
        "Stop",
        "Artefatos",
        "Owner",
        "Rollback",
        "Simulação",
    ]
    for section in required:
        assert section.lower() in text.lower(), f"seção ausente no runbook: {section}"
