#!/usr/bin/env python3
"""Validador REPORT-ONLY do Routing Catalog (routing-catalog.v1, PROPOSTA L2).

Domínio separado. Stdlib-only, Python 3.8+.
NÃO é gate normativo; não altera SoTs/contratos/FSM.

Uso:
  python3 scripts/validate-routing-catalog.py --input docs/routing-catalog-sample.proposta.json [--json] [--strict-exit]

Exit: 0 por padrão (report-only, inclusive com issues); 1 com --strict-exit quando há issues;
2 uso/arquivo ilegível/parse.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "routing-catalog.v1"
EXPECTED_STATUS = "proposta-nao-normativa"
REQUIRED_ROOT = ["schema_version", "status", "entries"]
REQUIRED_ENTRY = [
    "capability_id",
    "soT_path",
    "gatilho_observavel",
    "anti_trigger",
    "entrada_min",
    "saida_esperada",
    "evidencia_min",
    "dono",
]


def _load_yaml_or_json(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    suf = path.suffix.lower()
    if suf == ".json":
        return json.loads(text)
    if suf in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore
        except Exception as e:
            raise RuntimeError(
                "arquivo YAML informado, mas PyYAML não está disponível; "
                "use JSON (.json) ou instale PyYAML. "
                f"Detalhe: {e}"
            )
        return yaml.safe_load(text)
    # default: try json
    return json.loads(text)


def _is_nonempty_str(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def validate_catalog(obj: Any) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if not isinstance(obj, dict):
        return [{"code": "ROOT_TYPE", "msg": "catálogo deve ser objeto JSON/YAML"}]
    for k in REQUIRED_ROOT:
        if k not in obj:
            issues.append({"code": "MISSING_FIELD", "msg": f"campo obrigatório ausente no root: {k}"})
    if obj.get("schema_version") != SCHEMA_VERSION:
        issues.append({"code": "SCHEMA_VERSION", "msg": f"schema_version deve ser {SCHEMA_VERSION}"})
    if obj.get("status") != EXPECTED_STATUS:
        issues.append({"code": "STATUS", "msg": f"status deve ser {EXPECTED_STATUS} (marcador de proposta não-normativa)"})
    entries = obj.get("entries")
    if not isinstance(entries, list):
        issues.append({"code": "ENTRIES_TYPE", "msg": "entries deve ser array"})
        return issues
    if len(entries) < 1:
        issues.append({"code": "ENTRIES_EMPTY", "msg": "entries deve conter ao menos 1 item"})
    seen: set[str] = set()
    for i, entry in enumerate(entries):
        loc = f"entries[{i}]"
        if not isinstance(entry, dict):
            issues.append({"code": "ENTRY_TYPE", "msg": f"{loc} deve ser objeto"})
            continue
        for k in REQUIRED_ENTRY:
            if k not in entry:
                issues.append({"code": "MISSING_FIELD", "msg": f"{loc}.{k} ausente"})
            elif not _is_nonempty_str(entry.get(k)):
                issues.append({"code": "FIELD_INVALID", "msg": f"{loc}.{k} deve ser string não vazia"})
        cid = entry.get("capability_id")
        if _is_nonempty_str(cid):
            if cid in seen:
                issues.append({"code": "DUPLICATE_CAPABILITY", "msg": f"capability_id duplicado: {cid}"})
            seen.add(cid)
        sot = entry.get("soT_path")
        if _is_nonempty_str(sot) and ("\\" in sot or sot.startswith("/") or ".." in sot.split("/")):
            issues.append({"code": "SOT_PATH_PORTABILITY", "msg": f"{loc}.soT_path deve ser path relativo portátil (sem \\, sem absoluto, sem ..): {sot}"})
    return issues


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="docs/routing-catalog-sample.proposta.json", help="Arquivo do catálogo (JSON; YAML opcional se PyYAML instalado)")
    ap.add_argument("--json", action="store_true", help="Saída JSON")
    ap.add_argument(
        "--strict-exit",
        action="store_true",
        help="Retorna exit 1 quando há issues (calibração local); default report-only mantém exit 0.",
    )
    args = ap.parse_args()

    path = Path(args.input)
    if not path.exists() or not path.is_file():
        msg = f"arquivo não encontrado/ilegível: {path}"
        if args.json:
            print(json.dumps({"ok": False, "error": msg, "exit_code": 2}, ensure_ascii=False))
        else:
            print(f"ERRO: {msg}", file=sys.stderr)
        return 2
    try:
        obj = _load_yaml_or_json(path)
    except Exception as e:
        msg = f"falha ao ler/parsear {path}: {e}"
        if args.json:
            print(json.dumps({"ok": False, "error": msg, "exit_code": 2}, ensure_ascii=False))
        else:
            print(f"ERRO: {msg}", file=sys.stderr)
        return 2

    issues = validate_catalog(obj)
    entries = obj.get("entries") if isinstance(obj, dict) and isinstance(obj.get("entries"), list) else []
    report = {
        "kind": "routing-catalog-validation-report",
        "schema_version": SCHEMA_VERSION,
        "report_only": True,
        "blocking": False,
        "input": str(path),
        "ok": len(issues) == 0,
        "entries_total": len(entries),
        "issues_count": len(issues),
        "issues": issues,
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        status = "OK" if report["ok"] else "ISSUES"
        print(f"[REPORT-ONLY] routing-catalog {status}: entries={report['entries_total']} issues={report['issues_count']}")
        for it in issues:
            print(f"- {it['code']}: {it['msg']}")
        print("nota: exit 0 por padrão (report-only/fail-open); exit 2 apenas uso/arquivo ilegível/parse.")
    if args.strict_exit and len(issues) > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
