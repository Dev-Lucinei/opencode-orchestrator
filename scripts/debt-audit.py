#!/usr/bin/env python3
"""Debt audit (read-only) do loop enforcement-observability.

Calcula `open_gaps` exatamente conforme a spec
`docs/loops/enforcement-observability-loop.md` (§Meta):

    open_gaps = gaps_validadores_orfaos        (0..4)
              + gap_event_log_operacional     (0..1)
              + gap_gate_readiness            (0..1)
              + gap_baseline_s3               (0..1)
              + gap_gates_verdes              (0..1)

Cada parcela vale 0 (atendido) ou 1 (aberto), exceto a primeira (0..4).
`open_gaps == 0` é a única definição de sucesso. O script é read-only: não
escreve nada no repositório.

Critérios:
  1. Validadores órfãos: para cada um de validate-fsm-guards.py,
     validate-event-log.py, append-event-log.py, validate-ext-registry.py,
     conta 1 se o nome NÃO aparecer em Makefile, .github/workflows/*.yml ou
     scripts/githooks/pre-commit.
  2. Event log operacional [PROXY VERIFICÁVEL]: conta 0 apenas se
     append-event-log aparecer em orchestrator-agent.md ou
     references/fsm-orchestrator.md E docs/proposals/adr-event-log-emission.md
     existir. (A spec exige emissão real pelo FSM + ADR; o proxy acima é a
     aproximação determinística disponível hoje.)
  3. Gate readiness: 0 se scripts/gate-readiness.py existe e referencia
     "artifact".
  4. Baseline S3: 0 se o campo `baseline` de
     tests/fixtures/s3-payload-real/corpus-manifest.json for um objeto JSON
     (dict) E scripts/validate-s3-corpus-report.py contiver "baseline_drift".
  5. Gates verdes: 0 se `make audit` retornar exit 0 (timeout 180s).

Exit codes: 0 se open_gaps == 0; 2 se open_gaps > 0; 1 em erro do script.
Erro nunca é sucesso.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

VALIDATORS = [
    "validate-fsm-guards.py",
    "validate-event-log.py",
    "append-event-log.py",
    "validate-ext-registry.py",
]

AUDIT_TIMEOUT_S = 180


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _surfaces_text() -> str:
    """Concatena o texto das superfícies de execução (Makefile, CI, pre-commit)."""
    parts = [_read(ROOT / "Makefile")]
    for wf in sorted(glob.glob(str(ROOT / ".github" / "workflows" / "*.yml"))):
        parts.append(_read(Path(wf)))
    parts.append(_read(ROOT / "scripts" / "githooks" / "pre-commit"))
    return "\n".join(parts)


def gaps_validadores_orfaos() -> list[dict]:
    surfaces = _surfaces_text()
    gaps = []
    for name in VALIDATORS:
        referenced = name in surfaces
        gaps.append(
            {
                "id": f"validador_orfao:{name}",
                "aberto": 0 if referenced else 1,
                "detalhe": (
                    f"{name} referenciado em superficie de execucao"
                    if referenced
                    else f"{name} nao referenciado em Makefile/CI/pre-commit"
                ),
            }
        )
    return gaps


def gap_event_log_operacional() -> dict:
    referenced = False
    for rel in ("orchestrator-agent.md", "references/fsm-orchestrator.md"):
        if "append-event-log" in _read(ROOT / rel):
            referenced = True
            break
    adr = (ROOT / "docs" / "proposals" / "adr-event-log-emission.md").is_file()
    aberto = 0 if (referenced and adr) else 1
    return {
        "id": "event_log_operacional",
        "aberto": aberto,
        "detalhe": (
            f"proxy: append-event-log referenciado={referenced}, adr_presente={adr}"
        ),
    }


def gap_gate_readiness() -> dict:
    script = ROOT / "scripts" / "gate-readiness.py"
    exists = script.is_file()
    consumes = exists and "artifact" in _read(script)
    aberto = 0 if (exists and consumes) else 1
    return {
        "id": "gate_readiness",
        "aberto": aberto,
        "detalhe": f"gate-readiness.py existe={exists}, consome_artifact={consumes}",
    }


def gap_baseline_s3() -> dict:
    manifest = ROOT / "tests" / "fixtures" / "s3-payload-real" / "corpus-manifest.json"
    baseline_is_dict = False
    try:
        data = json.loads(_read(manifest))
        baseline_is_dict = isinstance(data.get("baseline"), dict)
    except (json.JSONDecodeError, AttributeError):
        baseline_is_dict = False
    validator = _read(ROOT / "scripts" / "validate-s3-corpus-report.py")
    has_drift = "baseline_drift" in validator
    aberto = 0 if (baseline_is_dict and has_drift) else 1
    return {
        "id": "baseline_s3",
        "aberto": aberto,
        "detalhe": f"baseline_dict={baseline_is_dict}, baseline_drift={has_drift}",
    }


def gap_gates_verdes() -> dict:
    try:
        proc = subprocess.run(
            ["make", "audit"],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=AUDIT_TIMEOUT_S,
            text=True,
        )
        code = proc.returncode
        detail = f"make audit exit={code}"
    except subprocess.TimeoutExpired:
        code = -1
        detail = f"make audit timeout após {AUDIT_TIMEOUT_S}s"
    except OSError as exc:  # make ausente etc.
        code = -1
        detail = f"make audit erro de execucao: {exc}"
    return {"id": "gates_verdes", "aberto": 0 if code == 0 else 1, "detalhe": detail}


def compute() -> dict:
    gaps: list[dict] = []
    gaps.extend(gaps_validadores_orfaos())
    gaps.append(gap_event_log_operacional())
    gaps.append(gap_gate_readiness())
    gaps.append(gap_baseline_s3())
    gaps.append(gap_gates_verdes())
    open_gaps = sum(g["aberto"] for g in gaps)
    fechados = sum(1 for g in gaps if g["aberto"] == 0)
    resumo = (
        f"open_gaps={open_gaps} de {len(gaps)} checks "
        f"({fechados} atendidos); "
        + ("sucesso" if open_gaps == 0 else "gaps abertos")
    )
    return {
        "open_gaps": open_gaps,
        "gaps": gaps,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "resumo": resumo,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="debt-audit.py",
        description=(
            "Audit read-only do loop enforcement-observability. Calcula open_gaps "
            "conforme docs/loops/enforcement-observability-loop.md. Exit 0 se "
            "open_gaps==0, 2 se >0, 1 em erro."
        ),
        epilog="A saída é read-only; nada é escrito no repositório.",
    )
    parser.add_argument("--json", action="store_true", help="Emite o resultado em JSON.")
    args = parser.parse_args(argv)

    try:
        result = compute()
    except Exception as exc:  # erro do próprio script nunca é sucesso
        print(f"debt-audit: erro interno: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result["resumo"])
        for gap in result["gaps"]:
            estado = "ABERTO" if gap["aberto"] else "ok"
            print(f"  [{estado}] {gap['id']}: {gap['detalhe']}")
        print(f"checked_at: {result['checked_at']}")

    return 0 if result["open_gaps"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
