"""Testes para scripts/generate-operational-snapshot.py (T1/F1).

Cobre: canonical determinístico, mapping de adapters (inclui NOT_READY com exit 0),
--check no-write/missing-target, redaction/truncation e ausência de generated_at.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "generate-operational-snapshot.py"


def _load_module(name: str = "generate_operational_snapshot_under_test"):
    loader = importlib.machinery.SourceFileLoader(name, str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


def run_cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(cwd) if cwd else None,
    )


def test_canonical_is_deterministic_same_input_same_bytes():
    m = _load_module("gen_snap_canonical")
    obj = {"b": 1, "a": {"d": 2, "c": 3}, "lista": [3, 2, 1]}
    b1 = m.canonical(obj)
    b2 = m.canonical(obj)
    assert b1 == b2
    # UTF-8, LF, indent=2, sort_keys, newline final
    text = b1.decode("utf-8")
    assert text.endswith("\n")
    assert "\r\n" not in text
    # sort_keys: "a" antes de "b"
    assert text.index('"a"') < text.index('"b"')
    # idempotente via re-parse
    assert m.canonical(json.loads(text)) == b1


def test_build_state_routing_ok_and_issue(monkeypatch):
    m = _load_module("gen_snap_build_routing")

    def fake_run_cmd(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            # primeiro cenário: ok=true
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {
                "ok": True,
                "exit_code": 0,
                "stdout": json.dumps({"summary": {"mismatches_total": 0, "infra_errors": 0, "false_positives": 0, "false_negatives": 0}}),
                "stderr": "",
            }
        if "gate-readiness.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}
        raise AssertionError(f"cmd inesperado: {cmd}")

    monkeypatch.setattr(m, "_run_cmd", fake_run_cmd)
    state = m.build_state(REPO_ROOT, None)
    by_id = {r["id"]: r for r in state["results"]}
    assert by_id["routing_catalog_sample"]["status"] == "pass"
    assert by_id["routing_catalog_sample"]["status_basis"] == "adapter_json"
    assert by_id["routing_catalog_sample"]["epistemic"] == "factual"

    # cenário issue: ok=false
    def fake_run_cmd_issue(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": False, "issues_count": 2}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {
                "ok": True,
                "exit_code": 0,
                "stdout": json.dumps({"summary": {"mismatches_total": 0, "infra_errors": 0, "false_positives": 0, "false_negatives": 0}}),
                "stderr": "",
            }
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}

    monkeypatch.setattr(m, "_run_cmd", fake_run_cmd_issue)
    state2 = m.build_state(REPO_ROOT, None)
    by_id2 = {r["id"]: r for r in state2["results"]}
    assert by_id2["routing_catalog_sample"]["status"] == "fail"
    assert by_id2["routing_catalog_sample"]["result"]["ok"] is False


def test_gate_readiness_not_ready_exit_0_maps_to_warn_not_pass(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_gate_not_ready")
    # artifact local existente (conteúdo não importa; adapter chama gate-readiness.py)
    artifact = tmp_path / "artifact.json"
    artifact.write_text("{}", encoding="utf-8")

    def fake_run_cmd(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {
                "ok": True,
                "exit_code": 0,
                "stdout": json.dumps({"summary": {"mismatches_total": 0, "infra_errors": 0, "false_positives": 0, "false_negatives": 0}}),
                "stderr": "",
            }
        if "gate-readiness.py" in joined:
            # BUG guard: exit 0 mas veredito NOT_READY => warn (NUNCA pass)
            payload = {
                "gates": [
                    {"gate": "S3 corpus report (report-only)", "verdict": "NOT_READY", "runs": 2, "consecutive_successes": 2, "failures": 0, "window_days": 1.0, "reason": "janela insuficiente"}
                ]
            }
            return {"ok": True, "exit_code": 0, "stdout": json.dumps(payload), "stderr": ""}
        raise AssertionError(f"cmd inesperado: {cmd}")

    monkeypatch.setattr(m, "_run_cmd", fake_run_cmd)
    state = m.build_state(REPO_ROOT, str(artifact))
    by_id = {r["id"]: r for r in state["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "warn"
    assert gr["status"] != "pass"
    assert gr["result"]["exit_code"] == 0
    assert gr["result"]["not_ready"] == 1
    assert gr["result"]["ready"] == 0


def test_check_missing_target_returns_1_and_does_not_create_file_or_parent(tmp_path: Path):
    # pai inexistente: --check NÃO deve criar
    target = tmp_path / "nope-dir" / "snapshot.json"
    assert not target.parent.exists()
    r = run_cli("--output", str(target), "--check")
    assert r.returncode == 1, r.stdout + r.stderr
    assert not target.exists()
    assert not target.parent.exists()
    # stdout deve conter JSON canônico (relatório com drift)
    payload = json.loads(r.stdout)
    assert payload["drift"]["detected"] is True
    assert "target_missing" in payload["drift"]["reasons"]
    # stderr sinaliza drift
    assert "DRIFT" in r.stderr


def test_redaction_and_truncation():
    m = _load_module("gen_snap_redact")
    secret = "token=ABCDEF1234567890SECRET"
    red = m._redact(f"Authorization: Bearer XYZSECRET123 {secret}")
    assert "XYZSECRET123" not in red
    assert "ABCDEF1234567890SECRET" not in red
    assert "[REDACTED]" in red

    long = "A" * 2000
    trunc = m._truncate_tail(long, limit=800)
    assert len(trunc) == 800
    assert trunc == ("A" * 800)

    # redaction aplicada antes do trunc (ainda remove segredo no tail)
    mixed = ("prefix " + "x" * 900 + " token=MYSECRET")
    t2 = m._truncate_tail(mixed, limit=800)
    assert "MYSECRET" not in t2
    assert "[REDACTED]" in t2


def test_no_generated_at_in_payload(monkeypatch):
    m = _load_module("gen_snap_no_generated_at")

    def fake_run_cmd(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {
                "ok": True,
                "exit_code": 0,
                "stdout": json.dumps({"summary": {"mismatches_total": 0, "infra_errors": 0, "false_positives": 0, "false_negatives": 0}}),
                "stderr": "",
            }
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}

    monkeypatch.setattr(m, "_run_cmd", fake_run_cmd)
    state = m.build_state(REPO_ROOT, None)
    text = m.canonical(state).decode("utf-8")
    payload = json.loads(text)
    assert "generated_at" not in payload
    assert "generated_at" not in text
    # também não deve vazar hostname/path absoluto/env
    assert "/home/" not in text
    assert "HOSTNAME" not in text


def test_result_allowlist_rejects_unknown_field():
    m = _load_module("gen_snap_allowlist")
    bad = {
        "id": "x",
        "status": "pass",
        "status_basis": "adapter_json",
        "epistemic": "factual",
        "evidence_ref": {"type": "cmd", "locator": "x"},
        "stdout": "NAO PODE",
    }
    try:
        m._validate_result_shape(bad)
        assert False, "deveria ter rejeitado campo não allowlisted"
    except ValueError as e:
        assert "stdout" in str(e)


def _fake_ok_routing_s3():
    def _fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {
                "ok": True,
                "exit_code": 0,
                "stdout": json.dumps({"summary": {"mismatches_total": 0, "infra_errors": 0, "false_positives": 0, "false_negatives": 0}}),
                "stderr": "",
            }
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}
    return _fake


def test_gate_readiness_exit_2_invalid_artifact(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_gate_exit2")
    artifact = tmp_path / "artifact.json"
    artifact.write_text("{}", encoding="utf-8")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "gate-readiness.py" in joined:
            return {"ok": True, "exit_code": 2, "stdout": "bad artifact", "stderr": ""}
        return _fake_ok_routing_s3()(cmd, cwd, timeout_s)

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, str(artifact))["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "fail"
    assert gr["reason_code"] == "invalid_artifact"
    assert gr["epistemic"] == "factual"
    assert gr["result"]["exit_code"] == 2


def test_gate_readiness_exit_3_maps_to_unknown_exec_error_lacuna(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_gate_exit3")
    artifact = tmp_path / "artifact.json"
    artifact.write_text("{}", encoding="utf-8")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "gate-readiness.py" in joined:
            return {"ok": True, "exit_code": 3, "stdout": "", "stderr": "collect error"}
        return _fake_ok_routing_s3()(cmd, cwd, timeout_s)

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, str(artifact))["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "unknown"
    assert gr["reason_code"] == "exec_error"
    assert gr["epistemic"] == "lacuna"
    assert "LACUNA" in gr["note"]
    assert gr["result"]["exit_code"] == 3


def test_gate_readiness_no_artifact_is_unknown_not_run_lacuna(monkeypatch):
    m = _load_module("gen_snap_gate_no_artifact")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, None)["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "unknown"
    assert gr["reason_code"] == "not_run"
    assert gr["epistemic"] == "lacuna"
    assert "não informado" in gr["note"]


def test_gate_readiness_missing_artifact_file_is_unknown_not_run_lacuna(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_gate_missing_file")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    missing = tmp_path / "does-not-exist.json"
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, str(missing))["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "unknown"
    assert gr["reason_code"] == "not_run"
    assert gr["epistemic"] == "lacuna"
    assert "ausente" in gr["note"]


def test_gate_readiness_payload_without_gates_is_defensive_unknown(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_gate_no_gates")
    artifact = tmp_path / "artifact.json"
    artifact.write_text("{}", encoding="utf-8")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "gate-readiness.py" in joined:
            # JSON válido mas sem chave 'gates'
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"foo": "bar"}), "stderr": ""}
        return _fake_ok_routing_s3()(cmd, cwd, timeout_s)

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, str(artifact))["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "unknown"
    assert gr["reason_code"] == "invalid_artifact"
    assert gr["epistemic"] == "lacuna"
    assert "sem gates" in gr["note"]
    assert gr["result"]["exit_code"] == 0


def test_s3_mismatch_maps_to_warn_not_pass(monkeypatch):
    m = _load_module("gen_snap_s3_mismatch")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {
                "ok": True,
                "exit_code": 0,
                "stdout": json.dumps({"summary": {"mismatches_total": 2, "infra_errors": 0, "false_positives": 1, "false_negatives": 1}}),
                "stderr": "",
            }
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, None)["results"]}
    s3 = by_id["s3_corpus_report"]
    assert s3["status"] == "warn"
    assert s3["reason_code"] == "not_mapped"
    assert s3["epistemic"] == "factual"
    assert s3["result"]["mismatches_total"] == 2


def test_s3_parse_error_maps_to_fail(monkeypatch):
    m = _load_module("gen_snap_s3_parse_error")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": "NOT JSON", "stderr": ""}
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, None)["results"]}
    s3 = by_id["s3_corpus_report"]

    assert s3["status"] == "fail"
    assert s3["reason_code"] == "parse_error"


def _write_tasks(root: Path, payload: dict) -> None:
    p = root / "docs" / "status"
    p.mkdir(parents=True, exist_ok=True)
    (p / "project-tasks.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _minimal_tasks_payload(task_ids=("TASK-002", "TASK-001")) -> dict:
    tasks = []
    for tid in task_ids:
        tasks.append({
            "id": tid,
            "title": f"Title {tid}",
            "status": "pendente",
            "owner": "maintainer",
            "scope": "scope",
            "acceptance": ["a"],
            "evidence": ["e"],
            "blocked_by": [],
            "notes": "",
            "updated_at": "2026-12-10",
        })
    return {"schema_version": "project-tasks.v1", "project": "opencode-orchestrator", "tasks": tasks}


def test_build_state_includes_tasks_block_sorted_by_id(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_tasks_present")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    _write_tasks(tmp_path, _minimal_tasks_payload(("TASK-002", "TASK-001")))

    state = m.build_state(tmp_path, None)
    assert "tasks" in state
    tasks = state["tasks"]
    assert tasks["source"] == "docs/status/project-tasks.json"
    assert tasks["schema_version"] == "project-tasks.v1"
    assert tasks["status"] == "ok"
    assert [t["id"] for t in tasks["items"]] == ["TASK-001", "TASK-002"]
    assert tasks["summary"]["total"] == 2
    assert tasks["summary"]["pendente"] == 2
    # top-level allowlist válido
    assert "tasks" in m.TOP_LEVEL_KEYS


def test_build_state_missing_tasks_is_unknown_lacuna_and_typed(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_tasks_missing")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    # sem docs/status/project-tasks.json

    state = m.build_state(tmp_path, None)
    tasks = state["tasks"]
    assert tasks["status"] == "unknown"
    assert tasks["schema_version"] == "unknown"
    assert tasks["items"] == []
    assert "LACUNA" in tasks["note"]
    # drift/health refletem problema tipado (report-only)
    assert state["drift"]["detected"] is True
    assert "tasks_input_missing" in state["drift"]["reasons"]
    assert state["health"]["ok"] is False
    assert state["health"]["summary"] == "has_unknown"
    assert any("project-tasks" in str(x).lower() and "LACUNA" in str(x) for x in state["limitations"])


def test_build_state_invalid_tasks_json_is_unknown_lacuna(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_tasks_invalid_json")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    p = tmp_path / "docs" / "status"
    p.mkdir(parents=True, exist_ok=True)
    (p / "project-tasks.json").write_text("{not-json", encoding="utf-8")

    state = m.build_state(tmp_path, None)
    tasks = state["tasks"]
    assert tasks["status"] == "unknown"
    assert "LACUNA" in tasks["note"]
    assert state["drift"]["detected"] is True
    assert "tasks_input_invalid_json" in state["drift"]["reasons"]


def test_input_fingerprint_changes_when_tasks_change(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_tasks_fingerprint")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    _write_tasks(tmp_path, _minimal_tasks_payload(("TASK-001",)))
    fp1 = m.compute_input_fingerprint(tmp_path, None)

    # muda conteúdo das tasks
    payload = _minimal_tasks_payload(("TASK-001",))
    payload["tasks"][0]["status"] = "concluido"
    _write_tasks(tmp_path, payload)
    fp2 = m.compute_input_fingerprint(tmp_path, None)

    assert fp1 != fp2

    # ausente => marcador missing determinístico (diferente de presente)
    (tmp_path / "docs" / "status" / "project-tasks.json").unlink()
    fp_missing = m.compute_input_fingerprint(tmp_path, None)
    assert fp_missing != fp1
    assert fp_missing == m.compute_input_fingerprint(tmp_path, None)


def test_s3_exec_error_maps_to_unknown_lacuna(monkeypatch):
    m = _load_module("gen_snap_s3_exec_error")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {"ok": False, "exit_code": None, "stdout": "", "stderr": "", "exception": "TimeoutExpired"}
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, None)["results"]}
    s3 = by_id["s3_corpus_report"]
    assert s3["status"] == "unknown"
    assert s3["reason_code"] == "exec_error"
    assert s3["epistemic"] == "lacuna"
    assert "exec_error" in s3["note"]


def test_s3_manifest_error_payload_maps_to_fail_exec_error(monkeypatch):
    m = _load_module("gen_snap_s3_manifest_error")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            # contrato real: erro de manifest => JSON {"ok": False, "report_only": True, "error": ...}
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": False, "report_only": True, "error": "manifest not found"}), "stderr": ""}
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, None)["results"]}
    s3 = by_id["s3_corpus_report"]
    assert s3["status"] == "fail"
    assert s3["reason_code"] == "exec_error"
    assert s3["epistemic"] == "factual"
    assert "manifest_error" in s3["note"] or "manifest not found" in s3["note"]


def _fake_ok_routing_s3():
    def _fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {
                "ok": True,
                "exit_code": 0,
                "stdout": json.dumps({"summary": {"mismatches_total": 0, "infra_errors": 0, "false_positives": 0, "false_negatives": 0}}),
                "stderr": "",
            }
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}
    return _fake


def test_gate_readiness_exit_2_invalid_artifact(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_gate_exit2")
    artifact = tmp_path / "artifact.json"
    artifact.write_text("{}", encoding="utf-8")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "gate-readiness.py" in joined:
            return {"ok": True, "exit_code": 2, "stdout": "bad artifact", "stderr": ""}
        return _fake_ok_routing_s3()(cmd, cwd, timeout_s)

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, str(artifact))["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "fail"
    assert gr["reason_code"] == "invalid_artifact"
    assert gr["epistemic"] == "factual"
    assert gr["result"]["exit_code"] == 2


def test_gate_readiness_exit_3_maps_to_unknown_exec_error_lacuna(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_gate_exit3")
    artifact = tmp_path / "artifact.json"
    artifact.write_text("{}", encoding="utf-8")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "gate-readiness.py" in joined:
            return {"ok": True, "exit_code": 3, "stdout": "", "stderr": "collect error"}
        return _fake_ok_routing_s3()(cmd, cwd, timeout_s)

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, str(artifact))["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "unknown"
    assert gr["reason_code"] == "exec_error"
    assert gr["epistemic"] == "lacuna"
    assert "LACUNA" in gr["note"]
    assert gr["result"]["exit_code"] == 3


def test_gate_readiness_no_artifact_is_unknown_not_run_lacuna(monkeypatch):
    m = _load_module("gen_snap_gate_no_artifact")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, None)["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "unknown"
    assert gr["reason_code"] == "not_run"
    assert gr["epistemic"] == "lacuna"
    assert "não informado" in gr["note"]


def test_gate_readiness_missing_artifact_file_is_unknown_not_run_lacuna(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_gate_missing_file")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    missing = tmp_path / "does-not-exist.json"
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, str(missing))["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "unknown"
    assert gr["reason_code"] == "not_run"
    assert gr["epistemic"] == "lacuna"
    assert "ausente" in gr["note"]


def test_gate_readiness_payload_without_gates_is_defensive_unknown(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_gate_no_gates")
    artifact = tmp_path / "artifact.json"
    artifact.write_text("{}", encoding="utf-8")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "gate-readiness.py" in joined:
            # JSON válido mas sem chave 'gates'
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"foo": "bar"}), "stderr": ""}
        return _fake_ok_routing_s3()(cmd, cwd, timeout_s)

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, str(artifact))["results"]}
    gr = by_id["gate_readiness"]
    assert gr["status"] == "unknown"
    assert gr["reason_code"] == "invalid_artifact"
    assert gr["epistemic"] == "lacuna"
    assert "sem gates" in gr["note"]
    assert gr["result"]["exit_code"] == 0


def test_s3_mismatch_maps_to_warn_not_pass(monkeypatch):
    m = _load_module("gen_snap_s3_mismatch")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {
                "ok": True,
                "exit_code": 0,
                "stdout": json.dumps({"summary": {"mismatches_total": 2, "infra_errors": 0, "false_positives": 1, "false_negatives": 1}}),
                "stderr": "",
            }
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, None)["results"]}
    s3 = by_id["s3_corpus_report"]
    assert s3["status"] == "warn"
    assert s3["reason_code"] == "not_mapped"
    assert s3["epistemic"] == "factual"
    assert s3["result"]["mismatches_total"] == 2


def test_s3_parse_error_maps_to_fail(monkeypatch):
    m = _load_module("gen_snap_s3_parse_error")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": "NOT JSON", "stderr": ""}
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, None)["results"]}
    s3 = by_id["s3_corpus_report"]

    assert s3["status"] == "fail"
    assert s3["reason_code"] == "parse_error"


def _write_tasks(root: Path, payload: dict) -> None:
    p = root / "docs" / "status"
    p.mkdir(parents=True, exist_ok=True)
    (p / "project-tasks.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _minimal_tasks_payload(task_ids=("TASK-002", "TASK-001")) -> dict:
    tasks = []
    for tid in task_ids:
        tasks.append({
            "id": tid,
            "title": f"Title {tid}",
            "status": "pendente",
            "owner": "maintainer",
            "scope": "scope",
            "acceptance": ["a"],
            "evidence": ["e"],
            "blocked_by": [],
            "notes": "",
            "updated_at": "2026-12-10",
        })
    return {"schema_version": "project-tasks.v1", "project": "opencode-orchestrator", "tasks": tasks}


def test_build_state_includes_tasks_block_sorted_by_id(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_tasks_present")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    _write_tasks(tmp_path, _minimal_tasks_payload(("TASK-002", "TASK-001")))

    state = m.build_state(tmp_path, None)
    assert "tasks" in state
    tasks = state["tasks"]
    assert tasks["source"] == "docs/status/project-tasks.json"
    assert tasks["schema_version"] == "project-tasks.v1"
    assert tasks["status"] == "ok"
    assert [t["id"] for t in tasks["items"]] == ["TASK-001", "TASK-002"]
    assert tasks["summary"]["total"] == 2
    assert tasks["summary"]["pendente"] == 2
    # top-level allowlist válido
    assert "tasks" in m.TOP_LEVEL_KEYS


def test_build_state_missing_tasks_is_unknown_lacuna_and_typed(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_tasks_missing")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    # sem docs/status/project-tasks.json

    state = m.build_state(tmp_path, None)
    tasks = state["tasks"]
    assert tasks["status"] == "unknown"
    assert tasks["schema_version"] == "unknown"
    assert tasks["items"] == []
    assert "LACUNA" in tasks["note"]
    # drift/health refletem problema tipado (report-only)
    assert state["drift"]["detected"] is True
    assert "tasks_input_missing" in state["drift"]["reasons"]
    assert state["health"]["ok"] is False
    assert state["health"]["summary"] == "has_unknown"
    assert any("project-tasks" in str(x).lower() and "LACUNA" in str(x) for x in state["limitations"])


def test_build_state_invalid_tasks_json_is_unknown_lacuna(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_tasks_invalid_json")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    p = tmp_path / "docs" / "status"
    p.mkdir(parents=True, exist_ok=True)
    (p / "project-tasks.json").write_text("{not-json", encoding="utf-8")

    state = m.build_state(tmp_path, None)
    tasks = state["tasks"]
    assert tasks["status"] == "unknown"
    assert "LACUNA" in tasks["note"]
    assert state["drift"]["detected"] is True
    assert "tasks_input_invalid_json" in state["drift"]["reasons"]


def test_input_fingerprint_changes_when_tasks_change(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_tasks_fingerprint")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    _write_tasks(tmp_path, _minimal_tasks_payload(("TASK-001",)))
    fp1 = m.compute_input_fingerprint(tmp_path, None)

    # muda conteúdo das tasks
    payload = _minimal_tasks_payload(("TASK-001",))
    payload["tasks"][0]["status"] = "concluido"
    _write_tasks(tmp_path, payload)
    fp2 = m.compute_input_fingerprint(tmp_path, None)

    assert fp1 != fp2

    # ausente => marcador missing determinístico (diferente de presente)
    (tmp_path / "docs" / "status" / "project-tasks.json").unlink()
    fp_missing = m.compute_input_fingerprint(tmp_path, None)
    assert fp_missing != fp1
    assert fp_missing == m.compute_input_fingerprint(tmp_path, None)


def test_s3_exec_error_maps_to_unknown_lacuna(monkeypatch):
    m = _load_module("gen_snap_s3_exec_error")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            return {"ok": False, "exit_code": None, "stdout": "", "stderr": "", "exception": "TimeoutExpired"}
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, None)["results"]}
    s3 = by_id["s3_corpus_report"]
    assert s3["status"] == "unknown"
    assert s3["reason_code"] == "exec_error"
    assert s3["epistemic"] == "lacuna"
    assert "exec_error" in s3["note"]


def test_s3_manifest_error_payload_maps_to_fail_exec_error(monkeypatch):
    m = _load_module("gen_snap_s3_manifest_error")

    def fake(cmd, cwd, timeout_s=60):
        joined = " ".join(cmd)
        if "validate-routing-catalog.py" in joined:
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": True, "issues_count": 0}), "stderr": ""}
        if "validate-s3-corpus-report.py" in joined:
            # contrato real: erro de manifest => JSON {"ok": False, "report_only": True, "error": ...}
            return {"ok": True, "exit_code": 0, "stdout": json.dumps({"ok": False, "report_only": True, "error": "manifest not found"}), "stderr": ""}
        return {"ok": True, "exit_code": 0, "stdout": json.dumps({"gates": []}), "stderr": ""}

    monkeypatch.setattr(m, "_run_cmd", fake)
    by_id = {r["id"]: r for r in m.build_state(REPO_ROOT, None)["results"]}
    s3 = by_id["s3_corpus_report"]
    assert s3["status"] == "fail"
    assert s3["reason_code"] == "exec_error"
    assert s3["epistemic"] == "factual"
    assert "manifest_error" in s3["note"] or "manifest not found" in s3["note"]


def test_tasks_plan_ref_optional_preserved_and_validated(monkeypatch, tmp_path: Path):
    m = _load_module("gen_snap_tasks_plan_ref")
    monkeypatch.setattr(m, "_run_cmd", _fake_ok_routing_s3())
    # ausente (compat) deve continuar ok
    payload = _minimal_tasks_payload(("TASK-001",))
    _write_tasks(tmp_path, payload)
    state = m.build_state(tmp_path, None)
    item = state["tasks"]["items"][0]
    assert "plan_ref" not in item

    # presente (string) deve ser preservado
    payload = _minimal_tasks_payload(("TASK-001",))
    payload["tasks"][0]["plan_ref"] = "docs/status/plans/TASK-001.md"
    _write_tasks(tmp_path, payload)
    state = m.build_state(tmp_path, None)
    item = state["tasks"]["items"][0]
    assert item["plan_ref"] == "docs/status/plans/TASK-001.md"

    # string vazia também é aceita (renderer mostra '-')
    payload = _minimal_tasks_payload(("TASK-001",))
    payload["tasks"][0]["plan_ref"] = ""
    _write_tasks(tmp_path, payload)
    state = m.build_state(tmp_path, None)
    assert state["tasks"]["items"][0]["plan_ref"] == ""

    # tipo inválido => unknown/lacuna tipada
    payload = _minimal_tasks_payload(("TASK-001",))
    payload["tasks"][0]["plan_ref"] = 123
    _write_tasks(tmp_path, payload)
    state = m.build_state(tmp_path, None)
    assert state["tasks"]["status"] == "unknown"
    assert "tasks_input_invalid_schema" in state["drift"]["reasons"]
    assert "plan_ref" in state["tasks"]["note"]
