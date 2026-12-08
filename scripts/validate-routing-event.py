#!/usr/bin/env python3
"""Validador REPORT-ONLY de eventos de roteamento (routing-event.v1, PROPOSTA L5).

Domínio separado do Event Log Geral. Stdlib-only, Python 3.8+.
NÃO é gate normativo; não altera SoTs/contratos/FSM.

Uso:
  python3 scripts/validate-routing-event.py --input /path/to/routing-events.jsonl [--json]
  cat routing-events.jsonl | python3 scripts/validate-routing-event.py --input -

Exit: 0 por padrão (report-only, inclusive com issues); 2 uso/arquivo/parse.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "routing-event.v1"
ALLOWED_ETAPA = {"F_IN", "F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"}
ALLOWED_DECISAO = {"usou", "nao_usou"}
ALLOWED_BUDGET = {"C0", "C1", "C2", "C3", "C4", "C5", "C6"}
REQUIRED = [
    "schema_version",
    "ts",
    "etapa_fsm",
    "capability_id",
    "decisao",
    "gatilho_avaliado",
    "motivo",
    "evidencia_ref",
]
OPTIONAL = ["episode_id", "scope_key", "budget_classe", "truncamento"]
ROOT_ALLOWED = set(REQUIRED) | set(OPTIONAL)


@dataclass
class Err:
    line: int
    code: str
    msg: str


def parse_ts(v: Any) -> bool:
    if not isinstance(v, str) or not v.strip():
        return False
    try:
        datetime.fromisoformat(v.replace("Z", "+00:00"))
        return True
    except Exception:
        return False


def _is_nonempty_str(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def validate_event(obj: dict[str, Any], line: int) -> list[Err]:
    errs: list[Err] = []
    for k in REQUIRED:
        if k not in obj:
            errs.append(Err(line, "MISSING_FIELD", f"campo obrigatório ausente: {k}"))
    if errs:
        return errs

    extra = set(obj.keys()) - ROOT_ALLOWED
    if extra:
        errs.append(Err(line, "ADDITIONAL_PROPERTY", f"campos não permitidos no root: {sorted(extra)}"))

    if obj.get("schema_version") != SCHEMA_VERSION:
        errs.append(Err(line, "SCHEMA_VERSION", f"schema_version deve ser {SCHEMA_VERSION}"))

    if not parse_ts(obj.get("ts")):
        errs.append(Err(line, "TS", "ts inválido (ISO-8601)"))

    etapa = obj.get("etapa_fsm")
    if etapa not in ALLOWED_ETAPA:
        errs.append(Err(line, "ETAPA_FSM", f"etapa_fsm inválida: {etapa!r} (esperado uma de {sorted(ALLOWED_ETAPA)})"))

    if not _is_nonempty_str(obj.get("capability_id")):
        errs.append(Err(line, "CAPABILITY_ID", "capability_id deve ser string não vazia"))

    decisao = obj.get("decisao")
    if decisao not in ALLOWED_DECISAO:
        errs.append(Err(line, "DECISAO", f"decisao inválida: {decisao!r} (esperado usou|nao_usou)"))

    for k in ("gatilho_avaliado", "motivo", "evidencia_ref"):
        if not _is_nonempty_str(obj.get(k)):
            errs.append(Err(line, k.upper(), f"{k} deve ser string não vazia"))

    for k in ("episode_id", "scope_key", "truncamento"):
        if k in obj and obj.get(k) is not None and not _is_nonempty_str(obj.get(k)):
            errs.append(Err(line, k.upper(), f"{k} deve ser string não vazia ou null/ausente"))

    if "budget_classe" in obj and obj.get("budget_classe") is not None:
        if obj.get("budget_classe") not in ALLOWED_BUDGET:
            errs.append(Err(line, "BUDGET_CLASSE", f"budget_classe inválida: {obj.get('budget_classe')!r}"))

    return errs


def validate_lines(lines: list[str]) -> dict[str, Any]:
    errs: list[Err] = []
    total = 0
    for i, raw in enumerate(lines, start=1):
        if not raw.strip():
            continue
        total += 1
        try:
            obj = json.loads(raw)
        except Exception as e:
            errs.append(Err(i, "JSON", f"JSON inválido: {e}"))
            continue
        if not isinstance(obj, dict):
            errs.append(Err(i, "TYPE", "linha deve ser objeto JSON"))
            continue
        errs.extend(validate_event(obj, i))
    return {
        "kind": "routing-event-validation-report",
        "schema_version": SCHEMA_VERSION,
        "report_only": True,
        "blocking": False,
        "total": total,
        "ok": len(errs) == 0,
        "issues_count": len(errs),
        "issues": [e.__dict__ for e in errs],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="-", help="Arquivo JSONL ou '-' para stdin")
    ap.add_argument("--json", action="store_true", help="Saída JSON")
    args = ap.parse_args()

    try:
        if args.input == "-":
            lines = sys.stdin.read().splitlines()
            source = "<stdin>"
        else:
            p = Path(args.input)
            if not p.exists() or not p.is_file():
                raise FileNotFoundError(f"arquivo não encontrado/ilegível: {p}")
            lines = p.read_text(encoding="utf-8").splitlines()
            source = str(p)
    except Exception as e:
        msg = f"falha ao ler entrada: {e}"
        if args.json:
            print(json.dumps({"ok": False, "error": msg, "exit_code": 2}, ensure_ascii=False))
        else:
            print(f"ERRO: {msg}", file=sys.stderr)
        return 2

    try:
        report = validate_lines(lines)
    except Exception as e:
        msg = f"falha ao validar: {e}"
        if args.json:
            print(json.dumps({"ok": False, "error": msg, "exit_code": 2}, ensure_ascii=False))
        else:
            print(f"ERRO: {msg}", file=sys.stderr)
        return 2

    report["input"] = source
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        status = "OK" if report["ok"] else "ISSUES"
        print(f"[REPORT-ONLY] routing-event {status}: total={report['total']} issues={report['issues_count']}")
        for it in report["issues"]:
            print(f"- L{it['line']} {it['code']}: {it['msg']}")
        print("nota: exit 0 por padrão (report-only/fail-open); exit 2 apenas uso/arquivo/parse.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
