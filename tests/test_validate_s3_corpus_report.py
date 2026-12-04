"""Testes para scripts/validate-s3-corpus-report.py (S3 observável, report-only)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "validate-s3-corpus-report.py"
CORPUS = REPO_ROOT / "tests" / "fixtures" / "s3-payload-real"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_ROOT,
    )


def test_report_json_structure_and_zero_mismatches():
    r = run("--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["kind"] == "s3-corpus-observability-report"
    assert data["report_only"] is True
    assert data["blocking"] is False
    assert data["summary"]["mismatches_total"] == 0
    assert data["summary"]["false_positives"] == 0
    assert data["summary"]["false_negatives"] == 0
    assert data["summary"]["infra_errors"] == 0
    assert data["summary"]["entries"] >= 14
    assert data["summary"]["runs_total"] >= 20
    assert "subagent-summary" in data["summary"]["by_validator"]
    assert "contract-schemas" in data["summary"]["by_validator"]


def test_report_human_output():
    r = run()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "S3 Corpus Observability Report (report-only)" in r.stdout
    assert "Failure path" in r.stdout
    assert "Mismatches" in r.stdout


def test_report_output_file(tmp_path):
    out = tmp_path / "report.json"
    r = run("--json", "--output", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    assert out.exists()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["summary"]["mismatches_total"] == 0


def test_report_strict_exit_zero_when_clean():
    r = run("--json", "--strict-exit")
    assert r.returncode == 0, r.stdout + r.stderr


def test_report_is_non_blocking_on_bad_manifest(tmp_path):
    bad_corpus = tmp_path / "corpus"
    bad_corpus.mkdir()
    (bad_corpus / "corpus-manifest.json").write_text("{not-json", encoding="utf-8")
    r = run("--corpus", str(bad_corpus), "--json")
    # report-only: não bloquear
    assert r.returncode == 0
    payload = json.loads(r.stdout)
    assert payload["report_only"] is True
    assert payload["ok"] is False


def test_manifest_covers_required_contract_types():
    manifest = json.loads((CORPUS / "corpus-manifest.json").read_text(encoding="utf-8"))
    types = {e["contract_type"] for e in manifest["entries"]}
    assert {"dp4-summary", "delegation-plan", "mission-contract"}.issubset(types)
    for t in ["dp4-summary", "delegation-plan", "mission-contract"]:
        has_valid = any(e["contract_type"] == t and e["expected"] == "valid" for e in manifest["entries"])
        has_invalid = any(e["contract_type"] == t and e["expected"] == "invalid" for e in manifest["entries"])
        assert has_valid, f"missing valid for {t}"
        assert has_invalid, f"missing invalid for {t}"
