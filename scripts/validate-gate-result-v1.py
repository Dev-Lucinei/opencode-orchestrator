#!/usr/bin/env python3
"""Valida Gate Result v1 (M4/S16/V2-R6).

Exit: 0 válido/pass; 2 violação de contrato; 3 uso/erro/malformado.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

CONTRACT_PATH = Path(__file__).resolve().parents[1] / "contracts" / "gate-result-v1.json"
ALLOWED_DECISIONS = {"pass", "blocked", "error"}
ALLOWED_MODES = {"report-only", "enforcing", "disabled"}
ALLOWED_EXITS = {0, 2, 3}
DECISION_EXIT = {"pass": 0, "blocked": 2, "error": 3}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def canonicalize(obj: dict[str, Any], alias_map: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in obj.items():
        ck = alias_map.get(k, k)
        if ck in out and out[ck] != v:
            raise ValueError(f"alias_conflict:{k}->{ck}")
        out[ck] = v
    return out


def canonical_dumps(obj: dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def compute_hash(payload: dict[str, Any]) -> str:
    # hash scope: canonical payload without hash/prev_hash unless explicit
    base = {k: v for k, v in payload.items() if k not in ("hash", "prev_hash")}
    return hashlib.sha256(canonical_dumps(base).encode("utf-8")).hexdigest()


def err(msg: str) -> None:
    print(f"VIOLATION: {msg}", file=sys.stderr)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="JSON file com resultado de gate")
    ap.add_argument("--contract", default=str(CONTRACT_PATH))
    ap.add_argument("--profile", choices=["flat", "hashed"], default="flat")
    ap.add_argument("--now", help="Timestamp fixo para replay (substitui/valida ts)")
    ap.add_argument("--compute-hash", action="store_true", help="Calcula hash canônico e compara quando hash presente")
    args = ap.parse_args()

    try:
        contract = load_json(Path(args.contract))
        data = load_json(Path(args.input))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler JSON: {e}", file=sys.stderr)
        return 3

    if not isinstance(data, dict):
        print("ERROR: input deve ser objeto JSON", file=sys.stderr)
        return 3

    alias_map = contract.get("alias_map", {})
    try:
        obj = canonicalize(data, alias_map)
    except ValueError as e:
        err(str(e))
        return 2

    if args.now:
        obj["ts"] = args.now

    profile = contract["profiles"][args.profile]
    required = profile["required"]
    allowed = set(profile["required"] + profile.get("optional", []))
    # allow schema_version pass-through but not required
    allowed.add("schema_version")

    violations: list[str] = []
    for k in required:
        if k not in obj or obj[k] in (None, ""):
            violations.append(f"missing_required:{k}")

    extra = sorted(set(obj.keys()) - allowed - set(contract.get("canonical_fields", {}).keys()))
    # allow known canonical fields; flag unknown
    known = set(contract.get("canonical_fields", {}).keys()) | {"schema_version"}
    unknown = sorted(set(obj.keys()) - known)
    if unknown:
        violations.append(f"unknown_fields:{unknown}")

    # type/enum checks
    if "decision" in obj and obj["decision"] not in ALLOWED_DECISIONS:
        violations.append(f"invalid_decision:{obj['decision']}")
    if "mode" in obj and obj["mode"] not in ALLOWED_MODES:
        violations.append(f"invalid_mode:{obj['mode']}")
    if "exit_code" in obj:
        if not isinstance(obj["exit_code"], int) or isinstance(obj["exit_code"], bool) or obj["exit_code"] not in ALLOWED_EXITS:
            violations.append(f"invalid_exit_code:{obj['exit_code']}")
    # mapping decision<->exit
    if "decision" in obj and "exit_code" in obj and obj["decision"] in DECISION_EXIT:
        if obj["exit_code"] != DECISION_EXIT[obj["decision"]]:
            violations.append(f"decision_exit_mismatch:{obj['decision']}->{obj['exit_code']}")
    # exit 3 never pass
    if obj.get("exit_code") == 3 and obj.get("decision") == "pass":
        violations.append("exit3_cannot_be_pass")

    # required string fields
    for k in ["event_id", "ts", "run_id", "episode_id", "scope_key", "gate_name", "reason_code"]:
        if k in obj and (not isinstance(obj[k], str) or not obj[k].strip()):
            violations.append(f"invalid_string:{k}")

    # hash check
    if args.profile == "hashed" or (args.compute_hash and "hash" in obj):
        expected = compute_hash(obj)
        if "hash" not in obj:
            violations.append("missing_required:hash")
        elif not isinstance(obj["hash"], str) or not re_fullmatch_hex64(obj["hash"]):
            violations.append("invalid_hash_format")
        elif args.compute_hash and obj["hash"] != expected:
            violations.append(f"hash_mismatch:expected={expected}:actual={obj['hash']}")
        if args.compute_hash:
            print(f"COMPUTED_HASH {expected}")

    if violations:
        for v in violations:
            err(v)
        print(f"INVALID {len(violations)} violation(s)")
        return 2

    # emit canonical normalized form for replay/debug
    print(canonical_dumps({k: obj[k] for k in sorted(obj.keys())}))
    print("OK gate-result-v1")
    return 0


def re_fullmatch_hex64(s: str) -> bool:
    import re
    return bool(re.fullmatch(r"[a-f0-9]{64}", s))


if __name__ == "__main__":
    raise SystemExit(main())
