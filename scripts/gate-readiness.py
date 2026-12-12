#!/usr/bin/env python3
"""Gate readiness (read-only) para promoção de gates report-only a bloqueantes.

Calcula, por gate report-only, se há evidência suficiente para promoção com
base no *artifact* do workflow `gate-metrics` (determinístico, sem rede no
cálculo). A promoção em si é Classe C: este script apenas emite o veredito.

Critério de promoção documentado (docs/ARCHITECTURE.md §5.3):
    READY somente se sucessos consecutivos >= --min-runs (default 10)
    E janela em dias >= --min-days (default 14)
    E 0 falhas registradas na sequência.
Anti verdade vacuosa: 0 runs => NOT_READY com razão "sem dados".

Formato do artifact (JSON)::

    {
      "generated_at": "2026-12-05T12:00:00+00:00",
      "runs": [
        {
          "id": 123,
          "created_at": "2026-12-05T12:00:00Z",
          "steps": [
            {
              "name": "S3 corpus report (report-only)",
              "conclusion": "success",
              "outcome": "success"
            }
          ]
        }
      ]
    }

`conclusion` segue o vocabulário do GitHub Actions
(`success|failure|skipped|cancelled|...`). `outcome` (opcional; presente em
artifacts recentes) registra o resultado do step antes de
`continue-on-error`. Regra de veredito: um step conta como **falha** se
`outcome == "failure"` OU `conclusion == "failure"`; conta como **sucesso**
apenas quando `conclusion == "success"` e `outcome` (quando presente) não é
`failure`. Artifacts antigos sem `outcome` continuam válidos
(compatibilidade).

Modos:
  --artifact PATH      (principal) lê o artifact JSON do disco.
  --collect            monta o artifact via `gh` (subprocess) a partir do
                       histórico de runs. Se `gh`/rede falhar, emite
                       `[LACUNA]` e sai com código 3 (NUNCA inventa dados).
                       Use --output para gravar o artifact coletado.

Saída: humana por padrão; `--json` emite
`{"generated_at", "min_runs", "min_days", "gates": [
  {gate, runs, consecutive_successes, failures, window_days, verdict, reason}
]}`.

Exit codes:
  0 relatório gerado (independente de READY/NOT_READY)
  2 artifact inválido
  3 coleta indisponível (`[LACUNA]`: gh/rede ausente)
  1 erro inesperado do script
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Gates report-only acompanhados (nomes de step em .github/workflows/ci.yml).
GATES = [
    "Contract validators (report-only)",
    "Gates matrix anti-drift (report-only)",
    "S3 corpus report (report-only)",
    "Validators wiring (report-only)",
    "Deterministic FSM (report-only)",
]

DEFAULT_MIN_RUNS = 10
DEFAULT_MIN_DAYS = 14
GH_TIMEOUT_S = 60
GH_RUN_LIMIT = 50


class ArtifactError(ValueError):
    """Artifact ausente/malformado (=> exit 2)."""


class CollectUnavailable(RuntimeError):
    """`gh`/rede indisponível para coleta (=> exit 3, [LACUNA])."""


def parse_iso(value: str) -> datetime:
    """Parse ISO-8601 tolerando sufixo `Z` e datas sem timezone."""
    if not isinstance(value, str):
        raise ArtifactError(f"created_at deve ser string ISO-8601, recebido {type(value).__name__}")
    text = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ArtifactError(f"created_at inválido: {value!r} ({exc})") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def validate_artifact(data: object) -> list[dict]:
    """Valida a estrutura mínima do artifact e retorna a lista de runs."""
    if not isinstance(data, dict):
        raise ArtifactError("artifact deve ser um objeto JSON")
    runs = data.get("runs")
    if not isinstance(runs, list):
        raise ArtifactError("artifact.runs deve ser uma lista")
    for idx, run in enumerate(runs):
        if not isinstance(run, dict):
            raise ArtifactError(f"runs[{idx}] deve ser um objeto")
        if "created_at" not in run:
            raise ArtifactError(f"runs[{idx}] sem created_at")
        parse_iso(run["created_at"])
        steps = run.get("steps", [])
        if not isinstance(steps, list):
            raise ArtifactError(f"runs[{idx}].steps deve ser uma lista")
        for sidx, step in enumerate(steps):
            if not isinstance(step, dict) or not isinstance(step.get("name"), str):
                raise ArtifactError(f"runs[{idx}].steps[{sidx}] inválido (name ausente)")
    return runs


def _step_status(run: dict, gate: str) -> tuple[str, str | None] | None:
    """(conclusion, outcome) do step `gate`, ou None se ausente.

    `outcome` é None quando o artifact é antigo e não traz o campo
    (compatibilidade retroativa).
    """
    for step in run.get("steps", []):
        if step.get("name") == gate:
            outcome = step.get("outcome")
            return str(step.get("conclusion", "")), (str(outcome) if outcome is not None else None)
    return None


def _is_failure(conclusion: str, outcome: str | None) -> bool:
    """Falha se outcome==failure OU conclusion==failure."""
    return outcome == "failure" or conclusion == "failure"


def _is_success(conclusion: str, outcome: str | None) -> bool:
    """Sucesso somente quando conclusion==success e outcome não contradiz."""
    return conclusion == "success" and outcome != "failure"


def evaluate_gate(runs: list[dict], gate: str, min_runs: int, min_days: int) -> dict:
    """Calcula o veredito de prontidão para um gate."""
    considered = []
    for run in runs:
        status = _step_status(run, gate)
        if status is None:
            continue  # step ausente neste run: ignorado
        conclusion, outcome = status
        considered.append((parse_iso(run["created_at"]), conclusion, outcome))

    # Mais recente primeiro.
    considered.sort(key=lambda item: item[0], reverse=True)
    total_runs = len(considered)

    if total_runs == 0:
        return {
            "gate": gate,
            "runs": 0,
            "consecutive_successes": 0,
            "failures": 0,
            "window_days": 0.0,
            "verdict": "NOT_READY",
            "reason": "sem dados",
        }

    consecutive = 0
    for _, conclusion, outcome in considered:
        if _is_success(conclusion, outcome):
            consecutive += 1
        else:
            break

    failures = sum(1 for _, conclusion, outcome in considered if _is_failure(conclusion, outcome))

    if consecutive >= 2:
        newest = considered[0][0]
        oldest_in_streak = considered[consecutive - 1][0]
        window_days = (newest - oldest_in_streak).total_seconds() / 86400.0
    else:
        window_days = 0.0

    reasons: list[str] = []
    if consecutive < min_runs:
        reasons.append(f"sucessos consecutivos insuficientes ({consecutive} < {min_runs})")
    if window_days < min_days:
        reasons.append(f"janela insuficiente ({window_days:.1f} < {min_days} dias)")
    if failures > 0:
        reasons.append(f"{failures} falha(s) registrada(s)")

    ready = not reasons
    return {
        "gate": gate,
        "runs": total_runs,
        "consecutive_successes": consecutive,
        "failures": failures,
        "window_days": round(window_days, 2),
        "verdict": "READY" if ready else "NOT_READY",
        "reason": "pronto para promoção" if ready else "; ".join(reasons),
    }


def build_report(runs: list[dict], min_runs: int, min_days: int, generated_at: str) -> dict:
    return {
        "generated_at": generated_at,
        "min_runs": min_runs,
        "min_days": min_days,
        "gates": [evaluate_gate(runs, gate, min_runs, min_days) for gate in GATES],
    }


def _run_gh(args: list[str]) -> str:
    try:
        proc = subprocess.run(
            ["gh", *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=GH_TIMEOUT_S,
            text=True,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CollectUnavailable(f"gh não executável: {exc}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else f"exit={proc.returncode}"
        raise CollectUnavailable(f"gh {' '.join(args)} falhou: {tail}")
    return proc.stdout


def collect_artifact() -> dict:
    """Monta o artifact a partir do histórico de runs via `gh` (nunca inventa)."""
    if shutil.which("gh") is None:
        raise CollectUnavailable("gh não encontrado no PATH")
    raw = _run_gh(
        [
            "run",
            "list",
            "--limit",
            str(GH_RUN_LIMIT),
            "--json",
            "databaseId,createdAt,conclusion,workflowName",
        ]
    )
    try:
        listed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CollectUnavailable(f"gh run list retornou JSON inválido: {exc}") from exc
    if not isinstance(listed, list):
        raise CollectUnavailable("gh run list retornou formato inesperado")

    runs: list[dict] = []
    for entry in listed:
        run_id = entry.get("databaseId")
        created_at = entry.get("createdAt")
        if run_id is None or not created_at:
            continue
        view_raw = _run_gh(["run", "view", str(run_id), "--json", "jobs"])
        try:
            view = json.loads(view_raw)
        except json.JSONDecodeError as exc:
            raise CollectUnavailable(f"gh run view {run_id} retornou JSON inválido: {exc}") from exc
        steps: list[dict] = []
        for job in view.get("jobs", []) if isinstance(view, dict) else []:
            for step in job.get("steps", []) if isinstance(job, dict) else []:
                name = step.get("name")
                if isinstance(name, str):
                    rec = {"name": name, "conclusion": step.get("conclusion", "")}
                    if "outcome" in step:
                        rec["outcome"] = step.get("outcome", "")
                    steps.append(rec)
        runs.append({"id": run_id, "created_at": created_at, "steps": steps})

    return {"generated_at": datetime.now(timezone.utc).isoformat(), "runs": runs}


def _print_human(report: dict) -> None:
    print(f"gate-readiness: min_runs={report['min_runs']} min_days={report['min_days']}")
    for gate in report["gates"]:
        print(
            f"  [{gate['verdict']}] {gate['gate']}: "
            f"runs={gate['runs']} consecutivos={gate['consecutive_successes']} "
            f"falhas={gate['failures']} janela={gate['window_days']}d "
            f"({gate['reason']})"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gate-readiness.py",
        description=(
            "Calcula prontidão de promoção de gates report-only a bloqueantes a "
            "partir do artifact do workflow gate-metrics. READY exige >= min-runs "
            "sucessos consecutivos, janela >= min-days e 0 falhas; 0 runs => "
            "NOT_READY 'sem dados'. Exit: 0 relatório, 2 artifact inválido, 3 coleta [LACUNA]."
        ),
        epilog=(
            "Formato do artifact: {\"generated_at\": ISO, \"runs\": [{\"id\": int, "
            "\"created_at\": ISO, \"steps\": [{\"name\": str, \"conclusion\": "
            "\"success|failure|skipped|...\"}]}]}. --collect usa gh (sem rede no cálculo)."
        ),
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--artifact", metavar="PATH", help="Lê o artifact JSON do disco.")
    source.add_argument(
        "--collect",
        action="store_true",
        help="Monta o artifact via gh a partir do histórico de runs ([LACUNA]/exit 3 se indisponível).",
    )
    parser.add_argument("--output", metavar="PATH", help="Com --collect: grava o artifact coletado.")
    parser.add_argument("--min-runs", type=int, default=DEFAULT_MIN_RUNS, help=f"Sucessos consecutivos mínimos (default {DEFAULT_MIN_RUNS}).")
    parser.add_argument("--min-days", type=int, default=DEFAULT_MIN_DAYS, help=f"Janela mínima em dias (default {DEFAULT_MIN_DAYS}).")
    parser.add_argument("--json", action="store_true", help="Emite o relatório em JSON.")
    args = parser.parse_args(argv)

    try:
        if args.collect:
            artifact = collect_artifact()
            if args.output:
                Path(args.output).write_text(
                    json.dumps(artifact, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                print(f"artifact coletado em {args.output}", file=sys.stderr)
            else:
                print(json.dumps(artifact, ensure_ascii=False, indent=2))
                return 0
            data = artifact
        else:
            path = Path(args.artifact)
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except OSError as exc:
                raise ArtifactError(f"artifact inacessível: {exc}") from exc
            except json.JSONDecodeError as exc:
                raise ArtifactError(f"artifact não é JSON válido: {exc}") from exc
    except CollectUnavailable as exc:
        print(f"[LACUNA] coleta indisponível: {exc}", file=sys.stderr)
        return 3
    except ArtifactError as exc:
        print(f"gate-readiness: artifact inválido: {exc}", file=sys.stderr)
        return 2

    try:
        runs = validate_artifact(data)
        generated_at = str(data.get("generated_at", "desconhecido"))
        report = build_report(runs, args.min_runs, args.min_days, generated_at)
    except ArtifactError as exc:
        print(f"gate-readiness: artifact inválido: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_human(report)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # erro do próprio script nunca é sucesso
        print(f"gate-readiness: erro interno: {exc}", file=sys.stderr)
        sys.exit(1)
