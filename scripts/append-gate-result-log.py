#!/usr/bin/env python3
"""Append-only hash-chained gate-result log (S16/V2-R6).

Lê um gate-result (JSON), canonicaliza, valida (perfil hashed), encadeia por
hash/prev_hash e acrescenta UMA linha JSONL canônica. Fail-closed: log
existente malformado/hash inválido/cadeia quebrada => exit 3; duplicata de
event_id => exit 2; nunca encadeia em base podre.

Serialização canônica (contrato gate-result-v1): JSON UTF-8, chaves
lexicográficas, separators (',',':'), sem newline extra no payload; hash =
sha256 do payload canônico SEM hash/prev_hash. prev_hash = hash do último
registro válido do log; log vazio/inexistente => GENESIS_PREV_HASH ("0"*64).

Exit codes (M4): 0 ok | 2 bloqueio/violação | 3 malformado/uso/erro.
Exit 3 nunca significa PASS.

Uso:
  python3 scripts/append-gate-result-log.py --input gr.json --log log.jsonl [--now TS] [--dry-run]
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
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
    """Emite UMA linha JSON em stdout + linha humana em stderr (sem traceback)."""
    out: dict[str, Any] = {
        "ok": ok,
        "error": reason_code,
        "message": message,
        "exit_code": exit_code,
        "reason_code": reason_code,
        "tool": "append-gate-result-log",
    }
    out.update(extra)
    print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    label = "ERROR" if exit_code == 3 else ("VIOLATION" if exit_code == 2 else "OK")
    print(f"{label} append-gate-result-log {reason_code}: {message}", file=sys.stderr)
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


def validate_record(obj: dict[str, Any], contract: dict[str, Any], *, for_chain: bool) -> list[str]:
    """Valida registro canônico (perfil hashed). for_chain=True exige hash/prev_hash."""
    violations: list[str] = []
    profile = contract["profiles"]["hashed"]
    required = list(profile["required"])
    if for_chain:
        # na cadeia, prev_hash é obrigatório (sempre gravado)
        required = list(dict.fromkeys(required + ["prev_hash"]))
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

    if "hash" in obj:
        if not is_hex64(obj["hash"]):
            violations.append("invalid_hash_format")
        else:
            expected = compute_hash(obj)
            if obj["hash"] != expected:
                violations.append("hash_mismatch")
    if "prev_hash" in obj and not is_hex64(obj["prev_hash"]):
        violations.append("invalid_prev_hash_format")
    return violations


def read_and_validate_existing_log(log_path: Path, contract: dict[str, Any]) -> tuple[list[dict[str, Any]], str | None]:
    """Lê e valida log existente. Retorna (records, last_hash) ou levanta ValueError."""
    if not log_path.exists():
        return [], None
    text = log_path.read_text(encoding="utf-8")
    if text == "":
        return [], None
    # cauda corrompida/linha parcial (arquivo sem newline final) é malformada:
    # nunca truncar/consertar aqui — fail-closed (padrão counter-store F4).
    if not text.endswith("\n"):
        n_lines = len(text.splitlines())
        raise ValueError(
            f"malformed_existing_log:missing_final_newline:{n_lines}:"
            "cauda corrompida (linha parcial sem quebra final; nada foi truncado)"
        )
    lines = text.splitlines()
    # arquivo não vazio mas só whitespace/newlines => malformado (não encadear em base ambígua)
    if not lines:
        raise ValueError("malformed_existing_log:empty_nonblank")
    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, line in enumerate(lines, start=1):
        if not line.strip():
            raise ValueError(f"malformed_existing_log:blank_line:{idx}")
        try:
            raw = json.loads(line)
        except Exception as e:  # noqa: BLE001
            raise ValueError(f"malformed_existing_log:invalid_json:{idx}:{e}") from e
        if not isinstance(raw, dict):
            raise ValueError(f"malformed_existing_log:not_object:{idx}")
        alias_map = contract.get("alias_map", {})
        try:
            obj = canonicalize(raw, alias_map)
        except ValueError as e:
            raise ValueError(f"malformed_existing_log:alias_conflict:{idx}:{e}") from e
        # valida formato/contrato/hash
        v = validate_record(obj, contract, for_chain=True)
        if v:
            raise ValueError(f"malformed_existing_log:contract_violation:{idx}:{','.join(v)}")
        # prev_hash chain
        expected_prev = GENESIS_PREV_HASH if not records else records[-1]["hash"]
        if obj.get("prev_hash") != expected_prev:
            raise ValueError(f"malformed_existing_log:prev_hash_chain_mismatch:{idx}")
        eid = obj.get("event_id")
        if isinstance(eid, str):
            if eid in seen_ids:
                raise ValueError(f"malformed_existing_log:duplicate_event_id:{idx}:{eid}")
            seen_ids.add(eid)
        records.append(obj)
    last_hash = records[-1]["hash"] if records else None
    return records, last_hash


def build_record(data: dict[str, Any], contract: dict[str, Any], now: str | None) -> dict[str, Any]:
    alias_map = contract.get("alias_map", {})
    obj = canonicalize(data, alias_map)
    if now:
        obj["ts"] = now
    # força schema_version canônico
    obj["schema_version"] = "gate-result.v1"

    # valida campos do perfil hashed, exceto hash/prev_hash que serão calculados
    profile = contract["profiles"]["hashed"]
    required = [k for k in profile["required"] if k not in ("hash", "prev_hash")]
    # reuso de validate_record sem exigir hash/prev_hash: checa o resto manualmente
    violations: list[str] = []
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
    if violations:
        raise ValueError("input_invalid:" + ";".join(violations))

    # remove hash/prev_hash do input (prev_hash da cadeia é a fonte de verdade; determinístico)
    obj.pop("hash", None)
    obj.pop("prev_hash", None)
    return obj


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # noqa: A003
        raise ValueError(f"usage:{message}")


def main(argv: list[str] | None = None) -> int:
    ap = _Parser(prog="append-gate-result-log.py")
    ap.add_argument("--input", required=True, help="JSON file com resultado de gate")
    ap.add_argument("--log", required=True, help="Log JSONL append-only")
    ap.add_argument("--contract", default=str(DEFAULT_CONTRACT))
    ap.add_argument("--now", help="Timestamp fixo para replay (substitui ts)")
    ap.add_argument("--dry-run", action="store_true")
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

    try:
        data = load_json(Path(args.input))
    except Exception as e:  # noqa: BLE001
        return emit("input_read_error", f"falha ao ler input JSON: {e}", exit_code=3)
    if not isinstance(data, dict):
        return emit("input_invalid", "input deve ser objeto JSON", exit_code=3)

    try:
        base = build_record(data, contract, args.now)
    except ValueError as e:
        msg = str(e)
        if msg.startswith("alias_conflict:"):
            return emit("alias_conflict", msg, exit_code=2)
        return emit("input_invalid", msg, exit_code=3)

    log_path = Path(args.log)
    lock_path = log_path.with_name(log_path.name + ".lock")
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
    except Exception as e:  # noqa: BLE001
        return emit("io_error", f"falha ao criar diretório do log: {e}", exit_code=3)

    # lock + valida existente + append atômico
    try:
        with lock_path.open("a+", encoding="utf-8") as lockf:
            fcntl.flock(lockf.fileno(), fcntl.LOCK_EX)
            try:
                try:
                    records, last_hash = read_and_validate_existing_log(log_path, contract)
                except ValueError as e:
                    return emit("malformed_existing_log", str(e), exit_code=3)

                event_id = base.get("event_id")
                existing_ids = {r.get("event_id") for r in records}
                if event_id in existing_ids:
                    return emit(
                        "duplicate_event_id",
                        f"event_id já existe no log: {event_id}",
                        exit_code=2,
                        event_id=event_id,
                        log=str(log_path),
                    )

                prev_hash = last_hash if last_hash is not None else GENESIS_PREV_HASH
                record = dict(base)
                record["prev_hash"] = prev_hash
                record["hash"] = compute_hash(record)

                # sanity: validação final do registro encadeado
                final_v = validate_record(record, contract, for_chain=True)
                if final_v:
                    return emit("internal_validation_error", ";".join(final_v), exit_code=3)

                line = canonical_dumps(record) + "\n"
                if args.dry_run:
                    print(canonical_dumps({
                        "ok": True,
                        "dry_run": True,
                        "event_id": record["event_id"],
                        "hash": record["hash"],
                        "prev_hash": record["prev_hash"],
                        "log": str(log_path),
                    }))
                    return 0

                # append atômico sob lock
                with log_path.open("a", encoding="utf-8") as fh:
                    fh.write(line)
                    fh.flush()
                    os.fsync(fh.fileno())
                # fsync dir (best effort on platforms that support it)
                try:
                    dir_fd = os.open(str(log_path.parent), os.O_RDONLY)
                    try:
                        os.fsync(dir_fd)
                    finally:
                        os.close(dir_fd)
                except OSError:
                    pass
            finally:
                fcntl.flock(lockf.fileno(), fcntl.LOCK_UN)
    except OSError as e:
        return emit("io_error", f"falha de I/O no log/lock: {e}", exit_code=3)

    out = {
        "ok": True,
        "tool": "append-gate-result-log",
        "event_id": record["event_id"],
        "hash": record["hash"],
        "prev_hash": record["prev_hash"],
        "log": str(log_path),
    }
    print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(e), "exit_code": 3, "reason_code": "internal_error", "tool": "append-gate-result-log"}, ensure_ascii=False, sort_keys=True))
        print(f"ERROR append-gate-result-log internal_error: {e}", file=sys.stderr)
        raise SystemExit(3)
