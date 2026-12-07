"""Exercício wrapper (pytest) do smoke de portabilidade install/uninstall.

Evidência de implementação (FM-INS-01/02/03): executa
`install/smoke-install-portability.sh` em sandbox /tmp (sem tocar HOME real),
confirmando exit code 0 e marcador "SMOKE OK". O smoke exercita install.sh e
uninstall.sh em cenário isolado. Determinístico, sem shell=True.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SMOKE = REPO_ROOT / "install" / "smoke-install-portability.sh"


def test_smoke_install_portability_fm_ins_01_02_03() -> None:
    """FM-INS-01/02/03: smoke install/uninstall em sandbox passa (PASS/SMOKE OK)."""
    assert SMOKE.is_file(), f"smoke script ausente: {SMOKE}"
    r = subprocess.run(
        ["bash", str(SMOKE)],
        capture_output=True,
        text=True,
        timeout=300,
        cwd=str(REPO_ROOT),
        check=False,
    )
    combined = (r.stdout or "") + "\n" + (r.stderr or "")
    assert r.returncode == 0, (
        f"smoke falhou (exit={r.returncode})\nstdout:\n{r.stdout}\n"
        f"stderr:\n{r.stderr}"
    )
    assert "SMOKE OK" in combined, (
        "marcador 'SMOKE OK' não encontrado na saída\n"
        f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    )
