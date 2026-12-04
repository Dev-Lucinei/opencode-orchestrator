"""Testes para scripts/lint_prompts.py (funções unitárias e smoke CLI)."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "lint_prompts.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("lint_prompts", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return load_mod()


def test_resolve_sot_manifest_prefers_opencode_home(mod, tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / "references").mkdir(parents=True)
    manifest = home / "references" / "sot-manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(mod, "OPENCODE_HOME", home)
    root = tmp_path / "repo"
    root.mkdir()
    assert mod.resolve_sot_manifest(root) == manifest


def test_resolve_sot_manifest_falls_back_to_repo(mod, tmp_path, monkeypatch):
    home = tmp_path / "home-empty"
    home.mkdir()
    monkeypatch.setattr(mod, "OPENCODE_HOME", home)
    root = tmp_path / "repo"
    (root / "references").mkdir(parents=True)
    expected = root / "references" / "sot-manifest.json"
    assert mod.resolve_sot_manifest(root) == expected


def test_tem_emoji_detects_and_ignores_ascii(mod):
    assert mod.tem_emoji("olá mundo") == ""
    assert mod.tem_emoji("texto ✅ ok") == "✅"
    assert mod.tem_emoji("seta -> ok") == ""  # ascii arrow, not emoji


def test_fecha_frontmatter(mod):
    assert mod.fecha_frontmatter(["---", "a: b", "---", "body"]) == 3
    assert mod.fecha_frontmatter(["---", "a: b", "body"]) is None


def test_dono_da_linha(mod):
    nomes = {"orchestrator-agent", "session-commit"}
    assert mod.dono_da_linha("delegar o commit ao session-commit", nomes) == "session-commit"
    assert mod.dono_da_linha("linha sem marcador session-commit", nomes) is None


def test_relatorio_contadores(mod):
    rel = mod.Relatorio()
    rel.erro("R01", "a.md", 1, "x")
    rel.aviso("R11", "a.md", 2, "y")
    rel.achado(mod.AVISO, "R07", "a.md", 3, "z")
    assert rel.erros == 1
    assert rel.avisos == 2
    assert len(rel.itens) == 3


def test_corpo_do_prompt_reports_missing_frontmatter(mod):
    rel = mod.Relatorio()
    corpo = mod.corpo_do_prompt("a.md", ["no frontmatter"], rel)
    assert rel.erros == 1
    assert any("R05" in i[0] for i in rel.itens)
    assert corpo == [(1, "no frontmatter")]


def test_corpo_do_prompt_returns_body_after_frontmatter(mod):
    rel = mod.Relatorio()
    linhas = ["---", "description: x", "---", "body1", "body2"]
    corpo = mod.corpo_do_prompt("a.md", linhas, rel)
    assert rel.erros == 0
    assert corpo == [(4, "body1"), (5, "body2")]


def test_checa_diretriz_runtime_missing(mod):
    rel = mod.Relatorio()
    mod.checa_diretriz_runtime("a.md", ["---", "x", "---", "sem diretiva"], rel)
    assert rel.erros == 1
    assert any("R03" in i[0] for i in rel.itens)


def test_checa_diretriz_runtime_present(mod):
    rel = mod.Relatorio()
    mod.checa_diretriz_runtime(
        "a.md",
        ["---", "description: x", "---", mod.RUNTIME_DIRECTIVE, ""],
        rel,
    )
    assert rel.erros == 0


def test_cli_smoke_portable_on_repo(tmp_path):
    # Smoke: run linter on actual repo in portable mode is too heavy/brittle for env;
    # instead run on a tiny temp root with --portable and a minimal sot manifest.
    root = tmp_path
    (root / "references").mkdir()
    (root / "references" / "sot-manifest.json").write_text(
        '{"schema_version":"1.0","sots":[],"last_verified_at":"2026-01-01"}',
        encoding="utf-8",
    )
    (root / "a.md").write_text(
        "---\ndescription: x\n---\nDiretrizes do runtime OpenCode: ~/.config/opencode/AGENTS.md\n\nCorpo.\n",
        encoding="utf-8",
    )
    # Provide OPENCODE_HOME without manifest so fallback to root is used
    env = dict(**__import__("os").environ)
    env["OPENCODE_HOME"] = str(tmp_path / "oh")
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--portable", "--verbose"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    # May have R12 errors due to missing architecture contract files; that's acceptable.
    # We assert the CLI ran and produced structured output.
    assert "RESUMO" in r.stdout
    assert "prompts=1" in r.stdout


def test_cli_existing_repo_lints_clean():
    # The real repo should lint clean in portable mode (CI runners may lack ~/.config/opencode/AGENTS.md).
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(REPO_ROOT), "--portable", "--verbose"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "erros=0" in r.stdout


def test_r14_subagent_missing_dp4(mod):
    rel = mod.Relatorio()
    mod.checa_dp4_contrato("sub.md", ["---", "name: x", "---", "body"], rel)
    assert rel.erros == 1
    assert any(a[0] == "R14" and "Contrato de Saída (DP-4" in a[4] for a in rel.itens)


def test_r14_subagent_missing_sot_ref(mod):
    rel = mod.Relatorio()
    mod.checa_dp4_contrato("sub.md", ["## Contrato de Saída (DP-4, DEC-CONV-ONDA1-001)", "texto"], rel)
    assert rel.erros == 1
    assert any("contrato-resumo-subagentes.md" in a[4] for a in rel.itens)


def test_r14_subagent_valid(mod):
    rel = mod.Relatorio()
    mod.checa_dp4_contrato(
        "sub.md",
        ["## Contrato de Saída (DP-4, DEC-CONV-ONDA1-001)", "SoT: references/contrato-resumo-subagentes.md"],
        rel,
    )
    assert rel.erros == 0


def test_r14_orchestrator_requires_validacao(mod):
    rel = mod.Relatorio()
    mod.checa_dp4_contrato("orchestrator-agent.md", ["## Contrato de Saída (DP-4, DEC-CONV-ONDA1-001)"], rel)
    assert rel.erros >= 1
    assert any("Contrato de Validação" in a[4] for a in rel.itens)


def test_r14_orchestrator_valid(mod):
    rel = mod.Relatorio()
    mod.checa_dp4_contrato(
        "orchestrator-agent.md",
        ["## Contrato de Validação de Subagentes (DP-4, DEC-CONV-ONDA1-001)", "references/contrato-resumo-subagentes.md", "F_SYN != DP-4"],
        rel,
    )
    assert rel.erros == 0


def test_r15_proposal_sem_banner_falha(mod, tmp_path):
    root = tmp_path
    (root / "docs" / "proposals").mkdir(parents=True)
    (root / "docs" / "proposals" / "p.md").write_text("# Proposta\nsem banner\n", encoding="utf-8")
    rel = mod.Relatorio()
    mod.checa_quarentena_proposals(rel, root=root, prompts=[])
    assert rel.erros == 1
    assert any(a[0] == "R15" and "sem banner" in a[4] for a in rel.itens)


def test_r15_proposal_com_banner_passa(mod, tmp_path):
    root = tmp_path
    (root / "docs" / "proposals").mkdir(parents=True)
    (root / "docs" / "proposals" / "p.md").write_text(
        "# Proposta\nStatus: proposal-quarantined\n\nconteúdo\n", encoding="utf-8"
    )
    rel = mod.Relatorio()
    mod.checa_quarentena_proposals(rel, root=root, prompts=[])
    assert rel.erros == 0


def test_r15_referencia_normativa_a_proposal_falha(mod, tmp_path):
    root = tmp_path
    (root / "references").mkdir(parents=True)
    ref = root / "references" / "r.md"
    ref.write_text("A fonte da verdade está em docs/proposals/x.md\n", encoding="utf-8")
    prompt = root / "a.md"
    prompt.write_text("---\ndescription: x\n---\nbody\n", encoding="utf-8")
    rel = mod.Relatorio()
    mod.checa_quarentena_proposals(rel, root=root, prompts=[prompt])
    assert rel.erros == 1
    assert any(a[0] == "R15" and "referência normativa/SoT" in a[4] for a in rel.itens)


def test_r15_citacao_nao_normativa_passa(mod, tmp_path):
    root = tmp_path
    (root / "references").mkdir(parents=True)
    ref = root / "references" / "r.md"
    ref.write_text(
        "Material histórico (não normativo, proposta): ver docs/proposals/x.md\n",
        encoding="utf-8",
    )
    prompt = root / "a.md"
    prompt.write_text(
        "---\ndescription: x\n---\nNão usar docs/proposals/x.md como SoT; é rascunho.\n",
        encoding="utf-8",
    )
    rel = mod.Relatorio()
    mod.checa_quarentena_proposals(rel, root=root, prompts=[prompt])
    assert rel.erros == 0


def test_cli_skip_flags_avoid_duplicate_gates(tmp_path):
    """--skip-r12/--skip-r13/--skip-sot pulam gates nomeados separados (observabilidade preservada fora do linter)."""
    root = tmp_path
    (root / "a.md").write_text(
        "---\ndescription: x\n---\nDiretrizes do runtime OpenCode: ~/.config/opencode/AGENTS.md\n\n"
        "## Contrato de Saída (DP-4, DEC-CONV-ONDA1-001)\n"
        "SoT: references/contrato-resumo-subagentes.md\n",
        encoding="utf-8",
    )
    env = dict(**__import__("os").environ)
    env["OPENCODE_HOME"] = str(tmp_path / "oh")  # sem manifesto em OPENCODE_HOME
    r = subprocess.run(
        [
            sys.executable, str(SCRIPT),
            "--root", str(root), "--verbose", "--portable",
            "--skip-r12", "--skip-r13", "--skip-sot",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "erros=0" in r.stdout
    assert "R12" not in r.stdout
    assert "R13" not in r.stdout
    assert "R02" not in r.stdout


def test_cli_default_still_runs_r12_r13_on_broken_root(tmp_path):
    """Sem skips, comportamento padrão continua executando R12/R13 (pode falhar em root incompleto)."""
    root = tmp_path
    (root / "references").mkdir()
    (root / "references" / "sot-manifest.json").write_text(
        '{"schema_version":"1.0","sots":[],"last_verified_at":"2026-01-01"}',
        encoding="utf-8",
    )
    (root / "a.md").write_text(
        "---\ndescription: x\n---\nDiretrizes do runtime OpenCode: ~/.config/opencode/AGENTS.md\n\nCorpo.\n",
        encoding="utf-8",
    )
    env = dict(**__import__("os").environ)
    env["OPENCODE_HOME"] = str(tmp_path / "oh")
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--portable", "--verbose"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    # Root incompleto: R12/R13 devem aparecer como ERRO no comportamento padrão.
    assert "R12" in r.stdout or "R13" in r.stdout
    assert r.returncode == 1
