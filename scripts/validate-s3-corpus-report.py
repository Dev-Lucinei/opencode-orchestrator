#!/usr/bin/env python3
"""Relatório observável report-only para corpus S3 (payload real/representativo).

Executa validadores sobre o corpus e produz relatório de ruído.
NÃO bloqueia (exit 0 por padrão), exceto erros de uso/infraestrutura do próprio script.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS = REPO_ROOT / "tests" / "fixtures" / "s3-payload-real"
DEFAULT_MANIFEST = "corpus-manifest.json"
SUBAGENT_SUMMARY = REPO_ROOT / "scripts" / "validate-subagent-summary.py"
CONTRACT_SCHEMAS = REPO_ROOT / "scripts" / "validate-contract-schemas.py"

# Métricas numéricas comparáveis entre baseline (manifest) e resumo observado.
BASELINE_METRICS = ("entries", "runs", "matches", "false_positives", "false_negatives", "infra_errors")
# Nome da métrica na baseline -> chave correspondente em summarize().
SUMMARY_KEY = {
    "entries": "entries",
    "runs": "runs_total",
    "matches": "matches",
    "false_positives": "false_positives",
    "false_negatives": "false_negatives",
    "infra_errors": "infra_errors",
}


def _parse_legacy_baseline(text: str) -> dict[str, int]:
    """Extrai pares chave=valor numéricos de uma baseline string legada."""
    pairs: dict[str, int] = {}
    for key, value in re.findall(r"([A-Za-z_]+)\s*=\s*(-?\d+)", text):
        pairs[key] = int(value)
    return pairs


def parse_baseline(raw: Any) -> tuple[str, dict[str, int] | None, str]:
    """Normaliza a baseline do manifest.

    Retorna (source, metrics, note) onde source ∈ {structured, legacy, unknown}.
    Suporta o formato estruturado (dict) e o formato legado (string com pares
    `chave=valor`); nunca lança exceção para entradas inválidas.
    """
    if isinstance(raw, dict):
        metrics: dict[str, int] = {}
        for key in BASELINE_METRICS:
            value = raw.get(key)
            if isinstance(value, bool) or not isinstance(value, int):
                return ("unknown", None, f"baseline dict sem métrica numérica válida: {key}")
            metrics[key] = value
        note = str(raw.get("note") or raw.get("date") or "baseline estruturada")
        return ("structured", metrics, note)
    if isinstance(raw, str) and raw.strip():
        parsed = _parse_legacy_baseline(raw)
        if all(key in parsed for key in BASELINE_METRICS):
            return ("legacy", {key: parsed[key] for key in BASELINE_METRICS}, "baseline string legada (chave=valor)")
        return ("unknown", None, "baseline string não parseável em pares chave=valor completos")
    return ("unknown", None, "baseline ausente ou de tipo não suportado")


def compute_baseline_drift(summary: dict[str, Any], baseline: dict[str, int]) -> dict[str, Any]:
    """Compara o resumo atual com a baseline e sinaliza regressão."""
    deltas = {key: int(summary[SUMMARY_KEY[key]]) - int(baseline[key]) for key in BASELINE_METRICS}
    regression = (
        deltas["false_positives"] > 0
        or deltas["false_negatives"] > 0
        or deltas["infra_errors"] > 0
        or deltas["matches"] < 0
    )
    return {"regression": regression, "deltas": deltas, "baseline": dict(baseline)}


def load_manifest(corpus: Path, manifest_name: str) -> dict[str, Any]:
    mp = corpus / manifest_name
    data = json.loads(mp.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise ValueError(f"manifest inválido: {mp}")
    return data


def run_subagent_summary(path: Path) -> dict[str, Any]:
    cmd = [sys.executable, str(SUBAGENT_SUMMARY), "--input", str(path)]
    p = subprocess.run(cmd, capture_output=True, text=True, check=False)
    out = (p.stdout or "").strip()
    ok = p.returncode == 0
    errors = [ln[2:].strip() for ln in out.splitlines() if ln.startswith("- ")]
    return {"validator": "subagent-summary", "ok": ok, "exit_code": p.returncode, "errors": errors, "stdout": out}


def run_contract_schemas(path: Path, contract_type: str) -> dict[str, Any]:
    cmd = [sys.executable, str(CONTRACT_SCHEMAS), "--type", contract_type, "--input", str(path), "--json"]
    p = subprocess.run(cmd, capture_output=True, text=True, check=False)
    raw = (p.stdout or "").strip()
    payload: dict[str, Any] | None = None
    errors: list[str] = []
    ok = p.returncode == 0
    try:
        payload = json.loads(raw) if raw else None
    except Exception:
        payload = None
    if isinstance(payload, dict):
        ok = bool(payload.get("ok", ok))
        errs = payload.get("errors")
        if isinstance(errs, list):
            errors = [str(x) for x in errs]
    elif not ok:
        errors = [raw or f"exit={p.returncode}"]
    return {
        "validator": "contract-schemas",
        "contract_type": contract_type,
        "ok": ok,
        "exit_code": p.returncode,
        "errors": errors,
        "schema": (payload or {}).get("schema") if isinstance(payload, dict) else None,
    }


def evaluate_entry(corpus: Path, entry: dict[str, Any]) -> dict[str, Any]:
    rel = str(entry.get("path", ""))
    path = (corpus / rel).resolve()
    expected = str(entry.get("expected", "")).lower()
    validators = entry.get("validators", [])
    contract_type = str(entry.get("contract_type", ""))
    result: dict[str, Any] = {
        "path": rel,
        "contract_type": contract_type,
        "expected": expected,
        "category": entry.get("category", "unknown"),
        "notes": entry.get("notes", ""),
        "exists": path.exists(),
        "runs": [],
        "mismatches": [],
    }
    if not path.exists():
        result["mismatches"].append({
            "kind": "infra",
            "validator": "*",
            "detail": f"arquivo ausente: {path}",
        })
        return result

    for v in validators:
        if v == "subagent-summary":
            run = run_subagent_summary(path)
        elif v == "contract-schemas":
            run = run_contract_schemas(path, contract_type)
        else:
            run = {"validator": v, "ok": False, "exit_code": 2, "errors": [f"validador desconhecido: {v}"]}
        observed = "valid" if run.get("ok") else "invalid"
        run["observed"] = observed
        run["matches_expected"] = (observed == expected)
        if observed != expected:
            kind = "false_positive" if expected == "valid" else "false_negative"
            result["mismatches"].append({
                "kind": kind,
                "validator": v,
                "expected": expected,
                "observed": observed,
                "errors": run.get("errors", []),
            })
        result["runs"].append(run)
    return result


def category_bucket(category: Any) -> str:
    """Normaliza a categoria de uma entrada para {real, representative, unknown}."""
    normalized = str(category or "").strip().lower()
    if normalized in ("real", "representative"):
        return normalized
    return "unknown"


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    runs_total = sum(len(r.get("runs", [])) for r in results)
    mismatches = [m for r in results for m in r.get("mismatches", [])]
    fps = [m for m in mismatches if m.get("kind") == "false_positive"]
    fns = [m for m in mismatches if m.get("kind") == "false_negative"]
    infra = [m for m in mismatches if m.get("kind") == "infra"]
    by_validator: dict[str, dict[str, int]] = {}
    by_category: dict[str, int] = {"real": 0, "representative": 0, "unknown": 0}
    for r in results:
        by_category[category_bucket(r.get("category"))] += 1
        for run in r.get("runs", []):
            v = str(run.get("validator"))
            bv = by_validator.setdefault(v, {"runs": 0, "matches": 0, "mismatches": 0})
            bv["runs"] += 1
            if run.get("matches_expected"):
                bv["matches"] += 1
            else:
                bv["mismatches"] += 1
    return {
        "entries": len(results),
        "runs_total": runs_total,
        "matches": runs_total - len(fps) - len(fns) - len(infra),
        "false_positives": len(fps),
        "false_negatives": len(fns),
        "infra_errors": len(infra),
        "mismatches_total": len(mismatches),
        "by_validator": by_validator,
        "by_category": by_category,
    }


def build_report(corpus: Path, manifest: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
    summary = summarize(results)
    baseline_raw = manifest.get("baseline")
    baseline_source, baseline_metrics, baseline_note = parse_baseline(baseline_raw)
    baseline_known = baseline_metrics is not None
    baseline_drift: dict[str, Any] | None = None
    if baseline_metrics is not None:
        baseline_drift = compute_baseline_drift(summary, baseline_metrics)
        baseline_drift["baseline_source"] = baseline_source
        baseline_drift["note"] = baseline_note
    real_entries = summary["by_category"]["real"]
    representative_entries = summary["by_category"]["representative"]
    # Anti-vacuidade: sem entradas `real`, a cobertura de payload real é [LACUNA],
    # nunca "aprovada" por ausência de amostras.
    real_payload_status = "present" if real_entries > 0 else "[LACUNA]"
    real_payload_note = (
        f"Payload real: {real_entries} entrada(s) `real`; "
        f"representativo: {representative_entries} entrada(s). "
    )
    if real_entries > 0:
        real_payload_note += "Baseline com payload real presente; verificar proveniência/redação no manifest."
    else:
        real_payload_note += (
            "[LACUNA] cobertura de payload real ausente: corpus atual é representativo; "
            "calibração com payload real é escopo de B2 (ver docs/proposals/s3-real-payload-calibration.md)."
        )
    return {
        "kind": "s3-corpus-observability-report",
        "version": 1,
        "report_only": True,
        "blocking": False,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "corpus_dir": str(corpus),
        "manifest_version": manifest.get("version"),
        "manifest_baseline": baseline_raw if baseline_raw is not None else "[LACUNA]",
        "baseline_known": baseline_known,
        "baseline_source": baseline_source,
        "baseline_note": baseline_note,
        "baseline_drift": baseline_drift,
        "failure_path": {
            "on_payload_failure": "Registrar mismatch no relatório; não bloquear merge/execução (report-only). Tratar como sinal observável para calibração S3.",
            "report_location": "stdout (JSON/humano) e/ou arquivo passado via --output.",
            "calibration": "Revisar mismatches, classificar como ruído do validador, fixture representativa mal calibrada ou regra ambígua; atualizar manifest/fixtures/validador com evidência.",
            "promotion_policy": "Somente promover a gate bloqueante após evidência de baixo ruído e decisão explícita (S3/S4 política do repo).",
        },
        "summary": summary,
        "noise_assessment": {
            "false_positive_rate": (summary["false_positives"] / summary["runs_total"]) if summary["runs_total"] else None,
            "false_negative_rate": (summary["false_negatives"] / summary["runs_total"]) if summary["runs_total"] else None,
            "baseline_known": baseline_known,
            "observed_false_positives": summary["false_positives"],
            "observed_false_negatives": summary["false_negatives"],
            "real_entries": real_entries,
            "representative_entries": representative_entries,
            "real_payload_status": real_payload_status,
            "notes": real_payload_note,
        },
        "results": results,
    }


def render_human(report: dict[str, Any]) -> str:
    s = report["summary"]
    lines = []
    lines.append("# S3 Corpus Observability Report (report-only)")
    lines.append(f"- generated_at: {report['generated_at']}")
    lines.append(f"- corpus_dir: {report['corpus_dir']}")
    lines.append(f"- report_only: {report['report_only']} blocking: {report['blocking']}")
    lines.append(f"- manifest_baseline: {report['manifest_baseline']}")
    lines.append(f"- baseline_source: {report['baseline_source']} baseline_known: {report['baseline_known']}")
    drift = report.get("baseline_drift")
    if isinstance(drift, dict):
        lines.append(f"- baseline_drift: regression={drift['regression']} deltas={drift['deltas']}")
    else:
        lines.append(f"- baseline_drift: n/a ({report.get('baseline_note')})")
    lines.append("")
    lines.append("## Summary")
    lines.append(f"- entries: {s['entries']}")
    cat = s.get("by_category", {})
    lines.append(
        f"- by_category: real={cat.get('real', 0)} "
        f"representative={cat.get('representative', 0)} unknown={cat.get('unknown', 0)}"
    )
    na = report.get("noise_assessment", {})
    lines.append(
        f"- real_payload_status: {na.get('real_payload_status', '[LACUNA]')} "
        f"(real_entries={na.get('real_entries', 0)} "
        f"representative_entries={na.get('representative_entries', 0)})"
    )
    lines.append(f"- runs_total: {s['runs_total']}")
    lines.append(f"- matches: {s['matches']}")
    lines.append(f"- false_positives: {s['false_positives']}")
    lines.append(f"- false_negatives: {s['false_negatives']}")
    lines.append(f"- infra_errors: {s['infra_errors']}")
    for v, bv in s.get("by_validator", {}).items():
        lines.append(f"- validator[{v}]: runs={bv['runs']} matches={bv['matches']} mismatches={bv['mismatches']}")
    lines.append("")
    lines.append("## Failure path")
    fp = report["failure_path"]
    for k in ["on_payload_failure", "report_location", "calibration", "promotion_policy"]:
        lines.append(f"- {k}: {fp[k]}")
    lines.append("")
    lines.append("## Mismatches")
    any_m = False
    for r in report["results"]:
        for m in r.get("mismatches", []):
            any_m = True
            lines.append(f"- [{m.get('kind')}] {r['path']} validator={m.get('validator')} expected={m.get('expected')} observed={m.get('observed')}")
            for err in (m.get("errors") or [])[:3]:
                lines.append(f"  - err: {err}")
    if not any_m:
        lines.append("- none")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="S3 corpus observability report (report-only, non-blocking)")
    ap.add_argument("--corpus", default=str(DEFAULT_CORPUS), help="Diretório do corpus S3")
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST, help="Nome do manifest dentro do corpus")
    ap.add_argument("--json", action="store_true", help="Saída JSON")
    ap.add_argument("--output", help="Arquivo de saída (opcional)")
    ap.add_argument("--strict-exit", action="store_true", help="NÃO USAR EM CI report-only: retorna 1 se houver mismatches (apenas calibração local)")
    args = ap.parse_args()

    corpus = Path(args.corpus).resolve()
    try:
        manifest = load_manifest(corpus, args.manifest)
    except Exception as ex:
        msg = f"ERRO report-only: falha ao carregar manifest: {ex}"
        print(msg, file=sys.stderr)
        print(json.dumps({"ok": False, "report_only": True, "error": str(ex)}))
        return 0  # report-only: não bloquear por infra do corpus; sinal no stderr/stdout

    results = [evaluate_entry(corpus, e) for e in manifest.get("entries", [])]
    report = build_report(corpus, manifest, results)
    out = json.dumps(report, ensure_ascii=False, indent=2) + "\n" if args.json else render_human(report)

    if args.output:
        op = Path(args.output).resolve()
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(out, encoding="utf-8")
    print(out, end="")

    if args.strict_exit and report["summary"]["mismatches_total"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
