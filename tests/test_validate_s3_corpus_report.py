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


def test_report_json_exposes_category_coverage():
    r = run("--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    by_category = data["summary"]["by_category"]
    assert set(by_category) == {"real", "representative", "unknown"}
    assert by_category["real"] == 0
    assert by_category["representative"] >= 14
    assert by_category["unknown"] == 0
    assert sum(by_category.values()) == data["summary"]["entries"]
    noise = data["noise_assessment"]
    assert noise["real_entries"] == 0
    assert noise["representative_entries"] >= 14
    assert noise["real_payload_status"] == "[LACUNA]"


def test_real_payload_status_present_when_real_entry(tmp_path):
    bad = CORPUS / "dp4-summary" / "invalid-missing-fields.md"
    entry = {
        "path": str(bad),
        "contract_type": "dp4-summary",
        "validators": ["subagent-summary"],
        "expected": "invalid",
        "category": "real",
    }
    corpus = _write_corpus(tmp_path, {"version": 1, "entries": [entry]})
    r = run("--corpus", str(corpus), "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["summary"]["by_category"] == {"real": 1, "representative": 0, "unknown": 0}
    assert data["noise_assessment"]["real_entries"] == 1
    assert data["noise_assessment"]["representative_entries"] == 0
    assert data["noise_assessment"]["real_payload_status"] == "present"


def test_unknown_category_bucketed_as_unknown(tmp_path):
    bad = CORPUS / "dp4-summary" / "invalid-missing-fields.md"
    entry = {
        "path": str(bad),
        "contract_type": "dp4-summary",
        "validators": ["subagent-summary"],
        "expected": "invalid",
    }
    corpus = _write_corpus(tmp_path, {"version": 1, "entries": [entry]})
    r = run("--corpus", str(corpus), "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["summary"]["by_category"] == {"real": 0, "representative": 0, "unknown": 1}
    assert data["noise_assessment"]["real_payload_status"] == "[LACUNA]"


def test_report_human_includes_category_coverage():
    r = run()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "by_category:" in r.stdout
    assert "real_payload_status: [LACUNA]" in r.stdout
    assert "real_entries=0" in r.stdout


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


def _write_corpus(tmp_path: Path, manifest: dict) -> Path:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "corpus-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return corpus


def _zero_baseline() -> dict:
    return {
        "entries": 0,
        "runs": 0,
        "matches": 0,
        "false_positives": 0,
        "false_negatives": 0,
        "infra_errors": 0,
    }


def test_baseline_structured_clean(tmp_path):
    corpus = _write_corpus(tmp_path, {"version": 1, "entries": [], "baseline": _zero_baseline()})
    r = run("--corpus", str(corpus), "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["baseline_source"] == "structured"
    assert data["baseline_known"] is True
    assert data["baseline_drift"]["baseline_source"] == "structured"
    assert data["baseline_drift"]["regression"] is False
    assert all(v == 0 for v in data["baseline_drift"]["deltas"].values())


def test_baseline_legacy_string(tmp_path):
    legacy = (
        "2026-12-05 calibração: entries=0 runs=0 matches=0 "
        "false_positives=0 false_negatives=0 infra_errors=0"
    )
    corpus = _write_corpus(tmp_path, {"version": 1, "entries": [], "baseline": legacy})
    r = run("--corpus", str(corpus), "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["baseline_source"] == "legacy"
    assert data["baseline_known"] is True
    assert data["baseline_drift"]["baseline_source"] == "legacy"
    assert data["baseline_drift"]["regression"] is False


def test_baseline_drift_detects_regression(tmp_path):
    # Entrada declarada válida mas apontando para fixture inválida → false_positive.
    bad = CORPUS / "dp4-summary" / "invalid-missing-fields.md"
    entry = {
        "path": str(bad),
        "contract_type": "dp4-summary",
        "validators": ["subagent-summary"],
        "expected": "valid",
    }
    corpus = _write_corpus(tmp_path, {"version": 1, "entries": [entry], "baseline": _zero_baseline()})
    r = run("--corpus", str(corpus), "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["summary"]["false_positives"] == 1
    assert data["baseline_drift"]["regression"] is True
    assert data["baseline_drift"]["deltas"]["false_positives"] == 1


def test_baseline_unknown_without_crash(tmp_path):
    corpus = _write_corpus(tmp_path, {"version": 1, "entries": [], "baseline": "garbage sem pares"})
    r = run("--corpus", str(corpus), "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["baseline_source"] == "unknown"
    assert data["baseline_known"] is False
    assert data["baseline_drift"] is None
    assert data["baseline_note"]


def test_baseline_absent_unknown(tmp_path):
    corpus = _write_corpus(tmp_path, {"version": 1, "entries": []})
    r = run("--corpus", str(corpus), "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["baseline_source"] == "unknown"
    assert data["baseline_drift"] is None


def test_report_human_includes_baseline_drift():
    r = run()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "baseline_source:" in r.stdout
    assert "baseline_drift:" in r.stdout
