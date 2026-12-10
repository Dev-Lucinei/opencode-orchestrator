"""Testes do mecanismo --strict-exit para scripts/validate-routing-catalog.py.

Cobre: exit 0/1/2 conforme flag e input, preservação de default report-only,
e anti-no-op white-box (monkeypatch de validate_catalog).
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "validate-routing-catalog.py"
VALID_FIXTURE = REPO_ROOT / "docs" / "routing-catalog-sample.proposta.json"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_ROOT,
    )


def _make_invalid_fixture(tmp_path: Path) -> Path:
    data = json.loads(VALID_FIXTURE.read_text(encoding="utf-8"))
    # invalidez controlada: remove campo obrigatório "dono" da primeira entrada
    del data["entries"][0]["dono"]
    out = tmp_path / "invalid-routing-catalog.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def _load_module(unique_name: str):
    loader = importlib.machinery.SourceFileLoader(unique_name, str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[unique_name] = module
    loader.exec_module(module)
    return module


def test_strict_exit_valid_fixture_returns_0():
    r = run("--input", str(VALID_FIXTURE), "--strict-exit", "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["ok"] is True
    assert data["issues_count"] == 0


def test_strict_exit_invalid_fixture_returns_1(tmp_path: Path):
    invalid = _make_invalid_fixture(tmp_path)
    r = run("--input", str(invalid), "--strict-exit", "--json")
    assert r.returncode == 1, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["ok"] is False
    assert data["issues_count"] >= 1


def test_default_report_only_invalid_returns_0(tmp_path: Path):
    invalid = _make_invalid_fixture(tmp_path)
    r = run("--input", str(invalid), "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["ok"] is False
    assert data["issues_count"] >= 1


def test_strict_exit_missing_input_returns_2():
    missing = REPO_ROOT / "tests" / "fixtures" / "nope-routing-catalog-does-not-exist.json"
    r = run("--input", str(missing), "--strict-exit", "--json")
    assert r.returncode == 2, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["ok"] is False


def test_strict_exit_whitebox_forced_issue(monkeypatch):
    module = _load_module("validate_routing_catalog_under_test_forced")
    monkeypatch.setattr(module, "validate_catalog", lambda _obj: [{"code": "FORCED", "msg": "forced"}])
    monkeypatch.setattr(
        sys,
        "argv",
        ["validate-routing-catalog.py", "--input", str(VALID_FIXTURE), "--strict-exit", "--json"],
    )
    rc = module.main()
    assert rc == 1


def test_strict_exit_whitebox_forced_empty(monkeypatch, tmp_path: Path):
    module = _load_module("validate_routing_catalog_under_test_empty")
    invalid = _make_invalid_fixture(tmp_path)
    monkeypatch.setattr(module, "validate_catalog", lambda _obj: [])
    monkeypatch.setattr(
        sys,
        "argv",
        ["validate-routing-catalog.py", "--input", str(invalid), "--strict-exit", "--json"],
    )
    rc = module.main()
    assert rc == 0
