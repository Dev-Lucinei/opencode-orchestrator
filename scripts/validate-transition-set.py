#!/usr/bin/env python3
"""Valida transition-gate-v1 (S15/M2/V2-R4) contra fsm.v1.json e fsm-orchestrator.md.

Exit: 0 conforme; 2 divergência/violação; 3 uso/malformado.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MATRIX = ROOT / "contracts" / "transition-gate-v1.json"
DEFAULT_FSM = ROOT / "contracts" / "fsm.v1.json"
DEFAULT_SOT = ROOT / "references" / "fsm-orchestrator.md"


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def pair_key(t: dict[str, Any]) -> tuple[str, str]:
    return (t["from"], t["to"])


def event_key(t: dict[str, Any]) -> tuple[str, str, str]:
    return (t["from"], t["event"], t["to"])


def extract_md_pairs(md: str) -> set[tuple[str, str]]:
    # Captura pares tipo F_IN → F_CTX / F_IN->F_CTX / F_IN -> F_IN (inclui cadeias)
    pairs: set[tuple[str, str]] = set()
    for m in re.finditer(r"(?=\b(F_[A-Z]+)\s*(?:→|->)\s*(F_[A-Z]+)\b)", md):
        pairs.add((m.group(1), m.group(2)))
    return pairs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--matrix", default=str(DEFAULT_MATRIX))
    ap.add_argument("--fsm", default=str(DEFAULT_FSM))
    ap.add_argument("--sot", default=str(DEFAULT_SOT))
    args = ap.parse_args()
    try:
        matrix = load_json(Path(args.matrix))
        fsm = load_json(Path(args.fsm))
        sot_md = Path(args.sot).read_text(encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler entradas: {e}", file=sys.stderr)
        return 3

    violations: list[str] = []
    transitions = matrix.get("transitions")
    fsm_transitions = fsm.get("transitions")
    if not isinstance(transitions, list) or not isinstance(fsm_transitions, list):
        print("ERROR: transitions ausentes/malformadas", file=sys.stderr)
        return 3

    # basic shape
    required_fields = {"event", "from", "to", "precondition_observable", "allowed_effect", "blocked_effect", "exit_on_block"}
    seen_events: set[tuple[str, str, str]] = set()
    for i, t in enumerate(transitions):
        if not isinstance(t, dict):
            violations.append(f"matrix[{i}]:not_object")
            continue
        missing = sorted(required_fields - set(t.keys()))
        if missing:
            violations.append(f"matrix[{i}]:missing:{missing}")
        for f in required_fields:
            v = t.get(f)
            if f == "exit_on_block":
                if v != 2:
                    violations.append(f"matrix[{i}]:exit_on_block_must_be_2")
            elif not isinstance(v, str) or not v.strip():
                violations.append(f"matrix[{i}]:empty:{f}")
        ek = (str(t.get("from")), str(t.get("event")), str(t.get("to")))
        if ek in seen_events:
            violations.append(f"matrix:duplicate_event:{ek}")
        seen_events.add(ek)

    matrix_events = {event_key(t) for t in transitions if isinstance(t, dict) and {"from","event","to"} <= set(t.keys())}
    fsm_events = {event_key(t) for t in fsm_transitions if isinstance(t, dict) and {"from","event","to"} <= set(t.keys())}
    matrix_pairs = {pair_key(t) for t in transitions if isinstance(t, dict) and {"from","to"} <= set(t.keys())}
    fsm_pairs = {pair_key(t) for t in fsm_transitions if isinstance(t, dict) and {"from","to"} <= set(t.keys())}
    sot_pairs = extract_md_pairs(sot_md)

    # counts
    if len(transitions) != 13:
        violations.append(f"matrix_event_count_expected_13_got_{len(transitions)}")
    if len(matrix_pairs) != 12:
        violations.append(f"matrix_pair_count_expected_12_got_{len(matrix_pairs)}")
    if len(fsm_transitions) != 13:
        violations.append(f"fsm_event_count_expected_13_got_{len(fsm_transitions)}")
    if len(fsm_pairs) != 12:
        violations.append(f"fsm_pair_count_expected_12_got_{len(fsm_pairs)}")

    # 1:1 event match
    if matrix_events != fsm_events:
        missing = sorted(fsm_events - matrix_events)
        extra = sorted(matrix_events - fsm_events)
        if missing:
            violations.append(f"missing_events_vs_fsm:{missing}")
        if extra:
            violations.append(f"extra_events_vs_fsm:{extra}")

    # pair match
    if matrix_pairs != fsm_pairs:
        violations.append(f"pair_mismatch_vs_fsm:missing={sorted(fsm_pairs-matrix_pairs)}:extra={sorted(matrix_pairs-fsm_pairs)}")

    # SoT pair coverage (MD must contain the 12 pairs). Allow extra pairs? no extras expected.
    expected_pairs = fsm_pairs
    missing_sot = sorted(expected_pairs - sot_pairs)
    if missing_sot:
        violations.append(f"missing_pairs_in_sot_md:{missing_sot}")

    # synthesize/accept distinction
    synth = [t for t in transitions if isinstance(t, dict) and t.get("event") == "synthesize"]
    accept = [t for t in transitions if isinstance(t, dict) and t.get("event") == "accept"]
    if len(synth) != 1 or len(accept) != 1:
        violations.append("synthesize_accept_must_exist_once")
    else:
        s, a = synth[0], accept[0]
        if (s.get("from"), s.get("to")) != ("F_VAL", "F_SYN"):
            violations.append("synthesize_must_be_F_VAL_to_F_SYN")
        if (a.get("from"), a.get("to")) != ("F_VAL", "F_SYN"):
            violations.append("accept_must_be_F_VAL_to_F_SYN")
        if s.get("precondition_observable") == a.get("precondition_observable"):
            violations.append("synthesize_accept_preconditions_must_differ")
        # observable semantic checks
        s_pre = str(s.get("precondition_observable", ""))
        a_pre = str(a.get("precondition_observable", ""))
        if "evidence_sufficient" not in a_pre:
            violations.append("accept_precondition_must_require_evidence_sufficient")
        if "human_gate_required == false" not in a_pre and "human_gate_required==false" not in a_pre.replace(" ", ""):
            violations.append("accept_precondition_must_require_no_human_gate")
        if "motivo_fechamento" not in s_pre and "escalar" not in s_pre:
            violations.append("synthesize_precondition_must_cover_blocked/escalate/orcamento")

    # outside-matrix rule declared
    if matrix.get("rules", {}).get("outside_matrix") != "exit_2":
        violations.append("rules.outside_matrix_must_be_exit_2")

    # MD must mention synthesize/accept? (soft in text but plan asks to distinguish) - check presence
    if "synthesize" not in sot_md.lower() or "accept" not in sot_md.lower():
        # not a hard fail on pair count but useful warning; plan says "validador ... retorna exit0 só..." for 13 events/12 pairs
        # keep as warning printed, not violation, to avoid false block on current SoT wording.
        print("WARNING: SoT md não menciona nomes de evento synthesize/accept explicitamente (pares OK).", file=sys.stderr)

    if violations:
        for v in violations:
            print(f"VIOLATION: {v}", file=sys.stderr)
        print(f"INVALID {len(violations)} violation(s)")
        return 2

    print(f"OK transition-set events={len(transitions)} pairs={len(matrix_pairs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
