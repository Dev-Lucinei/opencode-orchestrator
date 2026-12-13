"""Testes F3 — Wrapper report-only/audit (M6/M8)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "gate-wrapper-f3.py"
CONTRACT = ROOT / "contracts" / "control-plane-f3.json"
CATALOG = ROOT / "contracts" / "enforcement-points-f2.json"


def run_wrapper(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )


def write_obs(tmp_path: Path, name: str, payload: str) -> str:
    p = tmp_path / name
    p.write_text(payload, encoding="utf-8")
    return str(p)


def last_json_line(stdout: str) -> dict:
    lines = [ln for ln in stdout.splitlines() if ln.startswith("{")]
    assert lines, stdout
    return json.loads(lines[-1])


# ---- Critério 1: report-only não bloqueia ----


def test_report_only_violation_is_non_blocking(tmp_path: Path):
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps(
            {
                "gate": "F1-gate-result-v1",
                "decision": "blocked",
                "reason_code": "missing_required:episode_id",
            }
        ),
    )
    log = str(tmp_path / "trail.jsonl")
    r = run_wrapper("--input", obs, "--log", log, "--now", "2026-12-13T12:00:00+00:00")
    assert r.returncode == 0, r.stdout + r.stderr
    out = last_json_line(r.stdout)
    assert out["ok"] is True
    assert out["blocking"] is False
    assert out["exit_code"] == 0
    assert out["mode"] == "report-only"
    assert out["decision"] == "blocked"
    # registro/audiência gerado
    trail = [json.loads(ln) for ln in Path(log).read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(trail) == 1
    assert trail[0]["gate"] == "F1-gate-result-v1"
    assert trail[0]["decision"] == "blocked"
    assert trail[0]["exit_code"] == 0
    assert "OK gate-wrapper-f3" in r.stdout


def test_report_only_pass_exit_0(tmp_path: Path):
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps({"gate": "F1-gate-result-v1", "decision": "pass", "reason_code": "all_ok"}),
    )
    r = run_wrapper("--input", obs)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK gate-wrapper-f3" in r.stdout


# ---- Critério 2: métricas coletadas e demonstráveis ----


def test_metrics_collected_in_artifact(tmp_path: Path):
    obs_blocked = write_obs(
        tmp_path,
        "obs-blocked.json",
        json.dumps({"gate": "F1-gate-result-v1", "decision": "blocked", "reason_code": "r1"}),
    )
    obs_pass = write_obs(
        tmp_path,
        "obs-pass.json",
        json.dumps({"gate": "F1-gate-result-v1", "decision": "pass", "reason_code": "r2"}),
    )
    log = str(tmp_path / "trail.jsonl")
    metrics_out = str(tmp_path / "metrics.json")
    r1 = run_wrapper("--input", obs_blocked, "--log", log, "--metrics-out", metrics_out, "--now", "2026-12-13T12:00:00+00:00")
    r2 = run_wrapper("--input", obs_pass, "--log", log, "--metrics-out", metrics_out, "--now", "2026-12-13T12:00:01+00:00")
    assert r1.returncode == 0 and r2.returncode == 0, r1.stdout + r2.stdout

    artifact = json.loads(Path(metrics_out).read_text(encoding="utf-8"))
    assert artifact["gate"] == "F1-gate-result-v1"
    m = artifact["metrics"]
    assert m["evaluations"] == 2
    assert m["blocked"] == 1
    assert m["pass"] == 1
    assert m["last_ts"] == "2026-12-13T12:00:01+00:00"

    # métricas também são demonstráveis na saída do comando
    out = last_json_line(r2.stdout)
    assert out["metrics"]["evaluations"] == 2
    assert out["metrics"]["blocked"] == 1


def test_metrics_out_without_log_counts_single_event(tmp_path: Path):
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps({"gate": "F1-counter-store-v1", "decision": "blocked", "reason_code": "r"}),
    )
    metrics_out = str(tmp_path / "m.json")
    r = run_wrapper("--input", obs, "--metrics-out", metrics_out)
    assert r.returncode == 0, r.stdout + r.stderr
    m = json.loads(Path(metrics_out).read_text(encoding="utf-8"))["metrics"]
    assert m["evaluations"] == 1 and m["blocked"] == 1


# ---- Modo block (caminho canônico): violação => exit 2, sem side-effect ----


def test_block_mode_violation_exit_2(tmp_path: Path):
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps({"gate": "F2-command-policy", "decision": "blocked", "reason_code": "deny_default"}),
    )
    log = str(tmp_path / "trail.jsonl")
    r = run_wrapper("--input", obs, "--log", log, "--now", "2026-12-13T12:00:00+00:00")
    assert r.returncode == 2, r.stdout + r.stderr
    out = last_json_line(r.stdout)
    assert out["blocking"] is True and out["exit_code"] == 2
    assert out["side_effect"] == "none"
    assert "BLOCKED gate-wrapper-f3" in r.stdout
    assert "VIOLATION" in r.stderr
    # trilha de auditoria registrada (único efeito colateral explícito)
    assert Path(log).is_file()


def test_block_mode_pass_exit_0(tmp_path: Path):
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps({"gate": "F2-command-policy", "decision": "pass", "reason_code": "allowlisted"}),
    )
    r = run_wrapper("--input", obs)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK gate-wrapper-f3" in r.stdout


def test_disabled_gate_violation_non_blocking(tmp_path: Path):
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps({"gate": "F1-class-c-approval-v2", "decision": "blocked", "reason_code": "missing_approval"}),
    )
    r = run_wrapper("--input", obs)
    assert r.returncode == 0, r.stdout + r.stderr
    out = last_json_line(r.stdout)
    assert out["mode"] == "disabled" and out["blocking"] is False


# ---- Exit 3: erro/malformado (nunca PASS) ----


def test_error_decision_exit_3_even_in_report_only(tmp_path: Path):
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps({"gate": "F1-gate-result-v1", "decision": "error", "reason_code": "internal_error"}),
    )
    r = run_wrapper("--input", obs)
    assert r.returncode == 3, r.stdout + r.stderr
    assert "ERROR gate-wrapper-f3" in r.stdout


def test_malformed_json_exit_3(tmp_path: Path):
    obs = write_obs(tmp_path, "obs.json", "{broken")
    r = run_wrapper("--input", obs)
    assert r.returncode == 3
    assert "ERROR" in r.stderr


def test_missing_gate_field_exit_3(tmp_path: Path):
    obs = write_obs(tmp_path, "obs.json", json.dumps({"decision": "pass", "reason_code": "x"}))
    r = run_wrapper("--input", obs)
    assert r.returncode == 3
    assert "gate" in r.stderr


def test_invalid_decision_exit_3(tmp_path: Path):
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps({"gate": "F1-gate-result-v1", "decision": "block", "reason_code": "x"}),
    )
    r = run_wrapper("--input", obs)
    assert r.returncode == 3
    assert "decision" in r.stderr


def test_missing_reason_exit_3(tmp_path: Path):
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps({"gate": "F1-gate-result-v1", "decision": "pass"}),
    )
    r = run_wrapper("--input", obs)
    assert r.returncode == 3
    assert "reason_code" in r.stderr


def test_exit_code_mismatch_exit_3(tmp_path: Path):
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps(
            {
                "gate": "F1-gate-result-v1",
                "decision": "pass",
                "reason_code": "x",
                "exit_code": 2,
            }
        ),
    )
    r = run_wrapper("--input", obs)
    assert r.returncode == 3
    assert "exit_code" in r.stderr


def test_gate_without_control_plane_entry_exit_3(tmp_path: Path):
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    data["entries"] = [e for e in data["entries"] if e["gate"] != "F1-gate-result-v1"]
    contract = tmp_path / "contract.json"
    contract.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps({"gate": "F1-gate-result-v1", "decision": "pass", "reason_code": "x"}),
    )
    r = run_wrapper("--input", obs, "--contract", str(contract))
    assert r.returncode == 3
    assert "control plane" in r.stderr


def test_gate_without_catalog_enforcement_point_exit_3(tmp_path: Path):
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    cat["gates"] = [g for g in cat["gates"] if g["gate_name"] != "F1-gate-result-v1"]
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
    obs = write_obs(
        tmp_path,
        "obs.json",
        json.dumps({"gate": "F1-gate-result-v1", "decision": "pass", "reason_code": "x"}),
    )
    r = run_wrapper("--input", obs, "--catalog", str(catalog))
    assert r.returncode == 3
    assert "enforcement_point" in r.stderr


# ---- Semântica declarada ----


def test_wrapper_does_not_claim_physical_bypass_block():
    """M6: o wrapper mantém [LACUNA runtime] — não afirma impedimento físico."""
    text = SCRIPT.read_text(encoding="utf-8")
    assert "[LACUNA runtime]" in text
    assert "NÃO executa" in text or "nao executa" in text.lower()
