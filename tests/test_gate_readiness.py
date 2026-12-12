"""Testes para scripts/gate-readiness.py (prontidão de promoção via artifact).

Determinístico, sem rede: monta artifacts JSON sintéticos em tmp_path e checa
o veredito por gate e os exit codes.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "gate-readiness.py"

# Gate usado como default nos casos; nomes canônicos do ci.yml.
GATE = "S3 corpus report (report-only)"
BASE = datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _iso(days_ago: float) -> str:
    return (BASE - timedelta(days=days_ago)).isoformat()


def make_run(run_id: int, days_ago: float, steps: dict[str, str | tuple[str, str | None]]) -> dict:
    """steps: {name: conclusion} ou {name: (conclusion, outcome)}."""
    out = []
    for name, val in steps.items():
        if isinstance(val, tuple):
            conclusion, outcome = val
            step = {"name": name, "conclusion": conclusion}
            if outcome is not None:
                step["outcome"] = outcome
        else:
            step = {"name": name, "conclusion": val}
        out.append(step)
    return {"id": run_id, "created_at": _iso(days_ago), "steps": out}


def successes_over_window(n: int, window_days: float, gate: str = GATE) -> list[dict]:
    """n runs com sucesso no gate, do mais recente (0) ao mais antigo (window_days)."""
    step = window_days / (n - 1) if n > 1 else 0.0
    return [
        make_run(i + 1, i * step, {gate: "success"})
        for i in range(n)
    ]


def write_artifact(tmp_path: Path, runs: list[dict]) -> Path:
    path = tmp_path / "artifact.json"
    path.write_text(
        json.dumps({"generated_at": _iso(0), "runs": runs}, ensure_ascii=False),
        encoding="utf-8",
    )
    return path


def gate_entry(report: dict, gate: str = GATE) -> dict:
    for entry in report["gates"]:
        if entry["gate"] == gate:
            return entry
    raise AssertionError(f"gate {gate!r} ausente no relatório")


def test_empty_artifact_is_not_ready_sem_dados(tmp_path: Path):
    path = write_artifact(tmp_path, [])
    r = run_cli("--artifact", str(path), "--json")
    assert r.returncode == 0, r.stderr
    report = json.loads(r.stdout)
    for entry in report["gates"]:
        assert entry["verdict"] == "NOT_READY"
        assert entry["reason"] == "sem dados"
        assert entry["runs"] == 0


def test_twelve_successes_short_window_is_not_ready(tmp_path: Path):
    path = write_artifact(tmp_path, successes_over_window(12, window_days=2))
    r = run_cli("--artifact", str(path), "--json")
    assert r.returncode == 0, r.stderr
    entry = gate_entry(json.loads(r.stdout))
    assert entry["consecutive_successes"] == 12
    assert entry["failures"] == 0
    assert entry["window_days"] < 14
    assert entry["verdict"] == "NOT_READY"
    assert "janela" in entry["reason"]


def test_twelve_successes_full_window_is_ready(tmp_path: Path):
    path = write_artifact(tmp_path, successes_over_window(12, window_days=15))
    r = run_cli("--artifact", str(path), "--json")
    assert r.returncode == 0, r.stderr
    entry = gate_entry(json.loads(r.stdout))
    assert entry["consecutive_successes"] == 12
    assert entry["window_days"] >= 14
    assert entry["verdict"] == "READY"


def test_recent_failure_resets_consecutive(tmp_path: Path):
    runs = successes_over_window(12, window_days=15)
    runs.append(make_run(999, days_ago=-1, steps={GATE: "failure"}))  # mais recente
    path = write_artifact(tmp_path, runs)
    r = run_cli("--artifact", str(path), "--json")
    assert r.returncode == 0, r.stderr
    entry = gate_entry(json.loads(r.stdout))
    assert entry["consecutive_successes"] == 0
    assert entry["failures"] >= 1
    assert entry["verdict"] == "NOT_READY"


def test_step_absent_in_some_runs_is_ignored(tmp_path: Path):
    runs = successes_over_window(12, window_days=15)
    # Runs sem o step (outros steps) não devem contar como runs do gate.
    runs.extend(make_run(1000 + i, i, {"Checkout": "success"}) for i in range(3))
    path = write_artifact(tmp_path, runs)
    r = run_cli("--artifact", str(path), "--json")
    assert r.returncode == 0, r.stderr
    entry = gate_entry(json.loads(r.stdout))
    assert entry["runs"] == 12  # só os que contêm o step
    assert entry["consecutive_successes"] == 12
    assert entry["verdict"] == "READY"


def test_invalid_artifact_exits_2(tmp_path: Path):
    path = tmp_path / "artifact.json"
    path.write_text(json.dumps({"runs": "nao-e-lista"}), encoding="utf-8")
    r = run_cli("--artifact", str(path), "--json")
    assert r.returncode == 2
    assert "inválido" in r.stderr


def test_unreadable_artifact_exits_2(tmp_path: Path):
    r = run_cli("--artifact", str(tmp_path / "missing.json"), "--json")
    assert r.returncode == 2


def test_outcome_failure_overrides_conclusion_success(tmp_path: Path):
    """continue-on-error: conclusion=success mas outcome=failure => NOT_READY."""
    runs = successes_over_window(12, window_days=15)
    runs[0] = make_run(1, days_ago=0, steps={GATE: ("success", "failure")})
    path = write_artifact(tmp_path, runs)
    r = run_cli("--artifact", str(path), "--json")
    assert r.returncode == 0, r.stderr
    entry = gate_entry(json.loads(r.stdout))
    assert entry["consecutive_successes"] == 0
    assert entry["failures"] >= 1
    assert entry["verdict"] == "NOT_READY"


def test_report_includes_deterministic_gate(tmp_path: Path):
    path = write_artifact(tmp_path, [])
    r = run_cli("--artifact", str(path), "--json")
    assert r.returncode == 0, r.stderr
    report = json.loads(r.stdout)
    entry = gate_entry(report, "Deterministic FSM (report-only)")
    assert entry["verdict"] == "NOT_READY"
    assert entry["reason"] == "sem dados"


def test_legacy_artifact_without_outcome_still_ready(tmp_path: Path):
    """Compatibilidade: artifact antigo sem outcome usa conclusion."""
    path = write_artifact(tmp_path, successes_over_window(12, window_days=15))
    r = run_cli("--artifact", str(path), "--json")
    assert r.returncode == 0, r.stderr
    entry = gate_entry(json.loads(r.stdout))
    assert entry["verdict"] == "READY"
    assert entry["failures"] == 0
