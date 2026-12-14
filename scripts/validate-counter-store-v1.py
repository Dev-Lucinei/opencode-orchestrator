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


def max_of(decl: dict[str, Any]) -> int | None:
    """Máximo declarado do counter — paridade total com counter-store-f4.py.

    Ausente => None; bool/não-inteiro/negativo => ValueError (exit 3 no chamador).
    Inclui `max_cycles` (antes ignorado) e não pula `0` falsy.
    """
    for key in ("max_total", "max_per_episode", "max", "max_before_psio", "max_cycles"):
        raw = decl.get(key)
        if raw is None:
            continue
        if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
            raise ValueError(f"max inválido em {key!r}: {raw!r} (deve ser inteiro >= 0)")
        return raw
    return None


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

    # P0-7: malformed (exit 3) separado de violations (exit 2) — paridade com
    # counter-store-f4.py (dado malformado nunca vira violação e vice-versa).
    malformed: list[str] = []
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
                malformed.append(f"line_{idx}:missing:{f}")
        unknown = sorted(set(obj.keys()) - allowed_fields)
        if unknown:
            malformed.append(f"line_{idx}:unknown_fields:{unknown}")
        # field rules (malformado => exit 3)
        for f, rule in rules.items():
            if f not in obj:
                continue
            v = obj[f]
            if "const" in rule and v != rule["const"]:
                malformed.append(f"line_{idx}:{f}:const")
            if "enum" in rule and v not in rule["enum"]:
                malformed.append(f"line_{idx}:{f}:enum")
            t = rule.get("type")
            if t == "string" and not isinstance(v, str):
                malformed.append(f"line_{idx}:{f}:type_string")
            if t == "integer" and (not isinstance(v, int) or isinstance(v, bool)):
                malformed.append(f"line_{idx}:{f}:type_integer")
            if isinstance(v, str) and "minLength" in rule and len(v) < rule["minLength"]:
                malformed.append(f"line_{idx}:{f}:minLength")

        # P0-7: value_delta bool/não-inteiro/negativo é malformado (exit 3),
        # nunca contado como 0/1 silenciosamente.
        if "value_delta" in obj:
            dv = obj["value_delta"]
            if isinstance(dv, bool) or not isinstance(dv, int) or dv < 0:
                malformed.append(f"line_{idx}:value_delta_invalid:{dv!r}")

        # semantic rules (violação S14 => exit 2)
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

        # P0-7: counter não declarado / max ausente-inválido => exit 3
        # (nunca fail-open nem coerção silenciosa de max).
        name = obj.get("counter_name")
        if isinstance(name, str) and name:
            decl = declared.get(name) if isinstance(declared, dict) else None
            if not isinstance(decl, dict):
                malformed.append(f"line_{idx}:undeclared_counter:{name!r}")
            else:
                try:
                    if max_of(decl) is None:
                        malformed.append(f"line_{idx}:missing_max:{name!r}")
                except ValueError as e:
                    malformed.append(f"line_{idx}:{e}")

    # P0-5: idempotência por event_id — duplicata idêntica deduplica (nunca
    # conta duas vezes); mesmo event_id com conteúdo divergente => conflito
    # malformado (exit 3).
    deduped: list[dict[str, Any]] = []
    seen: dict[str, str] = {}
    for obj in events:
        eid = obj.get("event_id")
        if not isinstance(eid, str) or not eid.strip():
            malformed.append(f"event_id ausente/inválido: {eid!r}")
            deduped.append(obj)
            continue
        line_c = canonical_dumps(obj)
        if eid in seen:
            if seen[eid] != line_c:
                malformed.append(f"conflito de idempotência: event_id={eid!r} com conteúdo diferente")
            continue
        seen[eid] = line_c
        deduped.append(obj)
    events = deduped

    # P0-7: malformado primeiro — exit 3 antes de qualquer replay/contagem.
    if malformed:
        for m in malformed:
            print(f"ERROR: {m}", file=sys.stderr)
        print(f"INVALID {len(malformed)} malformed event(s)")
        return 3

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

    # P0-7: exaustão `>= max` (paridade com counter-store-f4.py), incluindo
    # `max_cycles`. Max ausente/inválido/counter não declarado já saíram como
    # malformed (exit 3) antes daqui — nunca fail-open.
    for rec in state.values():
        name = rec["counter_name"]
        decl = declared.get(name) if isinstance(declared, dict) else None
        if not isinstance(decl, dict):
            continue
        try:
            maxv = max_of(decl)
        except ValueError:
            continue  # malformed já reportado (exit 3 anterior)
        if maxv is None:
            continue  # missing_max já reportado (exit 3 anterior)
        if rec["count"] >= maxv:
            violations.append(f"exhaustion_exceeded:{name}:{rec['episode_id']}:{rec['count']}>={maxv}")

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
