#!/usr/bin/env python3
"""Valida contrato Enforcement Points F2 (M6).

Exit: 0 válido; 2 violação; 3 uso/erro/malformado.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CONTRACT_PATH = Path(__file__).resolve().parents[1] / "contracts" / "enforcement-points-f2.json"
REQUIRED_FAMILIES = {"RC-A", "RC-B", "RC-C", "RC-D", "F2-M7"}
REQUIRED_ENFORCEMENT_POINTS = {
    "wrapper_cli_pre_send",
    "wrapper_cli_pre_dispatch",
}
REQUIRED_MODES = {"report-only", "enforcing", "disabled"}
REQUIRED_EXIT_CODES = {0, 2, 3}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def err(msg: str) -> None:
    print(f"VIOLATION: {msg}", file=sys.stderr)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--contract", default=str(CONTRACT_PATH))
    args = ap.parse_args()
    try:
        data = load_json(Path(args.contract))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler contrato: {e}", file=sys.stderr)
        return 3
    if not isinstance(data, dict):
        print("ERROR: contrato deve ser objeto JSON", file=sys.stderr)
        return 3

    violations: list[str] = []
    if data.get("schema_version") != "enforcement-points-f2.v1":
        violations.append("schema_version inválido")

    # global declaration / lacuna
    decl = data.get("global_declaration", "")
    if not isinstance(decl, str) or "[LACUNA runtime]" not in decl:
        violations.append("global_declaration ausente ou sem [LACUNA runtime]")
    if "bypass" not in decl.lower() or "detect" not in decl.lower():
        violations.append("global_declaration deve declarar bypass detectável/auditável e possível fora do wrapper")

    lacuna = data.get("runtime_lacuna")
    if not isinstance(lacuna, dict):
        violations.append("runtime_lacuna ausente")
    else:
        if lacuna.get("id") != "LACUNA_RUNTIME":
            violations.append("runtime_lacuna.id inválido")
        if lacuna.get("status") != "open_by_design":
            violations.append("runtime_lacuna.status deve ser open_by_design")
        stmt = lacuna.get("statement", "")
        if not isinstance(stmt, str) or "[LACUNA runtime]" not in stmt and "LACUNA" not in stmt.upper():
            violations.append("runtime_lacuna.statement ausente/insuficiente")

    frozen = data.get("frozen_pr23_scripts")
    expected_frozen = {"scripts/enforce-external-send-gates.py", "scripts/external_send_harness.py"}
    if not isinstance(frozen, list) or set(frozen) != expected_frozen:
        violations.append(f"frozen_pr23_scripts deve ser exatamente {sorted(expected_frozen)}")

    gates = data.get("gates")
    if not isinstance(gates, list) or not gates:
        print("ERROR: gates deve ser lista não vazia", file=sys.stderr)
        return 3

    seen_names: set[str] = set()
    seen_families: set[str] = set()
    for i, g in enumerate(gates):
        ctx = f"gates[{i}]"
        if not isinstance(g, dict):
            violations.append(f"{ctx}: deve ser objeto")
            continue
        name = g.get("gate_name")
        if not isinstance(name, str) or not name.strip():
            violations.append(f"{ctx}: gate_name ausente")
            continue
        if name in seen_names:
            violations.append(f"{ctx}: gate_name duplicado {name}")
        seen_names.add(name)
        family = g.get("family")
        if not isinstance(family, str) or not family:
            violations.append(f"{ctx}({name}): family ausente")
        else:
            seen_families.add(family)
        for field in ("description", "owner_script", "command", "enforcement_point"):
            v = g.get(field)
            if not isinstance(v, str) or not v.strip():
                violations.append(f"{ctx}({name}): {field} ausente")
        mode = g.get("mode_expected")
        if mode not in REQUIRED_MODES:
            violations.append(f"{ctx}({name}): mode_expected inválido {mode!r}")
        # violation/malformed actions
        for key in ("on_violation", "on_malformed"):
            ov = g.get(key)
            if not isinstance(ov, dict):
                violations.append(f"{ctx}({name}): {key} ausente")
                continue
            ec = ov.get("exit_code")
            if ec not in {2, 3}:
                violations.append(f"{ctx}({name}): {key}.exit_code inválido {ec!r}")
            if not isinstance(ov.get("action"), str) or not ov.get("action"):
                violations.append(f"{ctx}({name}): {key}.action ausente")
            if ov.get("side_effect_allowed") is not False:
                violations.append(f"{ctx}({name}): {key}.side_effect_allowed deve ser false")
        # specific semantics
        if isinstance(g.get("on_violation"), dict) and g["on_violation"].get("exit_code") != 2:
            violations.append(f"{ctx}({name}): on_violation.exit_code deve ser 2")
        if isinstance(g.get("on_malformed"), dict) and g["on_malformed"].get("exit_code") != 3:
            violations.append(f"{ctx}({name}): on_malformed.exit_code deve ser 3")
        if g.get("frozen_pr23") is True:
            if g.get("owner_script") not in expected_frozen:
                violations.append(f"{ctx}({name}): frozen_pr23=true mas owner_script não é PR23 congelado")
        if g.get("frozen_pr23") is False and g.get("owner_script") in expected_frozen:
            violations.append(f"{ctx}({name}): frozen_pr23=false inconsistente com owner_script")

    missing_families = sorted(REQUIRED_FAMILIES - seen_families)
    if missing_families:
        violations.append(f"families ausentes: {missing_families}")

    # require specific named gates
    for required in ("RC-A-preflight", "RC-A-retry-guard", "RC-B-hash", "RC-B-approval", "RC-B-fingerprint", "RC-C-plan-gate", "RC-D-bundle", "F2-command-policy"):
        if required not in seen_names:
            violations.append(f"gate obrigatório ausente: {required}")

    # enforcement point presence
    seen_eps = {g.get("enforcement_point") for g in gates if isinstance(g, dict)}
    missing_eps = sorted(REQUIRED_ENFORCEMENT_POINTS - seen_eps)
    if missing_eps:
        violations.append(f"enforcement_points obrigatórios ausentes: {missing_eps}")

    # command-policy must be enforcing
    for g in gates:
        if isinstance(g, dict) and g.get("gate_name") == "F2-command-policy":
            if g.get("mode_expected") != "enforcing":
                violations.append("F2-command-policy deve ser enforcing")
            if g.get("enforcement_point") != "wrapper_cli_pre_dispatch":
                violations.append("F2-command-policy enforcement_point deve ser wrapper_cli_pre_dispatch")

    if violations:
        for v in violations:
            err(v)
        print(f"INVALID {len(violations)} violation(s)")
        return 2

    print(json.dumps({"ok": True, "gate": "enforcement-points-f2", "gates": len(gates), "families": sorted(seen_families)}, ensure_ascii=False, sort_keys=True))
    print("OK enforcement-points-f2")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
