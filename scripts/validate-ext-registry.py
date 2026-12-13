#!/usr/bin/env python3
"""Validador do registro de consultas externas (ext-registry.v1).

Uso:
  python3 validate-ext-registry.py --input /path/to/registry.jsonl [--strict]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ID_RE = re.compile(r"^EXT-[0-9]{8}-[a-z0-9-]+-[0-9]{4}$")
SHA_RE = re.compile(r"^[a-f0-9]{64}$")
ALLOWED_STATUS = {"prepared", "awaiting_human_gate", "captured", "partial", "blocked", "failed"}
ALLOWED_ACTOR = {"agent", "human", "system"}
ALLOWED_TRANSPORT = {"browse", "kimi-webbridge"}
ALLOWED_EVENT_KIND = {"state_transition", "evidence_added", "note_added"}
ALLOWED_FROM = ALLOWED_STATUS | {None}
TRANSITIONS = {
    ("prepared", "awaiting_human_gate"), ("prepared", "captured"), ("prepared", "partial"),
    ("prepared", "blocked"), ("prepared", "failed"),
    ("awaiting_human_gate", "prepared"), ("awaiting_human_gate", "partial"),
    ("awaiting_human_gate", "blocked"), ("awaiting_human_gate", "failed"),
    ("partial", "awaiting_human_gate"), ("partial", "captured"), ("partial", "blocked"), ("partial", "failed"),
    ("captured", "captured"), ("blocked", "blocked"), ("failed", "failed"),
}
TERMINAL_SELF = {"captured", "blocked", "failed"}
REQUIRED = [
    "schema_version","event_id","id","topic","revision","event_ts","updated_at","actor",
    "from_status","to_status","status","reason","event_kind","transport","transport_handle",
    "target","sanitization","evidence_paths","notes","risk_notes"
]
ROOT_ALLOWED = set(REQUIRED) | {
    "objective","preflight_snapshot","webbridge_session","transport_state","truncation_signals",
    "snapshot_revalidated","snapshot_event_ref","chat_url","agents","transport_session"
}
TARGET_ALLOWED = {"url","title","fingerprint"}
EVID_ALLOWED = {"path","kind","sha256","captured_at","transport_handle","target_fingerprint"}


@dataclass
class Err:
    line: int
    code: str
    msg: str


def parse_ts(v: str) -> bool:
    if not isinstance(v, str) or not v:
        return False
    try:
        datetime.fromisoformat(v.replace("Z", "+00:00")) if v.endswith("Z") else datetime.fromisoformat(v)
        return True
    except Exception:
        return False


def validate_event(obj: dict, line: int, strict: bool) -> list[Err]:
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

    if obj.get("schema_version") != "ext-registry.v1":
        errs.append(Err(line, "SCHEMA_VERSION", "schema_version deve ser ext-registry.v1"))
    if not isinstance(obj.get("event_id"), str) or len(obj.get("event_id", "")) < 8:
        errs.append(Err(line, "EVENT_ID", "event_id inválido"))
    if not isinstance(obj.get("id"), str) or not ID_RE.match(obj["id"]):
        errs.append(Err(line, "ID", "id não corresponde ao padrão EXT-YYYYMMDD-...-0000"))
    if not isinstance(obj.get("topic"), str) or not obj["topic"].strip():
        errs.append(Err(line, "TOPIC", "topic vazio"))
    rev = obj.get("revision")
    if not isinstance(rev, int) or rev < 1:
        errs.append(Err(line, "REVISION", "revision deve ser inteiro >=1"))
    if not parse_ts(obj.get("event_ts", "")) or not parse_ts(obj.get("updated_at", "")):
        errs.append(Err(line, "TIMESTAMP", "event_ts/updated_at inválidos"))
    if obj.get("actor") not in ALLOWED_ACTOR:
        errs.append(Err(line, "ACTOR", "actor inválido"))

    fs, ts, st = obj.get("from_status"), obj.get("to_status"), obj.get("status")
    if fs not in ALLOWED_FROM:
        errs.append(Err(line, "FROM_STATUS", "from_status inválido"))
    if ts not in ALLOWED_STATUS or st not in ALLOWED_STATUS:
        errs.append(Err(line, "STATUS", "to_status/status inválido"))
    if ts != st:
        errs.append(Err(line, "STATUS_MISMATCH", "status deve ser igual a to_status"))
    if isinstance(rev, int) and rev == 1 and fs is not None:
        errs.append(Err(line, "FROM_STATUS_R1", "revision==1 exige from_status null"))
    if isinstance(rev, int) and rev != 1 and fs is None:
        errs.append(Err(line, "FROM_STATUS_RX", "revision>1 exige from_status"))
    if not isinstance(obj.get("reason"), str) or not obj["reason"].strip():
        errs.append(Err(line, "REASON", "reason vazio"))
    ek = obj.get("event_kind")
    if ek not in ALLOWED_EVENT_KIND:
        errs.append(Err(line, "EVENT_KIND", "event_kind inválido"))
    if fs is not None and (fs, ts) not in TRANSITIONS:
        errs.append(Err(line, "TRANSITION", f"transição inválida: {fs}->{ts}"))
    if fs == ts and fs in TERMINAL_SELF and ek == "state_transition":
        errs.append(Err(line, "TERMINAL_EVENT_KIND", "auto-enriquecimento terminal não pode ser state_transition"))
    if fs == "awaiting_human_gate" and ts == "prepared" and strict:
        if obj.get("snapshot_revalidated") is not True:
            errs.append(Err(line, "POST_HANDOFF_SNAPSHOT", "awaiting_human_gate->prepared exige snapshot_revalidated=true no strict"))
        ref = obj.get("snapshot_event_ref")
        if not isinstance(ref, str) or not ref.strip():
            errs.append(Err(line, "POST_HANDOFF_SNAPSHOT_REF", "awaiting_human_gate->prepared exige snapshot_event_ref no strict"))

    tr = obj.get("transport")
    th = obj.get("transport_handle")
    if tr is None:
        # "nenhum transporte" (decisão C): transport null é permitido, mas exige
        # transport_state explícito e ausência de handle de transporte.
        if th is not None:
            errs.append(Err(line, "TRANSPORT_HANDLE", "transport null exige transport_handle null"))
        tstate = obj.get("transport_state")
        if not isinstance(tstate, str) or not tstate.strip():
            errs.append(Err(line, "TRANSPORT_STATE", "transport null exige transport_state não vazio"))
    else:
        if tr not in ALLOWED_TRANSPORT:
            errs.append(Err(line, "TRANSPORT", "transport inválido"))
        if not isinstance(th, str) or len(th) < 3:
            errs.append(Err(line, "TRANSPORT_HANDLE", "transport_handle inválido"))

    target = obj.get("target")
    target_fp = None
    if not isinstance(target, dict):
        errs.append(Err(line, "TARGET", "target deve ser objeto"))
    else:
        if strict:
            extra_t = set(target.keys()) - TARGET_ALLOWED
            if extra_t:
                errs.append(Err(line, "TARGET_ADDITIONAL", f"campos não permitidos em target: {sorted(extra_t)}"))
        if not isinstance(target.get("url"), str) or len(target.get("url", "")) < 8:
            errs.append(Err(line, "TARGET_URL", "target.url inválido"))
        tfp = target.get("fingerprint")
        if not isinstance(tfp, str) or len(tfp) < 16:
            errs.append(Err(line, "TARGET_FP", "target.fingerprint inválido"))
        else:
            target_fp = tfp

    san = obj.get("sanitization")
    if not isinstance(san, dict):
        errs.append(Err(line, "SANITIZATION", "sanitization deve ser objeto"))
    else:
        if san.get("status") not in {"PASS", "FAIL"}:
            errs.append(Err(line, "SAN_STATUS", "sanitization.status inválido"))
        if not isinstance(san.get("sha256"), str) or not SHA_RE.match(san.get("sha256", "")):
            errs.append(Err(line, "SAN_SHA", "sanitization.sha256 inválido"))
        mc = san.get("matches_count")
        if not isinstance(mc, int) or mc < 0:
            errs.append(Err(line, "SAN_MATCHES", "sanitization.matches_count inválido"))

    eps = obj.get("evidence_paths")
    if not isinstance(eps, list):
        errs.append(Err(line, "EVIDENCE_PATHS", "evidence_paths deve ser array"))
    else:
        for i, ep in enumerate(eps):
            if not isinstance(ep, dict):
                errs.append(Err(line, "EVIDENCE_ITEM", f"evidence_paths[{i}] deve ser objeto"))
                continue
            if strict:
                extra_e = set(ep.keys()) - EVID_ALLOWED
                if extra_e:
                    errs.append(Err(line, "EVIDENCE_ADDITIONAL", f"campos não permitidos em evidence[{i}]: {sorted(extra_e)}"))
            for rk in ["path", "kind", "captured_at", "transport_handle", "target_fingerprint"]:
                if not isinstance(ep.get(rk), str) or not ep.get(rk):
                    errs.append(Err(line, "EVIDENCE_FIELD", f"evidence_paths[{i}].{rk} inválido"))
            if not parse_ts(ep.get("captured_at", "")):
                errs.append(Err(line, "EVIDENCE_TS", f"evidence_paths[{i}].captured_at inválido"))
            sha = ep.get("sha256")
            if sha is not None and (not isinstance(sha, str) or not SHA_RE.match(sha)):
                errs.append(Err(line, "EVIDENCE_SHA", f"evidence_paths[{i}].sha256 inválido"))
            if target_fp and ep.get("target_fingerprint") and ep.get("target_fingerprint") != target_fp:
                errs.append(Err(line, "EVIDENCE_TARGET_MISMATCH", f"evidence_paths[{i}].target_fingerprint difere de target.fingerprint"))
            if ep.get("transport_handle") and obj.get("transport_handle") and ep.get("transport_handle") != obj.get("transport_handle"):
                errs.append(Err(line, "EVIDENCE_HANDLE_MISMATCH", f"evidence_paths[{i}].transport_handle difere de transport_handle do evento"))

    if not isinstance(obj.get("risk_notes"), list):
        errs.append(Err(line, "RISK_NOTES", "risk_notes deve ser array"))
    if not isinstance(obj.get("notes"), str):
        errs.append(Err(line, "NOTES", "notes deve ser string"))

    if strict and obj.get("event_ts") != obj.get("updated_at"):
        errs.append(Err(line, "STRICT_TS", "strict: event_ts deve ser igual a updated_at"))

    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    path = Path(args.input)
    if not path.exists():
        print(f"ERRO: arquivo não encontrado: {path}", file=sys.stderr)
        return 2

    errs: list[Err] = []
    seen_event_ids: set[str] = set()
    last_rev_by_id: dict[str, int] = {}
    total = 0
    for i, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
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

        if obj.get("schema_version") != "ext-registry.v1":
            if args.strict:
                errs.append(Err(i, "LEGACY_OR_SCHEMA", "strict: entrada não é ext-registry.v1"))
            continue

        errs.extend(validate_event(obj, i, args.strict))
        eid = obj.get("event_id")
        if isinstance(eid, str):
            if eid in seen_event_ids:
                errs.append(Err(i, "DUP_EVENT_ID", f"event_id duplicado: {eid}"))
            seen_event_ids.add(eid)
        rid = obj.get("id")
        rev = obj.get("revision")
        if isinstance(rid, str) and isinstance(rev, int):
            prev = last_rev_by_id.get(rid)
            if prev is not None and rev == prev:
                errs.append(Err(i, "REV_DUP", f"revisão duplicada para {rid}: {rev}"))
            if prev is not None and rev < prev and args.strict:
                errs.append(Err(i, "REV_MONOTONIC", f"revision não monotônica para {rid}: {prev}->{rev}"))
            last_rev_by_id[rid] = max(rev, prev or 0)

    ok = len(errs) == 0
    print(json.dumps({"ok": ok, "input": str(path), "total_lines": total, "errors": [e.__dict__ for e in errs], "strict": args.strict}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
