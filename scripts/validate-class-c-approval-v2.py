#!/usr/bin/env python3
"""Valida aprovação Classe C v2 (M9/V2-R5).

Exit: 0 válido; 2 ausente/inválido/mismatch/expirado/reuso nonce; 3 uso/malformado.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_CONTRACT = Path(__file__).resolve().parents[1] / "contracts" / "class-c-approval-v2.json"


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_ts(value: str, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(field)
    v = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(v)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def norm_alias(obj: dict[str, Any], alias_map: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in obj.items():
        ck = alias_map.get(k, k)
        if ck in out and out[ck] != v:
            raise ValueError(f"alias_conflict:{k}->{ck}")
        out[ck] = v
    return out


def load_nonce_store(path: Path) -> set[str]:
    nonces: set[str] = set()
    if not path.exists():
        return nonces
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception as e:  # noqa: BLE001
            raise ValueError(f"nonce_store_malformed_line:{i}:{e}") from e
        if isinstance(obj, dict):
            nonce = obj.get("single_use_nonce") or obj.get("nonce")
            if isinstance(nonce, str) and nonce:
                nonces.add(nonce)
        elif isinstance(obj, str):
            nonces.add(obj)
        else:
            raise ValueError(f"nonce_store_malformed_line:{i}")
    return nonces


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="JSON da aprovação Classe C")
    ap.add_argument("--contract", default=str(DEFAULT_CONTRACT))
    ap.add_argument("--now", help="Timestamp ISO-8601 fixo para verificação de expiração")
    ap.add_argument("--nonce-store", help="JSONL append-only com nonces usados")
    ap.add_argument("--record-nonce", action="store_true", help="Anexa nonce ao store se válido (uso controlado)")
    args = ap.parse_args()

    try:
        contract = load_json(Path(args.contract))
        raw = load_json(Path(args.input))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler JSON: {e}", file=sys.stderr)
        return 3
    if not isinstance(raw, dict):
        print("ERROR: input deve ser objeto JSON", file=sys.stderr)
        return 3

    try:
        obj = norm_alias(raw, contract.get("alias_map", {}))
    except ValueError as e:
        print(f"VIOLATION: {e}", file=sys.stderr)
        return 2

    violations: list[str] = []
    required = contract.get("required_fields", [])
    rules = contract.get("field_rules", {})

    for field in required:
        if field not in obj or obj[field] in (None, ""):
            violations.append(f"missing_field:{field}")

    # field rules
    for field, rule in rules.items():
        if field not in obj:
            continue
        val = obj[field]
        if "const" in rule and val != rule["const"]:
            violations.append(f"invalid_field:{field}:expected_const:{rule['const']}")
        if "enum" in rule and val not in rule["enum"]:
            violations.append(f"invalid_field:{field}:not_in_enum")
        expected_type = rule.get("type")
        if expected_type == "string":
            if not isinstance(val, str):
                violations.append(f"invalid_type:{field}:expected_string")
            elif "minLength" in rule and len(val) < rule["minLength"]:
                violations.append(f"invalid_field:{field}:minLength")
            if isinstance(val, str) and "pattern" in rule and not re.fullmatch(rule["pattern"], val):
                violations.append(f"invalid_field:{field}:pattern")
        elif expected_type == "integer":
            if not isinstance(val, int) or isinstance(val, bool):
                violations.append(f"invalid_type:{field}:expected_integer")
        elif isinstance(expected_type, list):
            if "integer" in expected_type and isinstance(val, int) and not isinstance(val, bool):
                pass
            elif "string" in expected_type and isinstance(val, str) and val.strip():
                pass
            else:
                violations.append(f"invalid_type:{field}:expected_one_of:{expected_type}")
        if rule.get("format") == "date-time" and isinstance(val, str):
            try:
                parse_ts(val, field)
            except Exception:
                violations.append(f"invalid_field:{field}:invalid_datetime")

    # cross checks only when base fields present/valid enough
    def get_str(name: str) -> str | None:
        v = obj.get(name)
        return v if isinstance(v, str) else None

    target_sha = get_str("target_sha")
    ci_sha = get_str("ci_sha")
    scan_sha = get_str("scan_sha")
    if target_sha and ci_sha and ci_sha != target_sha:
        violations.append("mismatch:ci_sha_must_match_target_sha")
    if target_sha and scan_sha and scan_sha != target_sha:
        violations.append("mismatch:scan_sha_must_match_target_sha")
    head = get_str("head")
    target_ref = get_str("target_ref")
    if target_sha and head and target_ref:
        ok = (head == target_sha) or target_sha.startswith(head) or (target_ref == head) or (target_ref == target_sha) or target_sha.startswith(target_ref)
        if not ok:
            violations.append("mismatch:head_target_sha_target_ref_inconsistent")

    issued_at = expires_at = now_dt = None
    if isinstance(obj.get("issued_at"), str):
        try:
            issued_at = parse_ts(obj["issued_at"], "issued_at")
        except Exception:
            pass
    if isinstance(obj.get("expires_at"), str):
        try:
            expires_at = parse_ts(obj["expires_at"], "expires_at")
        except Exception:
            pass
    if args.now:
        try:
            now_dt = parse_ts(args.now, "--now")
        except Exception as e:  # noqa: BLE001
            print(f"ERROR: --now inválido: {e}", file=sys.stderr)
            return 3
    else:
        now_dt = datetime.now(timezone.utc)

    if issued_at and expires_at and expires_at <= issued_at:
        violations.append("invalid_field:expires_at_must_be_after_issued_at")
    if expires_at and now_dt and now_dt >= expires_at:
        violations.append("expired:expires_at")

    # nonce reuse
    nonce = get_str("single_use_nonce")
    nonce_store_ref = get_str("nonce_store_ref")
    store_path = Path(args.nonce_store) if args.nonce_store else (Path(nonce_store_ref) if nonce_store_ref else None)
    if nonce and store_path:
        try:
            used = load_nonce_store(store_path)
        except Exception as e:  # noqa: BLE001
            print(f"ERROR: falha ao ler nonce store: {e}", file=sys.stderr)
            return 3
        if nonce in used:
            violations.append("nonce_reuse:single_use_nonce")

    if violations:
        for v in violations:
            print(f"VIOLATION: {v}", file=sys.stderr)
        print(f"INVALID {len(violations)} violation(s)")
        return 2

    # optional controlled append
    if args.record_nonce and nonce and store_path:
        store_path.parent.mkdir(parents=True, exist_ok=True)
        with store_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"single_use_nonce": nonce, "recorded_at": now_dt.isoformat().replace("+00:00", "Z")}, ensure_ascii=False) + "\n")
        print(f"NONCE_RECORDED {store_path}")

    print("OK class-c-approval-v2")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
