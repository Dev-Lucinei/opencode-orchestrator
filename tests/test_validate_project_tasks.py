"""Testes para scripts/validate-project-tasks.py (TASK-007 / report-only)."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "validate-project-tasks.py"


def _load_module(name: str = "validate_project_tasks_under_test"):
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


def _base_doc():
    return {
        "schema_version": "project-tasks.v1",
        "project": "opencode-orchestrator",
        "tasks": [
            {
                "id": "TASK-001",
                "title": "T1",
                "status": "pendente",
                "owner": "maintainer",
                "scope": "s",
                "acceptance": ["a"],
                "evidence": ["[LACUNA]"],
                "blocked_by": [],
                "notes": "",
                "updated_at": "2026-12-10",
                "plan_ref": "",
            }
        ],
    }


def test_real_project_tasks_is_valid():
    r = run_cli("--input", "docs/status/project-tasks.json", "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    payload = json.loads(r.stdout)
    assert payload["ok"] is True
    assert payload["issues_count"] == 0
    assert payload["schema_version"] == "project-tasks.v1"
    assert payload["report_only"] is True


def test_missing_required_field_and_invalid_status(tmp_path: Path):
    doc = _base_doc()
    del doc["tasks"][0]["owner"]
    doc["tasks"][0]["status"] = "doing"
    p = tmp_path / "tasks.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    r = run_cli("--input", str(p), "--json")
    assert r.returncode == 0  # report-only default
    payload = json.loads(r.stdout)
    codes = {i["code"] for i in payload["issues"]}
    assert "MISSING_FIELD" in codes
    assert "STATUS_INVALID" in codes


def test_blocked_requires_nonempty_blocked_by(tmp_path: Path):
    doc = _base_doc()
    doc["tasks"][0]["status"] = "bloqueado"
    doc["tasks"][0]["blocked_by"] = []
    p = tmp_path / "tasks.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    payload = json.loads(run_cli("--input", str(p), "--json").stdout)
    assert any(i["code"] == "BLOCKED_BY_REQUIRED" for i in payload["issues"])


def test_invalid_date_duplicate_id_and_bad_plan_ref(tmp_path: Path):
    doc = _base_doc()
    doc["tasks"].append({**doc["tasks"][0], "id": "TASK-001", "updated_at": "10-12-2026", "plan_ref": "docs/status/plans/NOPE.md"})
    p = tmp_path / "tasks.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    payload = json.loads(run_cli("--input", str(p), "--json").stdout)
    codes = {i["code"] for i in payload["issues"]}
    assert "DUPLICATE_ID" in codes
    assert "DATE_INVALID" in codes
    assert "PLAN_REF_MISSING" in codes


def test_plan_ref_portable_and_existing_ok(tmp_path: Path):
    # use real repo input path behavior by running in repo root with relative existing plan_ref
    doc = _base_doc()
    doc["tasks"][0]["plan_ref"] = "docs/status/plans/TASK-001-mvp-docs-as-code.md"
    p = tmp_path / "tasks.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    # run from repo root so relative plan_ref resolves
    r = run_cli("--input", str(p), "--json", cwd=REPO_ROOT)
    payload = json.loads(r.stdout)
    assert payload["ok"] is True, payload


def test_strict_exit_returns_1_on_issues(tmp_path: Path):
    doc = _base_doc()
    doc["tasks"][0]["status"] = "invalido"
    p = tmp_path / "tasks.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    r = run_cli("--input", str(p), "--json", "--strict-exit")
    assert r.returncode == 1
    payload = json.loads(r.stdout)
    assert payload["ok"] is False


def test_missing_file_exit_2_json():
    r = run_cli("--input", "nope/missing.json", "--json")
    assert r.returncode == 2
    payload = json.loads(r.stdout)
    assert payload["ok"] is False
    assert payload["exit_code"] == 2


def test_parse_error_exit_2(tmp_path: Path):
    p = tmp_path / "bad.json"
    p.write_text("{", encoding="utf-8")
    r = run_cli("--input", str(p), "--json")
    assert r.returncode == 2


def test_root_type_and_tasks_type(tmp_path: Path):
    p = tmp_path / "tasks.json"
    p.write_text(json.dumps([1, 2]), encoding="utf-8")
    payload = json.loads(run_cli("--input", str(p), "--json").stdout)
    assert payload["issues"][0]["code"] == "ROOT_TYPE"
    p.write_text(json.dumps({"schema_version": "project-tasks.v1", "project": "x", "tasks": {}}), encoding="utf-8")
    payload = json.loads(run_cli("--input", str(p), "--json").stdout)
    assert any(i["code"] == "TASKS_TYPE" for i in payload["issues"])
