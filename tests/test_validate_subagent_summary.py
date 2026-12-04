"""Testes para scripts/validate-subagent-summary.py (R1-R11 subset checkável)."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "validate-subagent-summary.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("validate_subagent_summary", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return load_mod()


VALID_DONE = """\
## Resumo do Subagente
- objetivo: implementar testes
- ação executada: criou testes pytest
- resultado/artefato: tests/test_x.py
- evidência: `python3 -m pytest -q` => 15 passed, exit 0
- status: done
"""

VALID_BLOCKED = """\
## Resumo do Subagente
- objetivo: implementar testes
- ação executada: analisou scripts
- resultado/artefato: [LACUNA]
- evidência: [LACUNA]
- status: blocked
- bloqueios/riscos: dependência ausente
- próxima ação recomendada: instalar dependência e reexecutar
"""

VALID_PARTIAL_TRUNC = """\
## Resumo do Subagente
- objetivo: analisar repo
- ação executada: leitura parcial
- resultado/artefato: relatório parcial
- evidência: leitura de 2 arquivos
- status: partial
- bloqueios/riscos: contexto truncado
- próxima ação recomendada: continuar análise
- contexto_classe: C2
- budget_estimado: [PREMISSA] tokens_est=ceil(chars/4), input<=6000
- truncamento: aplicado
- evidencia_critica_preservada: sim
- itens_omitidos_resumo: arquivos grandes omitidos; motivo=budget; recuperar=ler com offset
"""


def test_norm(mod):
    assert mod.norm("Ação Executada") == "acao executada"
    assert mod.norm("  resultado_artefato  ") == "resultado artefato"


def test_parse_extracts_fields(mod):
    f = mod.parse(VALID_DONE)
    assert f["objetivo"] == "implementar testes"
    assert f["status"] == "done"
    assert "evidencia" in f


def test_parse_missing_block(mod):
    assert mod.parse("sem resumo aqui") == {}


def test_parse_stops_at_next_heading(mod):
    text = VALID_DONE + "\n## Outro\n- status: blocked\n"
    f = mod.parse(text)
    assert f["status"] == "done"


def run_cli(input_path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--input", str(input_path)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_valid_done(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(VALID_DONE, encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK" in r.stdout


def test_cli_valid_blocked(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(VALID_BLOCKED, encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 0, r.stdout + r.stderr


def test_cli_invalid_status(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(VALID_DONE.replace("status: done", "status: completed"), encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 1
    assert "R1" in r.stdout
    assert "completed" in r.stdout


def test_cli_done_without_evidence(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(VALID_DONE.replace(
        "evidência: `python3 -m pytest -q` => 15 passed, exit 0",
        "evidência: [LACUNA]",
    ), encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 1
    assert "R3" in r.stdout


def test_cli_blocked_missing_fields(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(
        "## Resumo do Subagente\n"
        "- objetivo: x\n- ação executada: y\n- resultado/artefato: z\n"
        "- evidência: [LACUNA]\n- status: blocked\n",
        encoding="utf-8",
    )
    r = run_cli(p)
    assert r.returncode == 1
    assert "R4" in r.stdout


def test_cli_truncamento_aplicado_requires_itens(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(
        "## Resumo do Subagente\n"
        "- objetivo: x\n- ação executada: y\n- resultado/artefato: z\n"
        "- evidência: ev\n- status: partial\n"
        "- bloqueios/riscos: b\n- próxima ação recomendada: p\n"
        "- truncamento: aplicado\n- itens_omitidos_resumo: []\n",
        encoding="utf-8",
    )
    r = run_cli(p)
    assert r.returncode == 1
    assert "R9" in r.stdout


def test_cli_valid_partial_with_truncamento(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(VALID_PARTIAL_TRUNC, encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 0, r.stdout + r.stderr


def test_cli_missing_block(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text("nada", encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 1
    assert "R0" in r.stdout


def test_cli_r8_invalid_contexto_classe(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(VALID_DONE + "- contexto_classe: C9\n", encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 1
    assert "R8" in r.stdout
    assert "contexto_classe" in r.stdout


def test_cli_r8_invalid_truncamento(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(VALID_DONE + "- truncamento: maybe\n", encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 1
    assert "R8" in r.stdout
    assert "truncamento" in r.stdout


def test_cli_r8_invalid_ecp(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(VALID_DONE + "- evidencia_critica_preservada: talvez\n", encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 1
    assert "R8" in r.stdout


def test_cli_r9_truncamento_lacuna_with_done(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(VALID_DONE + "- truncamento: [LACUNA]\n", encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 1
    assert "R9" in r.stdout


def test_cli_r10_empty_budget_estimado(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(VALID_DONE + "- budget_estimado: \n", encoding="utf-8")
    r = run_cli(p)
    assert r.returncode == 1
    assert "R10" in r.stdout


def test_cli_r8_valid_conditional_fields(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(
        VALID_DONE
        + "- contexto_classe: C5\n"
        + "- budget_estimado: [PREMISSA] tokens_est=ceil(chars/4)\n"
        + "- truncamento: none\n"
        + "- evidencia_critica_preservada: sim\n",
        encoding="utf-8",
    )
    r = run_cli(p)
    assert r.returncode == 0, r.stdout + r.stderr


# --- S1 parity: aliases underscore/slash devem ser aceitos como no validate-contract-schemas ---

def test_cli_parity_accepts_underscore_aliases(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(
        "## Resumo do Subagente\n"
        "- objetivo: x\n"
        "- acao_executada: y\n"
        "- resultado_artefato: z\n"
        "- evidencia: cmd: pytest => ok\n"
        "- status: done\n",
        encoding="utf-8",
    )
    r = run_cli(p)
    assert r.returncode == 0, r.stdout + r.stderr


def test_cli_parity_blocked_with_underscore_aliases(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(
        "## Resumo do Subagente\n"
        "- objetivo: x\n"
        "- acao_executada: y\n"
        "- resultado_artefato: z\n"
        "- evidencia: [LACUNA]\n"
        "- status: blocked\n"
        "- bloqueios_riscos: dep\n"
        "- proxima_acao_recomendada: instalar\n",
        encoding="utf-8",
    )
    r = run_cli(p)
    assert r.returncode == 0, r.stdout + r.stderr


def test_cli_parity_truncamento_aplicado_underscore_aliases(tmp_path):
    p = tmp_path / "summary.md"
    p.write_text(
        "## Resumo do Subagente\n"
        "- objetivo: x\n"
        "- acao_executada: y\n"
        "- resultado_artefato: z\n"
        "- evidencia: cmd:ok\n"
        "- status: partial\n"
        "- bloqueios_riscos: b\n"
        "- proxima_acao_recomendada: p\n"
        "- contexto_classe: C2\n"
        "- budget_estimado: [PREMISSA] tokens_est=ceil(chars/4)\n"
        "- truncamento: aplicado\n"
        "- evidencia_critica_preservada: sim\n"
        "- itens_omitidos_resumo: logs omitidos; motivo=budget; recuperar=cmd:pytest -vv\n",
        encoding="utf-8",
    )
    r = run_cli(p)
    assert r.returncode == 0, r.stdout + r.stderr
