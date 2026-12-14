#!/usr/bin/env python3
"""Verifica log JSONL hash-chained de gate-result (S16/V2-R6).

Valida cada registro contra o contrato gate-result-v1 (perfil hashed),
recalcula hash canônico, verifica encadeamento prev_hash e emite replay_hash
determinístico.

Replay hash: sha256_hex de "\\n".join(hashes_dos_registros_em_ordem) em UTF-8.
Log vazio => exit 3 (nunca PASS por omissão).

Exit codes (M4): 0 ok | 2 violação/adulteração | 3 malformado/uso/erro.
Exit 3 nunca significa PASS.

Uso:
  python3 scripts/verify-gate-result-log.py --log log.jsonl [--contract c.json] [--json] [--expected-replay-hash HEX]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONTRACT = ROOT / "contracts" / "gate-result-v1.json"
GENESIS_PREV_HASH = "0" * 64

ALLOWED_DECISIONS = {"pass", "blocked", "error"}
ALLOWED_MODES = {"report-only", "enforcing", "disabled"}
ALLOWED_EXITS = {0, 2, 3}
DECISION_EXIT = {"pass": 0, "blocked": 2, "error": 3}
HEX64_RE = re.compile(r"[a-f0-9]{64}")


def emit(reason_code: str, message: str, *, exit_code: int, ok: bool = False, **extra: Any) -> int:
    out: dict[str, Any] = {
        "ok": ok,
        "error": reason_code,
        "message": message,
        "exit_code": exit_code,
        "reason_code": reason_code,
        "tool": "verify-gate-result-log",
    }
    out.update(extra)
    print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    label = "ERROR" if exit_code == 3 else ("VIOLATION" if exit_code == 2 else "OK")
    print(f"{label} verify-gate-result-log {reason_code}: {message}", file=sys.stderr)
    return exit_code


def canonical_dumps(obj: dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def compute_hash(payload: dict[str, Any]) -> str:
    base = {k: v for k, v in payload.items() if k not in ("hash", "prev_hash")}
    return hashlib.sha256(canonical_dumps(base).encode("utf-8")).hexdigest()


def is_hex64(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX64_RE.fullmatch(value))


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


def validate_record(obj: dict[str, Any], contract: dict[str, Any]) -> list[str]:
    violations: list[str] = []
    profile = contract["profiles"]["hashed"]
    required = list(profile["required"]) + ["prev_hash"]  # prev_hash sempre gravado na cadeia
    for k in required:
        if k not in obj or obj[k] in (None, ""):
            violations.append(f"missing_required:{k}")
    known = set(contract.get("canonical_fields", {}).keys()) | {"schema_version"}
    unknown = sorted(set(obj.keys()) - known)
    if unknown:
        violations.append(f"unknown_fields:{unknown}")
    if "decision" in obj and obj["decision"] not in ALLOWED_DECISIONS:
        violations.append(f"invalid_decision:{obj['decision']}")
    if "mode" in obj and obj["mode"] not in ALLOWED_MODES:
        violations.append(f"invalid_mode:{obj['mode']}")
    if "exit_code" in obj:
        ec = obj["exit_code"]
        if not isinstance(ec, int) or isinstance(ec, bool) or ec not in ALLOWED_EXITS:
            violations.append(f"invalid_exit_code:{ec!r}")
    if "decision" in obj and "exit_code" in obj and obj["decision"] in DECISION_EXIT:
        if obj["exit_code"] != DECISION_EXIT[obj["decision"]]:
            violations.append(f"decision_exit_mismatch:{obj['decision']}->{obj['exit_code']}")
    if obj.get("exit_code") == 3 and obj.get("decision") == "pass":
        violations.append("exit3_cannot_be_pass")
    for k in ["event_id", "ts", "run_id", "episode_id", "scope_key", "gate_name", "reason_code"]:
        if k in obj and (not isinstance(obj[k], str) or not obj[k].strip()):
            violations.append(f"invalid_string:{k}")
    if "hash" in obj and not is_hex64(obj["hash"]):
        violations.append("invalid_hash_format")
    if "prev_hash" in obj and not is_hex64(obj["prev_hash"]):
        violations.append("invalid_prev_hash_format")
    return violations


def replay_hash(hashes: list[str]) -> str:
    # esquema determinístico documentado: sha256_hex de "\n".join(hashes) (UTF-8)
    return hashlib.sha256("\n".join(hashes).encode("utf-8")).hexdigest()


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # noqa: A003
        raise ValueError(f"usage:{message}")


def main(argv: list[str] | None = None) -> int:
    ap = _Parser(prog="verify-gate-result-log.py")
    ap.add_argument("--log", required=True)
    ap.add_argument("--contract", default=str(DEFAULT_CONTRACT))
    ap.add_argument("--json", action="store_true", help="Saída JSON (compat; JSON já é emitido)")
    ap.add_argument("--expected-replay-hash")
    try:
        args = ap.parse_args(argv)
    except ValueError as e:
        return emit("usage_error", str(e), exit_code=3)

    try:
        contract = load_json(Path(args.contract))
    except Exception as e:  # noqa: BLE001
        return emit("contract_read_error", f"falha ao ler contrato: {e}", exit_code=3)
    if not isinstance(contract, dict) or "profiles" not in contract:
        return emit("contract_invalid", "contrato inválido", exit_code=3)

    log_path = Path(args.log)
    if not log_path.exists():
        return emit("log_not_found", f"log não encontrado: {log_path}", exit_code=3)
    try:
        text = log_path.read_text(encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        return emit("log_read_error", f"falha ao ler log: {e}", exit_code=3)

    if text == "":
        return emit("empty_log", "log vazio (nunca PASS por omissão)", exit_code=3)
    lines = text.splitlines()
    # detecta arquivo só com whitespace/newlines
    if not any(line.strip() for line in lines):
        return emit("empty_log", "log vazio (nunca PASS por omissão)", exit_code=3)

    hashes: list[str] = []
    prev_hash_expected = GENESIS_PREV_HASH
    seen_event_ids: set[str] = set()
    for idx, line in enumerate(lines, start=1):
        if not line.strip():
            return emit("malformed_line", f"linha em branco: {idx}", exit_code=3, line=idx)
        try:
            raw = json.loads(line)
        except Exception as e:  # noqa: BLE001
            return emit("malformed_line", f"JSON inválido na linha {idx}: {e}", exit_code=3, line=idx)
        if not isinstance(raw, dict):
            return emit("malformed_line", f"linha {idx} não é objeto JSON", exit_code=3, line=idx)
        try:
            obj = canonicalize(raw, contract.get("alias_map", {}))
        except ValueError as e:
            return emit("malformed_line", f"alias_conflict na linha {idx}: {e}", exit_code=3, line=idx)

        violations = validate_record(obj, contract)
        if violations:
            return emit(
                "contract_violation",
                f"violação de contrato na linha {idx}: {','.join(violations)}",
                exit_code=2,
                line=idx,
                event_id=obj.get("event_id"),
            )

        expected_hash = compute_hash(obj)
        if obj.get("hash") != expected_hash:
            return emit(
                "hash_mismatch",
                f"hash divergente na linha {idx}",
                exit_code=2,
                line=idx,
                event_id=obj.get("event_id"),
                expected=expected_hash,
                actual=obj.get("hash"),
            )

        if obj.get("prev_hash") != prev_hash_expected:
            return emit(
                "prev_hash_chain_mismatch",
                f"prev_hash divergente na linha {idx}",
                exit_code=2,
                line=idx,
                event_id=obj.get("event_id"),
                expected_prev_hash=prev_hash_expected,
                actual_prev_hash=obj.get("prev_hash"),
            )

        event_id = obj.get("event_id")
        if isinstance(event_id, str):
            if event_id in seen_event_ids:
                return emit(
                    "duplicate_event_id",
                    f"event_id duplicado na linha {idx}: {event_id}",
                    exit_code=2,
                    line=idx,
                    event_id=event_id,
                )
            seen_event_ids.add(event_id)

        hashes.append(obj["hash"])
        prev_hash_expected = obj["hash"]

    rh = replay_hash(hashes)
    if args.expected_replay_hash and args.expected_replay_hash != rh:
        return emit(
            "replay_hash_mismatch",
            "replay hash divergente",
            exit_code=2,
            expected_replay_hash=args.expected_replay_hash,
            actual_replay_hash=rh,
            count=len(hashes),
        )

    out = {
        "ok": True,
        "gate": "gate-result-log-verify",
        "count": len(hashes),
        "first_hash": hashes[0],
        "last_hash": hashes[-1],
        "replay_hash": rh,
    }
    print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": "internal_error", "message": str(e), "exit_code": 3, "reason_code": "internal_error", "tool": "verify-gate-result-log"}, ensure_ascii=False, sort_keys=True))
        print(f"ERROR verify-gate-result-log internal_error: {e}", file=sys.stderr)
        raise SystemExit(3)
