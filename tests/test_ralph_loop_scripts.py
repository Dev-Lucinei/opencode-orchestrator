"""Exercício das scripts ralph-loop (FM-INS-05/06).

Evidência de implementação (não apenas existência): exercita setup-ralph-loop.sh
(--help e criação de state file com RALPH_STATE_FILE em tmp) e stop-hook.sh
(caminho sem state file e caminho seguro sem transcript/HOOK_INPUT). Determinístico,
sem tocar .claude/ real do repo, sem shell=True.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SETUP = REPO_ROOT / "scripts" / "ralph-loop" / "setup-ralph-loop.sh"
STOP = REPO_ROOT / "scripts" / "ralph-loop" / "stop-hook.sh"


def _run_script(
    script: Path,
    args: list[str] | None = None,
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    stdin_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        ["bash", str(script), *(args or [])],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=str(cwd),
        env=merged_env,
        input=stdin_text,
        check=False,
    )


def test_setup_ralph_loop_help_fm_ins_05(tmp_path: Path) -> None:
    """FM-INS-05: --help sai 0 e mostra USAGE/Ralph Loop (contrato de CLI)."""
    assert SETUP.is_file(), f"script ausente: {SETUP}"
    r = _run_script(SETUP, ["--help"], cwd=tmp_path)
    combined = (r.stdout or "") + "\n" + (r.stderr or "")
    assert r.returncode == 0, combined
    assert "Ralph Loop" in combined
    assert "USAGE:" in combined


def test_setup_ralph_loop_creates_state_file_fm_ins_05(tmp_path: Path) -> None:
    """FM-INS-05: cria state file em RALPH_STATE_FILE (tmp) com campos esperados."""
    state_file = tmp_path / "state" / "ralph-loop.local.md"
    r = _run_script(
        SETUP,
        ["--max-iterations", "2", "--completion-promise", "DONE", "meu prompt"],
        cwd=tmp_path,
        env={"RALPH_STATE_FILE": str(state_file)},
    )
    combined = (r.stdout or "") + "\n" + (r.stderr or "")
    assert r.returncode == 0, combined
    assert state_file.is_file(), f"state file não criado: {state_file}\n{combined}"
    content = state_file.read_text(encoding="utf-8")
    assert "iteration: 1" in content
    assert "max_iterations: 2" in content
    assert "completion_promise:" in content
    assert "DONE" in content
    assert "meu prompt" in content
    # Não deve poluir o repo/cwd com o default .claude/.
    assert not (tmp_path / ".claude" / "ralph-loop.local.md").exists()


def test_stop_hook_no_state_file_exits_zero_fm_ins_06(tmp_path: Path) -> None:
    """FM-INS-06: sem state file, stop-hook sai 0 (no-op seguro)."""
    assert STOP.is_file(), f"script ausente: {STOP}"
    missing = tmp_path / "nope" / "missing.md"
    r = _run_script(
        STOP,
        [],
        cwd=tmp_path,
        env={"RALPH_STATE_FILE": str(missing)},
        stdin_text="",
    )
    assert r.returncode == 0, (r.stdout or "") + "\n" + (r.stderr or "")


def test_stop_hook_safe_without_transcript_fm_ins_06(tmp_path: Path) -> None:
    """FM-INS-06: state válido + stdin vazio => exit 0 determinístico (caminho seguro).

    Com HOOK_INPUT vazio e iteração não máxima, o script portado emite warning
    e sai 0 sem remover o state (não trava / não continua loop cego).
    """
    state_file = tmp_path / "ralph-loop.local.md"
    state_file.write_text(
        "---\n"
        "active: true\n"
        "iteration: 1\n"
        "session_id: \n"
        "max_iterations: 5\n"
        'completion_promise: "DONE"\n'
        'started_at: "2026-01-01T00:00:00Z"\n'
        "---\n"
        "\n"
        "meu prompt\n",
        encoding="utf-8",
    )
    r = _run_script(
        STOP,
        [],
        cwd=tmp_path,
        env={"RALPH_STATE_FILE": str(state_file)},
        stdin_text="",
    )
    assert r.returncode == 0, (r.stdout or "") + "\n" + (r.stderr or "")
    # Caminho seguro: não deve remover o state quando não consegue inspecionar transcript.
    assert state_file.exists(), "state file não deveria ser removido no caminho sem transcript"
    combined = (r.stdout or "") + "\n" + (r.stderr or "")
    assert "HOOK_INPUT" in combined, (
        "esperava aviso explícito sobre HOOK_INPUT ausente no caminho seguro\n"
        f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    )
