#!/usr/bin/env python3
"""Validador do Event Log Geral repo-local (event-log.v1, S5).

Domínio separado do EXT registry. Stdlib-only, Python 3.8+.

Uso:
  python3 validate-event-log.py --input /path/to/event-log.jsonl [--strict] [--json]
  cat event-log.jsonl | python3 validate-event-log.py --input -

Exit: 0 ok, 1 erros de validação, 2 uso/arquivo/parse.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "event-log.v1"
EVENT_ID_RE = re.compile(r"^[A-Za-z0-9._:-]+$")
EVENT_TYPE_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]*$")
ALLOWED_ACTOR_KIND = {"agent", "human", "system", "script"}
ALLOWED_SEVERITY = {"debug", "info", "warn", "error", "audit"}
ALLOWED_REDACTION = {"none", "redacted", "partial"}
ALLOWED_RETENTION = {"ephemeral", "short", "standard", "long", "permanent"}
REQUIRED = ["schema_version", "event_id", "ts", "actor", "event_type", "entity", "payload", "redaction"]
ROOT_ALLOWED = set(REQUIRED) | {
    "severity",
    "retention",
    "correlation_id",
    "causation_id",
    "refs",
    "notes",
}
ACTOR_ALLOWED = {"kind", "id"}
ENTITY_ALLOWED = {"kind", "id"}
REDACTION_ALLOWED = {"status", "policy", "redacted_fields", "notes"}
RETENTION_ALLOWED = {"class", "until", "policy_ref"}
REF_ALLOWED = {"kind", "value"}


@dataclass
class Err:
    line: int
    code: str
    msg: str


def parse_ts(v: Any) -> bool:
    if not isinstance(v, str) or not v:
        return False
    try:
        datetime.fromisoformat(v.replace("Z", "+00:00"))
        return True
    except Exception:
        return False


def _is_nonempty_str(v: Any, min_len: int = 1, max_len: int | None = None) -> bool:
    if not isinstance(v, str):
        return False
    if len(v) < min_len:
        return False
    if max_len is not None and len(v) > max_len:
        return False
    return True


def validate_event(obj: dict[str, Any], line: int, strict: bool = True) -> list[Err]:
    errs: list[Err] = []
    for k in REQUIRED:
        if k not in obj:
            errs.append(Err(line, "MISSING_FIELD", f"campo obrigatório ausente: {k}"))
    if errs:
        return errs

    if strict:
        extra = set(obj.keys()) - ROOT_ALLOWED
        if extra:
            errs.append(Err(line, "ADDITIONAL_PROPERTY", f"campos não permitidos no root: {sorted(extra)}"))

    if obj.get("schema_version") != SCHEMA_VERSION:
        errs.append(Err(line, "SCHEMA_VERSION", f"schema_version deve ser {SCHEMA_VERSION}"))

    eid = obj.get("event_id")
    if not _is_nonempty_str(eid, 8, 128) or not EVENT_ID_RE.match(eid):
        errs.append(Err(line, "EVENT_ID", "event_id inválido (8-128, [A-Za-z0-9._:-])"))

    if not parse_ts(obj.get("ts")):
        errs.append(Err(line, "TS", "ts inválido (ISO-8601)"))

    actor = obj.get("actor")
    if not isinstance(actor, dict):
        errs.append(Err(line, "ACTOR", "actor deve ser objeto"))
    else:
        if strict:
            extra_a = set(actor.keys()) - ACTOR_ALLOWED
            if extra_a:
                errs.append(Err(line, "ACTOR_ADDITIONAL", f"campos não permitidos em actor: {sorted(extra_a)}"))
        if actor.get("kind") not in ALLOWED_ACTOR_KIND:
            errs.append(Err(line, "ACTOR_KIND", "actor.kind inválido"))
        if not _is_nonempty_str(actor.get("id"), 1, 256):
            errs.append(Err(line, "ACTOR_ID", "actor.id inválido"))

    et = obj.get("event_type")
    if not _is_nonempty_str(et, 3, 128) or not EVENT_TYPE_RE.match(et):
        errs.append(Err(line, "EVENT_TYPE", "event_type inválido (min 3, [a-z0-9][a-z0-9._:-]*)"))

    entity = obj.get("entity")
    if not isinstance(entity, dict):
        errs.append(Err(line, "ENTITY", "entity deve ser objeto"))
    else:
        if strict:
            extra_e = set(entity.keys()) - ENTITY_ALLOWED
            if extra_e:
                errs.append(Err(line, "ENTITY_ADDITIONAL", f"campos não permitidos em entity: {sorted(extra_e)}"))
        if not _is_nonempty_str(entity.get("kind"), 1, 64):
            errs.append(Err(line, "ENTITY_KIND", "entity.kind inválido"))
        if not _is_nonempty_str(entity.get("id"), 1, 256):
            errs.append(Err(line, "ENTITY_ID", "entity.id inválido"))

    sev = obj.get("severity")
    if sev is not None and sev not in ALLOWED_SEVERITY:
        errs.append(Err(line, "SEVERITY", "severity inválido"))

    payload = obj.get("payload")
    if not isinstance(payload, dict):
        errs.append(Err(line, "PAYLOAD", "payload deve ser objeto"))

    redaction = obj.get("redaction")
    if not isinstance(redaction, dict):
        errs.append(Err(line, "REDACTION", "redaction deve ser objeto"))
    else:
        if strict:
            extra_r = set(redaction.keys()) - REDACTION_ALLOWED
            if extra_r:
                errs.append(Err(line, "REDACTION_ADDITIONAL", f"campos não permitidos em redaction: {sorted(extra_r)}"))
        rs = redaction.get("status")
        if rs not in ALLOWED_REDACTION:
            errs.append(Err(line, "REDACTION_STATUS", "redaction.status inválido"))
        if rs in {"redacted", "partial"}:
            rf = redaction.get("redacted_fields")
            if not isinstance(rf, list) or not all(_is_nonempty_str(x, 1, 256) for x in rf):
                errs.append(Err(line, "REDACTION_FIELDS", "redaction.redacted_fields deve ser array de strings quando status redacted/partial"))
        if "policy" in redaction and not _is_nonempty_str(redaction.get("policy"), 1, 128):
            errs.append(Err(line, "REDACTION_POLICY", "redaction.policy inválido"))
        if "redacted_fields" in redaction:
            rf = redaction.get("redacted_fields")
            if not isinstance(rf, list) or not all(_is_nonempty_str(x, 1, 256) for x in rf):
                errs.append(Err(line, "REDACTION_FIELDS", "redaction.redacted_fields inválido"))
        if "notes" in redaction and not isinstance(redaction.get("notes"), str):
            errs.append(Err(line, "REDACTION_NOTES", "redaction.notes inválido"))

    retention = obj.get("retention")
    if retention is not None:
        if not isinstance(retention, dict):
            errs.append(Err(line, "RETENTION", "retention deve ser objeto"))
        else:
            if strict:
                extra_ret = set(retention.keys()) - RETENTION_ALLOWED
                if extra_ret:
                    errs.append(Err(line, "RETENTION_ADDITIONAL", f"campos não permitidos em retention: {sorted(extra_ret)}"))
            if retention.get("class") not in ALLOWED_RETENTION:
                errs.append(Err(line, "RETENTION_CLASS", "retention.class inválido"))
            until = retention.get("until")
            if until is not None and not parse_ts(until):
                errs.append(Err(line, "RETENTION_UNTIL", "retention.until inválido"))
            if "policy_ref" in retention and not isinstance(retention.get("policy_ref"), str):
                errs.append(Err(line, "RETENTION_POLICY_REF", "retention.policy_ref inválido"))

    for opt_key, max_len in (("correlation_id", 128), ("causation_id", 128)):
        if opt_key in obj and not _is_nonempty_str(obj.get(opt_key), 1, max_len):
            errs.append(Err(line, opt_key.upper(), f"{opt_key} inválido"))

    if "notes" in obj and not isinstance(obj.get("notes"), str):
        errs.append(Err(line, "NOTES", "notes inválido"))
    if isinstance(obj.get("notes"), str) and len(obj["notes"]) > 2000:
        errs.append(Err(line, "NOTES", "notes excede 2000 caracteres"))

    refs = obj.get("refs")
    if refs is not None:
        if not isinstance(refs, list):
            errs.append(Err(line, "REFS", "refs deve ser array"))
        else:
            for i, ref in enumerate(refs):
                if not isinstance(ref, dict):
                    errs.append(Err(line, "REF_ITEM", f"refs[{i}] deve ser objeto"))
                    continue
                if strict:
                    extra_ref = set(ref.keys()) - REF_ALLOWED
                    if extra_ref:
                        errs.append(Err(line, "REF_ADDITIONAL", f"campos não permitidos em refs[{i}]: {sorted(extra_ref)}"))
                if not _is_nonempty_str(ref.get("kind"), 1, 64):
                    errs.append(Err(line, "REF_KIND", f"refs[{i}].kind inválido"))
                if not _is_nonempty_str(ref.get("value"), 1, 512):
                    errs.append(Err(line, "REF_VALUE", f"refs[{i}].value inválido"))

    return errs


def validate_lines(lines: list[str], strict: bool = True) -> dict[str, Any]:
    errs: list[Err] = []
    seen: set[str] = set()
    total = 0
    for i, raw in enumerate(lines, start=1):
        if not raw.strip():
            continue
        total += 1
        try:
            obj = json.loads(raw)
        except Exception as e:
            errs.append(Err(i, "JSON", f"JSON inválido: {e}"))
            continue
        if not isinstance(obj, dict):
            errs.append(Err(i, "TYPE", "linha deve ser objeto JSON"))
            continue
        errs.extend(validate_event(obj, i, strict=strict))
        eid = obj.get("event_id")
        if isinstance(eid, str):
            if eid in seen:
                errs.append(Err(i, "DUP_EVENT_ID", f"event_id duplicado: {eid}"))
            seen.add(eid)
    return {
        "ok": len(errs) == 0,
        "schema_version": SCHEMA_VERSION,
        "total_lines": total,
        "errors": [e.__dict__ for e in errs],
        "strict": strict,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Valida Event Log Geral repo-local (S5).")
    ap.add_argument("--input", required=True, help="Arquivo JSONL ou '-' para stdin")
    ap.add_argument("--strict", action="store_true", help="Rejeita campos adicionais")
    ap.add_argument("--json", action="store_true", help="Saída JSON (default)")
    args = ap.parse_args(argv)

    try:
        if args.input == "-":
            raw = sys.stdin.read()
        else:
            p = Path(args.input)
            if not p.exists():
                print(json.dumps({"ok": False, "error": f"file_not_found:{p}"}, ensure_ascii=False))
                return 2
            raw = p.read_text(encoding="utf-8")
    except Exception as e:
        print(json.dumps({"ok": False, "error": f"read_error:{e}"}, ensure_ascii=False))
        return 2

    res = validate_lines(raw.splitlines(), strict=bool(args.strict))
    res["input"] = args.input
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
