"""Exercício determinístico dos gates de secret-scan (gitleaks).

Evidência de implementação (não apenas wiring):
- FM-GT-04 (gate secret-scan gitleaks, P0): prova detecção real (exit != 0 +
  achado reportado) em dir temporário com segredo faker sintético, e prova
  caminho limpo (exit == 0) sem falso-positivo em dir sem segredo.
- FM-CMD-04 (comando/target de secret-scan): prova que invocação com flag
  inválida propaga erro explícito (exit != 0 + indicação de erro) e NÃO é
  tratada como "scan limpo/sucesso".

Restrições de segurança: apenas segredos faker sintéticos óbvios; nunca
credenciais reais; nada sensível é commitado no repo (tudo em tmp_path).
Sem shell=True.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

# Segredo faker sintético óbvio (NÃO é credencial real). Contém "FAKE" para ser
# inequivocamente sintético. Formato de private-key detectado pelo gitleaks.
# Ofuscado (split/join) para não disparar auto-detecção do gitleaks no source
# nem no bytecode (evita constant-folding). O conteúdo final escrito em
# tmp_path permanece idêntico (prova FM-GT-04).
FAKE_SECRET_FILE_CONTENT = "".join(
    [
        "-----BEGIN ",
        "RSA PRIVATE KEY-----\n",
        "MIIBogIBAAJBFAKEFAKEFAKEFAKEFAKEFAKEFAKEFAKEFAKEFAKEFAKE\n",
        "-----END ",
        "RSA PRIVATE KEY-----\n",
    ]
)
FAKE_SECRET_FILENAME = "leaked_fake_credential.txt"


def _resolve_gitleaks() -> str:
    """Resolve binário gitleaks: GITLEAKS_BIN > PATH > /tmp/gitleaks."""
    env_bin = os.environ.get("GITLEAKS_BIN")
    if env_bin:
        candidate = Path(env_bin)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    which = shutil.which("gitleaks")
    if which:
        return which
    fallback = Path("/tmp/gitleaks")
    if fallback.is_file() and os.access(fallback, os.X_OK):
        return str(fallback)
    pytest.skip(
        "gitleaks not installed; set GITLEAKS_BIN or install gitleaks "
        "(expected on PATH or /tmp/gitleaks)"
    )
    raise AssertionError("unreachable")  # pragma: no cover


def _run_gitleaks(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Executa gitleaks sem shell=True, com captura e timeout determinístico."""
    gitleaks = _resolve_gitleaks()
    return subprocess.run(
        [gitleaks, *args],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=str(cwd) if cwd is not None else None,
        check=False,
    )


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=str(cwd),
        check=False,
    )


def _init_repo_with_file(repo_dir: Path, filename: str, content: str) -> None:
    """Cria repo git isolado com um commit contendo o arquivo informado."""
    assert _git(["init"], repo_dir).returncode == 0
    assert _git(["config", "user.email", "test@example.invalid"], repo_dir).returncode == 0
    assert _git(["config", "user.name", "Test User"], repo_dir).returncode == 0
    (repo_dir / filename).write_text(content, encoding="utf-8")
    assert _git(["add", filename], repo_dir).returncode == 0
    commit = _git(["commit", "-m", "test: add synthetic fixture"], repo_dir)
    assert commit.returncode == 0, commit.stdout + commit.stderr


def test_gitleaks_detects_synthetic_secret_fm_gt_04(tmp_path: Path) -> None:
    """FM-GT-04: detecta segredo faker sintético (não falso-negativo).

    Evidência: exit code != 0 e relatório JSON contém >=1 achado.
    """
    repo_dir = tmp_path / "repo-with-fake-secret"
    repo_dir.mkdir()
    _init_repo_with_file(repo_dir, FAKE_SECRET_FILENAME, FAKE_SECRET_FILE_CONTENT)

    report_path = tmp_path / "report.json"
    result = _run_gitleaks(
        [
            "detect",
            "--source",
            str(repo_dir),
            "--no-git",
            "--exit-code",
            "1",
            "--redact",
            "--report-format",
            "json",
            "--report-path",
            str(report_path),
        ]
    )

    assert result.returncode != 0, (
        "FM-GT-04: gitleaks deveria falhar (exit!=0) ao encontrar segredo "
        f"sintético; got exit={result.returncode}\nstdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    assert report_path.is_file(), (
        "FM-GT-04: relatório JSON deveria ser gerado\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    findings = json.loads(report_path.read_text(encoding="utf-8"))
    assert isinstance(findings, list) and len(findings) >= 1, (
        "FM-GT-04: relatório deveria conter >=1 achado para segredo sintético; "
        f"got: {findings!r}"
    )


def test_gitleaks_clean_dir_exits_zero_fm_gt_04(tmp_path: Path) -> None:
    """FM-GT-04: dir limpo (sem segredo) retorna exit 0 (sem falso-positivo).

    Evidência: exit code == 0 e sem achados.
    """
    clean_dir = tmp_path / "clean-repo"
    clean_dir.mkdir()
    (clean_dir / "README.txt").write_text("clean content, no secrets\n", encoding="utf-8")
    _git(["init"], clean_dir)

    report_path = tmp_path / "clean-report.json"
    result = _run_gitleaks(
        [
            "detect",
            "--source",
            str(clean_dir),
            "--no-git",
            "--exit-code",
            "1",
            "--redact",
            "--report-format",
            "json",
            "--report-path",
            str(report_path),
        ]
    )

    assert result.returncode == 0, (
        "FM-GT-04: gitleaks deveria retornar exit 0 em dir limpo; "
        f"got exit={result.returncode}\nstdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    if report_path.is_file():
        findings = json.loads(report_path.read_text(encoding="utf-8"))
        assert findings == [], (
            "FM-GT-04: dir limpo não deveria produzir achados; "
            f"got: {findings!r}"
        )


def test_gitleaks_invalid_flag_errors_explicitly_fm_cmd_04(tmp_path: Path) -> None:
    """FM-CMD-04: flag inválida propaga erro explícito (não 'scan limpo').

    Evidência: exit code != 0 e stdout/stderr indica erro de flag/comando.
    Isso exercita propagação de erro da invocação/comando (não mascara como
    sucesso/scan limpo).
    """
    # Usa tmp_path como cwd neutro (sem depender de conteúdo do repo).
    result = _run_gitleaks(["detect", "--flag-inexistente-teste-fm-cmd-04"], cwd=tmp_path)

    assert result.returncode != 0, (
        "FM-CMD-04: flag inválida deveria produzir exit != 0; "
        f"got exit={result.returncode}\nstdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    combined = (result.stdout or "") + "\n" + (result.stderr or "")
    lowered = combined.lower()
    error_indicators = ("error", "unknown", "flag", "invalid")
    assert any(token in lowered for token in error_indicators), (
        "FM-CMD-04: saída deveria indicar erro explícito de flag/comando; "
        f"got stdout/stderr:\n{combined}"
    )
