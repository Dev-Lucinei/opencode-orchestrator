"""Exercício da CLI debt-audit.py (FM-V-16).

Evidência de implementação (não apenas existência): exercita main/CLI em
repositório fixture controlado (tmp_path) cobrindo happy path (open_gaps==0,
exit 0) e caso com gap determinístico (exit 2). Determinístico, sem rede,
sem shell=True.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_SCRIPT = REPO_ROOT / "scripts" / "debt-audit.py"

VALIDATORS = [
    "validate-fsm-guards.py",
    "validate-event-log.py",
    "append-event-log.py",
    "validate-ext-registry.py",
]


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _make_fake_repo(tmp_path: Path, *, audit_exit: int = 0, include_baseline: bool = True,
                    include_all_validators: bool = True) -> Path:
    """Cria repo mínimo controlado; ROOT do script copiado resolve para tmp_path."""
    root = tmp_path / "repo"
    scripts_dir = root / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE_SCRIPT, scripts_dir / "debt-audit.py")

    validator_lines = (
        "\n".join(f"\t@echo {name}" for name in VALIDATORS)
        if include_all_validators
        else "\t@echo only-one"
    )
    makefile = (
        ".PHONY: audit\n"
        "audit:\n"
        f"\t@exit {audit_exit}\n"
        "# referências de validadores (superfície de execução):\n"
        f"{validator_lines}\n"
    )
    _write(root / "Makefile", makefile)
    ci_content = (
        "name: ci\n# " + " ".join(VALIDATORS) + "\n"
        if include_all_validators
        else "name: ci\n# no validators\n"
    )
    _write(root / ".github" / "workflows" / "ci.yml", ci_content)
    precommit_content = (
        "#!/usr/bin/env bash\n# " + " ".join(VALIDATORS) + "\nexit 0\n"
        if include_all_validators
        else "#!/usr/bin/env bash\nexit 0\n"
    )
    _write(root / "scripts" / "githooks" / "pre-commit", precommit_content)

    # Event log operacional (proxy): referência + ADR presente.
    _write(root / "orchestrator-agent.md", "usa append-event-log para emissão\n")
    _write(root / "references" / "fsm-orchestrator.md", "ref\n")
    _write(root / "docs" / "proposals" / "adr-event-log-emission.md", "# ADR\n")

    # Gate readiness: script existe e referencia "artifact".
    _write(root / "scripts" / "gate-readiness.py", "def main():\n    return 'artifact'\n")

    # Baseline S3.
    if include_baseline:
        _write(
            root / "tests" / "fixtures" / "s3-payload-real" / "corpus-manifest.json",
            json.dumps({"baseline": {"ok": True}}),
        )
        _write(
            root / "scripts" / "validate-s3-corpus-report.py",
            "def main():\n    # baseline_drift check\n    return 0\n",
        )
    else:
        _write(
            root / "tests" / "fixtures" / "s3-payload-real" / "corpus-manifest.json",
            json.dumps({"baseline": None}),
        )
        _write(root / "scripts" / "validate-s3-corpus-report.py", "def main():\n    return 0\n")

    return root


def _run(repo_root: Path, extra_args: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    script = repo_root / "scripts" / "debt-audit.py"
    return subprocess.run(
        [sys.executable, str(script), *(extra_args or [])],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=str(repo_root),
        check=False,
    )


def test_debt_audit_happy_path_open_gaps_zero_fm_v_16(tmp_path: Path) -> None:
    """FM-V-16: repo fixture completo -> open_gaps==0, exit 0, JSON determinístico."""
    repo = _make_fake_repo(tmp_path, audit_exit=0, include_baseline=True, include_all_validators=True)

    r = _run(repo, ["--json"])

    assert r.returncode == 0, r.stdout + r.stderr
    payload = json.loads(r.stdout)
    assert payload["open_gaps"] == 0
    assert isinstance(payload["gaps"], list)
    assert len(payload["gaps"]) == 8  # 4 validadores + 4 checks
    assert all(g["aberto"] == 0 for g in payload["gaps"])
    assert "sucesso" in payload["resumo"]


def test_debt_audit_reports_open_gaps_fm_v_16(tmp_path: Path) -> None:
    """FM-V-16: fixture com gaps (baseline ausente + validadores órfãos) -> exit 2."""
    repo = _make_fake_repo(tmp_path, audit_exit=0, include_baseline=False, include_all_validators=False)

    r = _run(repo, ["--json"])

    assert r.returncode == 2, r.stdout + r.stderr
    payload = json.loads(r.stdout)
    assert payload["open_gaps"] > 0
    # Gaps esperados: 4 validadores órfãos + baseline_s3 = 5.
    open_ids = {g["id"] for g in payload["gaps"] if g["aberto"] == 1}
    assert "baseline_s3" in open_ids
    assert "validador_orfao:validate-fsm-guards.py" in open_ids
    assert "gates_verdes" not in open_ids  # make audit retorna 0 no fixture
    assert "gaps abertos" in payload["resumo"]


def test_debt_audit_human_output_fm_v_16(tmp_path: Path) -> None:
    """FM-V-16: modo humano (sem --json) imprime resumo e estado dos checks."""
    repo = _make_fake_repo(tmp_path, audit_exit=0)

    r = _run(repo, [])

    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "open_gaps=0" in out
    assert "[ok] event_log_operacional" in out
    assert "checked_at:" in out
