#!/usr/bin/env python3
"""Valida matriz adaptadora FSM<->Harness v2 (M3/V2-R1).

Exit: 0 conforme; 2 violação; 3 uso/malformado.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT = Path(__file__).resolve().parents[1] / "contracts" / "fsm-harness-adapter-v2.json"
REQUIRED_COLS = {"harness_state_or_event", "fsm_state", "condition", "episode_id", "run_id", "ext_id", "error_or_exit", "next_action"}
FORBIDDEN_NEXT_ACTION_TOKENS = ["retry automático cego autorizado", "blind retry", "side-effect ok on error"]
ALLOWED_FSM = {"F_IN", "F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"}


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def norm_fsm_states(value: str) -> list[str]:
    return [p.strip() for p in value.split("|") if p.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(DEFAULT))
    args = ap.parse_args()
    try:
        data = load(Path(args.input))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler JSON: {e}", file=sys.stderr)
        return 3
    if not isinstance(data, dict):
        print("ERROR: contrato deve ser objeto JSON", file=sys.stderr)
        return 3

    violations: list[str] = []
    cols = data.get("columns")
    if not isinstance(cols, list) or set(cols) != REQUIRED_COLS:
        violations.append(f"columns_mismatch:expected={sorted(REQUIRED_COLS)}:actual={cols}")
    rows = data.get("rows")
    if not isinstance(rows, list) or not rows:
        print("ERROR: rows ausente/vazio", file=sys.stderr)
        return 3

    corr = data.get("correlation", {})
    if corr.get("required") is not True:
        violations.append("correlation_required_must_be_true")
    corr_fields = corr.get("fields")
    if corr_fields != ["episode_id", "run_id", "ext_id"]:
        violations.append(f"correlation_fields_mismatch:{corr_fields}")

    seen_states = set()
    has_blocked = has_failed = has_exit3 = False
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            violations.append(f"row_{i}:not_object")
            continue
        missing = sorted(REQUIRED_COLS - set(row.keys()))
        if missing:
            violations.append(f"row_{i}:missing:{missing}")
        for c in REQUIRED_COLS:
            v = row.get(c)
            if not isinstance(v, str) or not v.strip():
                violations.append(f"row_{i}:empty:{c}")
        hs = row.get("harness_state_or_event", "")
        seen_states.add(hs)
        fsm_states = norm_fsm_states(row.get("fsm_state", ""))
        for fs in fsm_states:
            if fs not in ALLOWED_FSM:
                violations.append(f"row_{i}:invalid_fsm_state:{fs}")
        # correlation required markers
        for cf in ["episode_id", "run_id", "ext_id"]:
            if row.get(cf) != "required":
                violations.append(f"row_{i}:{cf}_must_be_required")
        exitv = str(row.get("error_or_exit", ""))
        next_action = str(row.get("next_action", "")).lower()
        condition = str(row.get("condition", "")).lower()

        if hs == "BLOCKED":
            has_blocked = True
            if set(fsm_states) - {"F_VAL", "F_SYN"}:
                violations.append("row_BLOCKED:fsm_state_must_be_subset_of_F_VAL_F_SYN")
            if exitv != "2":
                violations.append("row_BLOCKED:exit_must_be_2")
            if "sem side-effect" not in condition and "sem side-effect" not in next_action:
                violations.append("row_BLOCKED:must_state_no_side_effect")
        if hs == "FAILED":
            has_failed = True
            if fsm_states != ["F_SYN"]:
                violations.append("row_FAILED:fsm_state_must_be_F_SYN")
            if exitv != "2":
                violations.append("row_FAILED:exit_must_be_2")
            if "sem side-effect" not in condition and "sem side-effect" not in next_action:
                violations.append("row_FAILED:must_state_no_side_effect")
        if hs == "MALFORMED_OR_INTERNAL_ERROR" or exitv == "3":
            has_exit3 = True
            if exitv != "3":
                violations.append(f"row_{i}:malformed_must_exit_3")
            if "não autoriza side-effect" not in next_action and "sem side-effect" not in next_action:
                violations.append(f"row_{i}:exit3_must_not_authorize_side_effect")
            if "não retry automático cego" not in next_action and "sem retry" not in next_action:
                violations.append(f"row_{i}:exit3_must_not_blind_retry")
        for tok in FORBIDDEN_NEXT_ACTION_TOKENS:
            if tok in next_action:
                violations.append(f"row_{i}:forbidden_next_action:{tok}")

    for required_state in ["INIT", "PREFLIGHT_OK", "APPROVED", "READY_TO_SEND", "SENT", "CAPTURED", "BLOCKED", "FAILED", "MALFORMED_OR_INTERNAL_ERROR"]:
        if required_state not in seen_states:
            violations.append(f"missing_row:{required_state}")
    if not has_blocked:
        violations.append("missing_blocked_rule")
    if not has_failed:
        violations.append("missing_failed_rule")
    if not has_exit3:
        violations.append("missing_exit3_rule")

    # global rules presence
    rules = {r.get("id") for r in data.get("global_rules", []) if isinstance(r, dict)}
    for rid in ["R-BLOCKED", "R-FAILED", "R-EXIT3", "R-NO-BLIND-RETRY"]:
        if rid not in rules:
            violations.append(f"missing_global_rule:{rid}")

    if violations:
        for v in violations:
            print(f"VIOLATION: {v}", file=sys.stderr)
        print(f"INVALID {len(violations)} violation(s)")
        return 2
    print(f"OK fsm-harness-adapter-v2 rows={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
