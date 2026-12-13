#!/usr/bin/env python3
"""Valida Control Plane F3 (M8/V2-R3).

Exit: 0 válido; 2 violação (ex.: gate crítico em report-only no caminho
canônico, promoção sem evidência+aprovador, cobertura ausente); 3 uso/erro/
malformado.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = REPO_ROOT / "contracts" / "control-plane-f3.json"
CATALOG_PATH = REPO_ROOT / "contracts" / "enforcement-points-f2.json"

REQUIRED_FIELDS = [
    "path",
    "gate",
    "mode",
    "window",
    "source_log",
    "fp_definition",
    "fp_count",
    "fp_denominador",
    "latencia_p50_ms",
    "latencia_p95_ms",
    "owner",
    "aprovador",
    "decisão",
    "evidência",
]
MODES = {"report-only", "block", "disabled"}
DECISIONS = {"manter", "promover", "desabilitar"}
CRITICAL_CLASSES = {"class-c", "seguranca", "secret-scan", "write-scope-sensivel"}
EVIDENCE_STR_FIELDS = ("window", "source_log", "fp_definition")
EVIDENCE_NUM_FIELDS = ("fp_count", "fp_denominador", "latencia_p50_ms", "latencia_p95_ms")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def err(msg: str) -> None:
    print(f"VIOLATION: {msg}", file=sys.stderr)


def is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def evidence_missing(entry: dict[str, Any]) -> list[str]:
    """Campos de evidência ausentes/inválidos para promoção (V2-R3)."""
    missing: list[str] = []
    for key in EVIDENCE_STR_FIELDS:
        v = entry.get(key)
        if not isinstance(v, str) or not v.strip():
            missing.append(key)
    for key in EVIDENCE_NUM_FIELDS:
        v = entry.get(key)
        if not is_number(v) or v < 0:
            missing.append(key)
    ap = entry.get("aprovador")
    if not isinstance(ap, str) or not ap.strip():
        missing.append("aprovador")
    return missing


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--contract", default=str(CONTRACT_PATH))
    ap.add_argument("--catalog", default=str(CATALOG_PATH))
    args = ap.parse_args()

    try:
        contract = load_json(Path(args.contract))
        catalog = load_json(Path(args.catalog))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler JSON: {e}", file=sys.stderr)
        return 3
    if not isinstance(contract, dict) or not isinstance(catalog, dict):
        print("ERROR: contrato e catálogo devem ser objetos JSON", file=sys.stderr)
        return 3

    catalog_gates = catalog.get("gates")
    if not isinstance(catalog_gates, list) or not catalog_gates:
        print("ERROR: catálogo sem gates", file=sys.stderr)
        return 3
    by_name: dict[str, dict[str, Any]] = {}
    for g in catalog_gates:
        if isinstance(g, dict) and isinstance(g.get("gate_name"), str):
            by_name[g["gate_name"]] = g
    catalog_points = {g.get("enforcement_point") for g in by_name.values()}

    violations: list[str] = []

    if contract.get("schema_version") != "control-plane-f3.v1":
        violations.append("schema_version inválido (esperado control-plane-f3.v1)")

    exit_codes = contract.get("exit_codes")
    if not isinstance(exit_codes, dict) or set(exit_codes.keys()) != {"0", "2", "3"}:
        violations.append("exit_codes deve mapear exatamente {0,2,3} (M4)")

    if contract.get("required_fields") != REQUIRED_FIELDS:
        violations.append("required_fields difere do schema M8 (14 campos canônicos)")

    if set(contract.get("mode_enum", [])) != MODES:
        violations.append(f"mode_enum inválido (esperado {sorted(MODES)})")
    if set(contract.get("decision_enum", [])) != DECISIONS:
        violations.append(f"decision_enum inválido (esperado {sorted(DECISIONS)})")
    if set(contract.get("critical_classes", [])) != CRITICAL_CLASSES:
        violations.append(f"critical_classes inválido (esperado {sorted(CRITICAL_CLASSES)})")

    canonical_points = contract.get("canonical_enforcement_points")
    if not isinstance(canonical_points, list) or not canonical_points:
        violations.append("canonical_enforcement_points ausente")
        canonical_points = []
    else:
        unknown_points = sorted(set(canonical_points) - catalog_points)
        if unknown_points:
            violations.append(f"canonical_enforcement_points fora do catálogo: {unknown_points}")

    critical_gates = contract.get("critical_gates")
    if not isinstance(critical_gates, dict):
        violations.append("critical_gates ausente")
        critical_gates = {}
    else:
        for gname, cls in critical_gates.items():
            if gname not in by_name:
                violations.append(f"critical_gates: gate inexistente no catálogo: {gname}")
            if cls not in CRITICAL_CLASSES:
                violations.append(f"critical_gates: classe inválida para {gname}: {cls!r}")

    # [LACUNA runtime] declarada no contrato (M6): não afirmar impedimento físico.
    runtime_lacuna = contract.get("runtime_lacuna")
    if not isinstance(runtime_lacuna, dict) or "LACUNA" not in str(runtime_lacuna.get("statement", "")).upper():
        violations.append("runtime_lacuna ausente/insuficiente ([LACUNA runtime] obrigatória)")

    entries = contract.get("entries")
    if not isinstance(entries, list) or not entries:
        print("ERROR: entries deve ser lista não vazia", file=sys.stderr)
        return 3

    seen: set[str] = set()
    for i, entry in enumerate(entries):
        ctx = f"entries[{i}]"
        if not isinstance(entry, dict):
            violations.append(f"{ctx}: deve ser objeto")
            continue
        name = entry.get("gate")
        if not isinstance(name, str) or not name.strip():
            violations.append(f"{ctx}: gate ausente")
            continue
        ctx = f"entries[{i}]({name})"
        if name in seen:
            violations.append(f"{ctx}: entrada duplicada")
        seen.add(name)

        for field in REQUIRED_FIELDS:
            if field not in entry:
                violations.append(f"{ctx}: campo obrigatório ausente: {field}")

        mode = entry.get("mode")
        if mode not in MODES:
            violations.append(f"{ctx}: mode inválido {mode!r}")
        decision = entry.get("decisão")
        if decision not in DECISIONS:
            violations.append(f"{ctx}: decisão inválida {decision!r}")

        for key in ("owner", "evidência"):
            v = entry.get(key)
            if not isinstance(v, str) or not v.strip():
                violations.append(f"{ctx}: {key} ausente/vazia")
        ap = entry.get("aprovador")
        if ap is not None and (not isinstance(ap, str) or not ap.strip()):
            violations.append(f"{ctx}: aprovador deve ser null ou string não vazia")
        for key in ("window", "source_log", "fp_definition"):
            v = entry.get(key)
            if v is not None and (not isinstance(v, str) or not v.strip()):
                violations.append(f"{ctx}: {key} deve ser null ou string não vazia")
        for key in EVIDENCE_NUM_FIELDS:
            v = entry.get(key)
            if v is not None and (not is_number(v) or v < 0):
                violations.append(f"{ctx}: {key} deve ser null ou número >= 0")

        cat = by_name.get(name)
        if cat is None:
            violations.append(f"{ctx}: gate inexistente no catálogo F2 (cross_ref)")
            continue
        if entry.get("path") != cat.get("owner_script"):
            violations.append(
                f"{ctx}: path {entry.get('path')!r} difere do owner_script do catálogo {cat.get('owner_script')!r}"
            )

        # Regra M8/V2-R3: gate crítico em report-only no caminho canônico => exit 2.
        critical_class = critical_gates.get(name, "none")
        if (
            critical_class != "none"
            and cat.get("enforcement_point") in canonical_points
            and mode == "report-only"
        ):
            violations.append(
                f"{ctx}: gate crítico ({critical_class}) em report-only no caminho canônico (M8/V2-R3) — só block ou disabled"
            )

        # Regra M8/V2-R3: disabled exige decisão registrada.
        if mode == "disabled" and decision != "desabilitar":
            violations.append(f"{ctx}: mode=disabled exige decisão=desabilitar")
        if decision == "desabilitar" and mode != "disabled":
            violations.append(f"{ctx}: decisão=desabilitar exige mode=disabled")

        # Regra V2-R3: promoção (decisão=promover, ou catálogo report-only + entry block)
        # exige mode=block + evidência completa + aprovador.
        cat_mode = cat.get("mode_expected")
        promotion_by_decision = decision == "promover"
        promotion_by_mode = cat_mode == "report-only" and mode == "block"
        if promotion_by_decision or promotion_by_mode:
            if mode != "block":
                violations.append(f"{ctx}: promoção exige mode=block (V2-R3)")
            if promotion_by_mode and decision != "promover":
                violations.append(
                    f"{ctx}: saída de report-only para block exige decisão=promover com evidência (V2-R3)"
                )
            missing = evidence_missing(entry)
            if missing:
                violations.append(
                    f"{ctx}: promoção com evidência incompleta/aprovador ausente: {sorted(set(missing))} (V2-R3)"
                )

    # Revisão PR #30 item b: todo gate em critical_gates precisa de entrada
    # correspondente em entries (chave entry.gate) — sem entry, o gate crítico
    # escapa do control plane sem qualquer observação (M8).
    for gname in sorted(critical_gates):
        if gname not in seen:
            violations.append(f"critical_gates: gate {gname} sem entrada em entries")

    # Cobertura: nenhum gate report-only do catálogo pode ficar fora do control plane
    # (M8: nunca observação silenciosa).
    report_only_catalog = {n for n, g in by_name.items() if g.get("mode_expected") == "report-only"}
    for name in sorted(report_only_catalog - seen):
        violations.append(
            f"gate report-only do catálogo sem entrada no control plane: {name} (M8: observação silenciosa proibida)"
        )

    if violations:
        for v in violations:
            err(v)
        print(f"INVALID {len(violations)} violation(s)")
        return 2

    critical_count = sum(1 for n in seen if critical_gates.get(n, "none") != "none")
    print(
        json.dumps(
            {
                "ok": True,
                "gate": "control-plane-f3",
                "entries": len(entries),
                "critical": critical_count,
                "canonical_enforcement_points": sorted(canonical_points),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    print("OK control-plane-f3")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
