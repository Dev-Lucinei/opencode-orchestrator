#!/usr/bin/env python3
"""Counter Store F4 — S14/V2-R6: append-only JSONL, replay com hash, exaustão.

Consome `contracts/counter-store-v1.json` como fonte (schema de evento,
serialização canônica e `declared_actions`).

Modos:
  record     — valida o evento e acrescenta UMA linha canônica ao store
               (chaves lexicográficas, separators [",",":"], utf-8).
  replay     — reconstrói o estado a partir do store e calcula o hash de estado
               SHA-256; `--expected-hash` compara (ferramenta F1
               `validate-counter-store-v1.py --store ... --expected-hash ...`
               prove a identidade do replay).
  exhaustion — cruza a contagem por chave com `declared_actions`; exaustão
               => imprime a ação declarada e exit 2 (bloqueio acionável).

Semântica (S14): incremento só em evento contado; `exit 3`/erro interno NÃO
conta como sucesso e NÃO reseta o contador; replay determinístico reproduz o
mesmo state hash com os mesmos inputs.

Exit codes (M4): 0 = pass; 2 = blocked/violação; 3 = malformado/erro.

Uso:
  python3 scripts/counter-store-f4.py record --store s.jsonl --input evento.json
  python3 scripts/counter-store-f4.py replay --store s.jsonl [--now X]
      [--expected-hash SHA] [--print-state]
  python3 scripts/counter-store-f4.py exhaustion --store s.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONTRACT = ROOT / "contracts" / "counter-store-v1.json"


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical(obj: Any) -> str:
    """Serialização canônica do contrato: chaves lexicográficas, [",",":"], utf-8."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def read_events(store: Path) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for idx, line in enumerate(store.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception as e:  # noqa: BLE001
            raise ValueError(f"JSONL malformado na linha {idx}: {e}") from e
        if not isinstance(obj, dict):
            raise ValueError(f"linha {idx} não é objeto JSON")
        events.append(obj)
    return events


def build_state(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Replay idêntico ao validador F1 validate-counter-store-v1.py (hash compatível)."""
    state: dict[str, dict[str, Any]] = {}
    for obj in events:
        key = "|".join(
            [
                str(obj.get("episode_id", "")),
                str(obj.get("scope_key", "")),
                str(obj.get("counter_name", "")),
                str(obj.get("dispatch_id", "")),
            ]
        )
        rec = state.setdefault(
            key,
            {
                "episode_id": obj.get("episode_id"),
                "scope_key": obj.get("scope_key"),
                "counter_name": obj.get("counter_name"),
                "dispatch_id": obj.get("dispatch_id", ""),
                "count": 0,
                "errors": 0,
                "last_event_id": None,
            },
        )
        exit_code = obj.get("exit_code")
        outcome = obj.get("outcome")
        op = obj.get("op")
        delta = obj.get("value_delta", 1 if op == "increment" else 0)
        if not isinstance(delta, int):
            delta = 0
        if exit_code == 3 or outcome == "error":
            rec["errors"] += 1  # sem incremento e sem reset (S14)
        elif op == "increment" and outcome in ("success", "failure"):
            rec["count"] += int(delta)
        rec["last_event_id"] = obj.get("event_id")
    return [state[k] for k in sorted(state.keys())]


def state_hash(state: list[dict[str, Any]], now: str | None) -> str:
    replay_obj = {"schema_version": "counter-store.v1", "now": now, "state": state}
    return sha256_text(canonical(replay_obj))


def max_of(decl: dict[str, Any]) -> int | None:
    raw = (
        decl.get("max_total")
        or decl.get("max_per_episode")
        or decl.get("max")
        or decl.get("max_before_psio")
        or decl.get("max_cycles")
    )
    return int(raw) if raw is not None else None


# --------------------------------------------------------------------------- #
# record
# --------------------------------------------------------------------------- #

def mode_record(args: argparse.Namespace) -> int:
    try:
        contract = load_json(Path(args.contract))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler contrato counter-store: {e}", file=sys.stderr)
        return 3
    try:
        payload = load_json(Path(args.input)) if args.input != "-" else json.loads(sys.stdin.read())
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler evento: {e}", file=sys.stderr)
        return 3
    if not isinstance(payload, dict):
        print("ERROR: evento deve ser objeto JSON", file=sys.stderr)
        return 3

    schema = contract.get("event_schema", {})
    required = schema.get("required_fields", [])
    optional = schema.get("optional_fields", [])
    rules = schema.get("field_rules", {})
    allowed = set(required) | set(optional)

    for f in required:
        if f not in payload or payload[f] in (None, ""):
            print(f"ERROR: evento malformado — campo obrigatório ausente: {f}", file=sys.stderr)
            return 3
    unknown = sorted(set(payload.keys()) - allowed)
    if unknown:
        print(f"ERROR: evento malformado — campos desconhecidos: {unknown}", file=sys.stderr)
        return 3
    for f, rule in rules.items():
        if f not in payload:
            continue
        v = payload[f]
        if "const" in rule and v != rule["const"]:
            print(f"ERROR: evento malformado — {f} != {rule['const']!r}", file=sys.stderr)
            return 3
        if "enum" in rule and v not in rule["enum"]:
            print(f"ERROR: evento malformado — {f} fora do enum {rule['enum']}", file=sys.stderr)
            return 3
        t = rule.get("type")
        if t == "string" and not isinstance(v, str):
            print(f"ERROR: evento malformado — {f} deve ser string", file=sys.stderr)
            return 3
        if t == "integer" and (not isinstance(v, int) or isinstance(v, bool)):
            print(f"ERROR: evento malformado — {f} deve ser inteiro", file=sys.stderr)
            return 3
        if isinstance(v, str) and "minLength" in rule and len(v) < rule["minLength"]:
            print(f"ERROR: evento malformado — {f} menor que minLength", file=sys.stderr)
            return 3

    # regras semânticas S14 (violação => exit 2; nada é gravado)
    exit_code = payload.get("exit_code")
    outcome = payload.get("outcome")
    op = payload.get("op")
    delta = payload.get("value_delta", 1 if op == "increment" else 0)
    if exit_code == 3:
        if outcome != "error":
            print("VIOLATION: exit 3 exige outcome=error (S14: nunca conta como sucesso)", file=sys.stderr)
            return 2
        if op == "increment" and delta != 0:
            print("VIOLATION: exit 3 não pode incrementar (S14)", file=sys.stderr)
            return 2
    if outcome == "error" and delta not in (0, None):
        print("VIOLATION: outcome=error não pode incrementar (S14)", file=sys.stderr)
        return 2
    if op == "observe" and delta not in (0, None):
        print("VIOLATION: op=observe não pode incrementar (S14)", file=sys.stderr)
        return 2

    line = canonical(payload)
    store = Path(args.store)
    if store.parent and str(store.parent) not in ("", "."):
        store.parent.mkdir(parents=True, exist_ok=True)
    with store.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")

    print(
        json.dumps(
            {
                "appended": True,
                "counter_name": payload.get("counter_name"),
                "episode_id": payload.get("episode_id"),
                "exit_code": 0,
                "op": op,
                "outcome": outcome,
                "store": str(store),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    print("OK counter-store-f4 record")
    return 0


# --------------------------------------------------------------------------- #
# replay
# --------------------------------------------------------------------------- #

def mode_replay(args: argparse.Namespace) -> int:
    try:
        events = read_events(Path(args.store))
    except FileNotFoundError as e:
        print(f"ERROR: store inexistente: {e}", file=sys.stderr)
        return 3
    except (OSError, ValueError) as e:
        print(f"ERROR: falha ao ler store: {e}", file=sys.stderr)
        return 3

    state = build_state(events)
    h = state_hash(state, args.now)
    if args.print_state:
        print(canonical({"schema_version": "counter-store.v1", "now": args.now, "state": state}))
    print(f"REPLAY_HASH {h}")
    if args.expected_hash and args.expected_hash != h:
        print(f"VIOLATION: hash_mismatch:expected={args.expected_hash}:actual={h}")
        print(f"INVALID hash_mismatch ({len(events)} events)")
        return 2
    print(f"OK counter-store-f4 replay events={len(events)} keys={len(state)}")
    return 0


# --------------------------------------------------------------------------- #
# exhaustion
# --------------------------------------------------------------------------- #

def mode_exhaustion(args: argparse.Namespace) -> int:
    try:
        contract = load_json(Path(args.contract))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler contrato counter-store: {e}", file=sys.stderr)
        return 3
    try:
        events = read_events(Path(args.store))
    except FileNotFoundError as e:
        print(f"ERROR: store inexistente: {e}", file=sys.stderr)
        return 3
    except (OSError, ValueError) as e:
        print(f"ERROR: falha ao ler store: {e}", file=sys.stderr)
        return 3

    declared = contract.get("declared_actions", {})
    if not isinstance(declared, dict):
        print("ERROR: contrato sem 'declared_actions'", file=sys.stderr)
        return 3

    exhausted: list[dict[str, Any]] = []
    for rec in build_state(events):
        name = rec.get("counter_name")
        decl = declared.get(str(name))
        if not isinstance(decl, dict):
            continue
        maxv = max_of(decl)
        if maxv is None:
            continue
        if int(rec.get("count", 0)) >= maxv:
            exhausted.append(
                {
                    "action": decl.get("on_exhaustion"),
                    "counter": name,
                    "count": rec.get("count"),
                    "dispatch_id": rec.get("dispatch_id"),
                    "episode_id": rec.get("episode_id"),
                    "max": maxv,
                    "scope_key": rec.get("scope_key"),
                }
            )
    if exhausted:
        for e in exhausted:
            print(
                f"EXHAUSTED counter={e['counter']} episode={e['episode_id']} scope={e['scope_key']} "
                f"dispatch={e['dispatch_id']} count={e['count']} max={e['max']} action={e['action']}"
            )
        print(f"BLOCKED counter-store-f4 exhausted={len(exhausted)}")
        return 2
    print(f"OK counter-store-f4 exhaustion none events={len(events)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Counter Store F4 (S14): record/replay/exhaustion.")
    ap.add_argument("mode", choices=("record", "replay", "exhaustion"))
    ap.add_argument("--store", required=True, help="JSONL append-only")
    ap.add_argument("--input", help="Evento JSON ('-' para stdin); obrigatório em record")
    ap.add_argument("--contract", default=str(DEFAULT_CONTRACT))
    ap.add_argument("--now", help="Timestamp fixo para replay determinístico")
    ap.add_argument("--expected-hash", help="Hash SHA-256 esperado do estado replayado")
    ap.add_argument("--print-state", action="store_true", help="Imprime o estado replayado (canônico)")
    args = ap.parse_args(argv)

    if args.mode == "record" and not args.input:
        print("ERROR: modo record exige --input", file=sys.stderr)
        return 3
    if args.mode == "record":
        return mode_record(args)
    if args.mode == "replay":
        return mode_replay(args)
    return mode_exhaustion(args)


if __name__ == "__main__":
    raise SystemExit(main())
