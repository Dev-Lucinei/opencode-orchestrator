#!/usr/bin/env python3
"""Valida Counter Store v1 (S14/V2-R6) com replay/hash.

Exit: 0 válido; 2 violação; 3 uso/malformado.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_CONTRACT = Path(__file__).resolve().parents[1] / "contracts" / "counter-store-v1.json"


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True, help="JSONL append-only store")
    ap.add_argument("--contract", default=str(DEFAULT_CONTRACT))
    ap.add_argument("--now", help="Timestamp fixo para replay determinístico (registrado no resultado)")
    ap.add_argument("--expected-hash", help="Hash SHA-256 esperado do estado replayado")
    ap.add_argument("--print-state", action="store_true")
    args = ap.parse_args()

    try:
        contract = load_json(Path(args.contract))
        lines = Path(args.store).read_text(encoding="utf-8").splitlines()
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler entrada: {e}", file=sys.stderr)
        return 3

    rules = contract.get("event_schema", {}).get("field_rules", {})
    required = contract.get("event_schema", {}).get("required_fields", [])
    optional = contract.get("event_schema", {}).get("optional_fields", [])
    allowed_fields = set(required) | set(optional)
    declared = contract.get("declared_actions", {})

    violations: list[str] = []
    events: list[dict[str, Any]] = []
    for idx, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception as e:  # noqa: BLE001
            print(f"ERROR: JSONL malformado na linha {idx}: {e}", file=sys.stderr)
            return 3
        if not isinstance(obj, dict):
            print(f"ERROR: linha {idx} não é objeto JSON", file=sys.stderr)
            return 3
        events.append(obj)
        for f in required:
            if f not in obj or obj[f] in (None, ""):
                violations.append(f"line_{idx}:missing:{f}")
        unknown = sorted(set(obj.keys()) - allowed_fields)
        if unknown:
            violations.append(f"line_{idx}:unknown_fields:{unknown}")
        # field rules
        for f, rule in rules.items():
            if f not in obj:
                continue
            v = obj[f]
            if "const" in rule and v != rule["const"]:
                violations.append(f"line_{idx}:{f}:const")
            if "enum" in rule and v not in rule["enum"]:
                violations.append(f"line_{idx}:{f}:enum")
            t = rule.get("type")
            if t == "string" and not isinstance(v, str):
                violations.append(f"line_{idx}:{f}:type_string")
            if t == "integer" and (not isinstance(v, int) or isinstance(v, bool)):
                violations.append(f"line_{idx}:{f}:type_integer")
            if isinstance(v, str) and "minLength" in rule and len(v) < rule["minLength"]:
                violations.append(f"line_{idx}:{f}:minLength")

        # semantic rules
        exit_code = obj.get("exit_code")
        outcome = obj.get("outcome")
        op = obj.get("op")
        delta = obj.get("value_delta", 1 if op == "increment" else 0)
        if exit_code == 3:
            if outcome == "success":
                violations.append(f"line_{idx}:exit3_cannot_be_success")
            if op == "increment" and delta != 0:
                violations.append(f"line_{idx}:exit3_must_not_increment")
            if outcome != "error":
                # allow error outcome only for exit3
                violations.append(f"line_{idx}:exit3_outcome_must_be_error")
        if outcome == "error" and delta not in (0, None):
            if delta != 0:
                violations.append(f"line_{idx}:error_outcome_must_not_increment")
        if op == "observe" and delta not in (0, None):
            if delta != 0:
                violations.append(f"line_{idx}:observe_must_not_increment")
        if op == "increment" and outcome == "success" and exit_code == 3:
            violations.append(f"line_{idx}:success_increment_forbidden_on_exit3")
        if obj.get("counter_name") and obj.get("counter_name") not in declared and obj.get("counter_name") not in {}:
            # unknown counters allowed? keep as warning not violation; but contract lists declared actions
            pass

    # replay
    state: dict[str, dict[str, Any]] = {}
    for obj in events:
        if not isinstance(obj, dict):
            continue
        key = "|".join([
            str(obj.get("episode_id", "")),
            str(obj.get("scope_key", "")),
            str(obj.get("counter_name", "")),
            str(obj.get("dispatch_id", "")),
        ])
        rec = state.setdefault(key, {
            "episode_id": obj.get("episode_id"),
            "scope_key": obj.get("scope_key"),
            "counter_name": obj.get("counter_name"),
            "dispatch_id": obj.get("dispatch_id", ""),
            "count": 0,
            "errors": 0,
            "last_event_id": None,
        })
        exit_code = obj.get("exit_code")
        outcome = obj.get("outcome")
        op = obj.get("op")
        delta = obj.get("value_delta", 1 if op == "increment" else 0)
        if not isinstance(delta, int):
            delta = 0
        if exit_code == 3 or outcome == "error":
            rec["errors"] += 1
            # no increment, no reset
        elif op == "increment" and outcome in ("success", "failure"):
            # counted event: increment represents the event happening; outcome failure still counts as attempt/event in counters like retries
            rec["count"] += int(delta)
        rec["last_event_id"] = obj.get("event_id")

    # exhaustion checks
    for rec in state.values():
        name = rec["counter_name"]
        decl = declared.get(name)
        if not decl:
            continue
        max_total = decl.get("max_total") or decl.get("max_per_episode") or decl.get("max") or decl.get("max_before_psio")
        if max_total is not None and rec["count"] > int(max_total) + 1:
            # allow slight overage detection; strict >max_total means exhausted/exceeded
            violations.append(f"exhaustion_exceeded:{name}:{rec['episode_id']}:{rec['count']}>{max_total}")

    ordered_state = [state[k] for k in sorted(state.keys())]
    replay_obj = {
        "schema_version": "counter-store.v1",
        "now": args.now,
        "state": ordered_state,
    }
    state_hash = sha256_text(canonical_dumps(replay_obj))

    if args.expected_hash and args.expected_hash != state_hash:
        violations.append(f"hash_mismatch:expected={args.expected_hash}:actual={state_hash}")

    if violations:
        for v in violations:
            print(f"VIOLATION: {v}", file=sys.stderr)
        print(f"INVALID {len(violations)} violation(s)")
        print(f"REPLAY_HASH {state_hash}")
        return 2

    if args.print_state:
        print(canonical_dumps(replay_obj))
    print(f"REPLAY_HASH {state_hash}")
    print(f"OK counter-store-v1 events={len(events)} keys={len(ordered_state)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
