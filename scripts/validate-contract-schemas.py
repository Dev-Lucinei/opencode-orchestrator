#!/usr/bin/env python3
"""Valida schemas/contratos A-013 (DP-4, delegation_plan, mission_contract, context_budget, ext-registry.v1).

Stdlib-only. Schemas versionados declarativos ficam em schemas/*.v1.schema.json.
A-014: reforça R8-R10 quando truncamento=aplicado e bloqueia truncamento silencioso de P0-P2 (heurístico).
A-015: gate checkável de segurança externa (externa_nao_validada + done sem confirmada_localmente/validação local).
S6: valida work-item-trace.v1 (extensão compatível DP-4, evidência tipada/refs estruturadas).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMAS_DIR = REPO_ROOT / "schemas"

SCHEMA_BY_TYPE = {
    "dp4-summary": "dp4-summary.v1.schema.json",
    "delegation-plan": "delegation-plan.v1.schema.json",
    "mission-contract": "mission-contract.v1.schema.json",
    "context-budget": "context-budget.v1.schema.json",
    "ext-registry-event": "ext-registry-event.v1.schema.json",
    "work-item-trace": "work-item-trace.v1.schema.json",
    "evidence": "evidence.v1.schema.json",
}

STATUS = {"done", "blocked", "partial"}
DP4_REQ = ["objetivo", "acao executada", "resultado/artefato", "evidencia", "status"]
DP4_CONTEXTO_CLASSES = {"C0", "C1", "C2", "C3", "C4", "C5", "C6"}
DP4_TRUNC = {"none", "aplicado", "[LACUNA]"}
DP4_ECP = {"sim", "nao", "[N/A]", "[LACUNA]"}
CB_CLASSES = {"C0", "C1", "C2", "C3", "C4", "C5", "C6"}
OWNER_ROLES = {"gerente-produto", "gerente-projeto", "tech-lead"}
TYPED_REF_KIND_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
TRACE_WORK_ITEM_TYPES = {"slice", "task", "bug", "incident", "proposal", "other"}
TRACE_STATUS = {"done", "blocked", "partial"}
TRACE_STEP_STATUS = {"done", "blocked", "partial", "skipped"}
TRACE_REF_VERIFIED = {"local", "external_unvalidated", "external_confirmed", "not_applicable"}


def e(msg: str) -> str:
    return msg


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.replace("_", " ").strip().lower())


def norm_value(v: str) -> str:
    v = v.strip()
    if v.upper() in {"[LACUNA]", "[N/A]"}:
        return v.upper()
    if norm(v) in {"[n/a]", "n/a", "na"}:
        return "[N/A]"
    return norm(v)


def load_json(path_or_stdin: str) -> Any:
    text = sys.stdin.read() if path_or_stdin == "-" else Path(path_or_stdin).expanduser().read_text(encoding="utf-8")
    text = text.strip()
    if not text:
        raise ValueError("entrada vazia")
    return json.loads(text)


def load_text(path_or_stdin: str) -> str:
    return sys.stdin.read() if path_or_stdin == "-" else Path(path_or_stdin).expanduser().read_text(encoding="utf-8")


def resolve_schema_path(contract_type: str) -> Path | None:
    name = SCHEMA_BY_TYPE.get(contract_type)
    if not name:
        return None
    return SCHEMAS_DIR / name


def load_schema(contract_type: str) -> tuple[dict[str, Any] | None, list[str]]:
    """Carrega schema declarativo do SCHEMAS_DIR (uso efetivo, A-013/S1).

    Valida existência e JSON parseável. Não aplica JSON Schema engine (stdlib-only);
    a validação semântica permanece no código Python alinhado ao SoT.
    """
    errs: list[str] = []
    path = resolve_schema_path(contract_type)
    if path is None:
        return None, [f"schema: no schema mapped for type '{contract_type}'"]
    if not path.exists():
        return None, [f"schema: missing schema file {path}"]
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except Exception as ex:
        return None, [f"schema: invalid JSON in {path}: {ex}"]
    if not isinstance(obj, dict):
        return None, [f"schema: top-level must be object in {path}"]
    # Sanity checks leves para drift acidental
    sid = obj.get("$id")
    if not isinstance(sid, str) or not sid.strip():
        errs.append(f"schema: missing/invalid $id in {path}")
    stitle = obj.get("title")
    if not isinstance(stitle, str) or not stitle.strip():
        errs.append(f"schema: missing/invalid title in {path}")
    return obj, errs


def parse_dp4_markdown(text: str) -> dict[str, str]:
    m = re.search(r"^## Resumo do Subagente\s*$", text, re.M)
    if not m:
        return {}
    block = text[m.end():]
    n = re.search(r"^## ", block, re.M)
    if n:
        block = block[:n.start()]
    out: dict[str, str] = {}
    for line in block.splitlines():
        mm = re.match(r"^\s*-\s*([^:]+):\s*(.*)$", line)
        if mm:
            out[norm(mm.group(1))] = mm.group(2).strip()
    return out


def parse_dp4_jsonish(obj: Any) -> dict[str, str]:
    if not isinstance(obj, dict):
        return {}
    # Accept direct normalized keys or raw keys
    out: dict[str, str] = {}
    for k, v in obj.items():
        if not isinstance(k, str):
            continue
        nk = norm(k)
        if isinstance(v, (str, int, float, bool)) or v is None:
            out[nk] = "" if v is None else str(v)
        else:
            out[nk] = json.dumps(v, ensure_ascii=False)
    return out


def _get(data: dict[str, str], *keys: str) -> str:
    for k in keys:
        v = data.get(k)
        if v is not None:
            return v
    return ""


def _has(data: dict[str, str], *keys: str) -> bool:
    return any(k in data for k in keys)


def validate_dp4(data: dict[str, str]) -> list[str]:
    errs: list[str] = []
    if not data:
        return ["R0: missing '## Resumo do Subagente' or DP-4 object"]
    # Aliases v1 (A-013): aceitar chaves canônicas e variantes já toleradas no ecossistema.
    req_aliases = {
        "objetivo": ["objetivo"],
        "acao executada": ["acao executada"],
        "resultado/artefato": ["resultado/artefato", "resultado artefato"],
        "evidencia": ["evidencia"],
        "status": ["status"],
    }
    for k, aliases in req_aliases.items():
        if not _get(data, *aliases):
            errs.append(f"R1-R4: missing required field '{k}'")
    st = _get(data, "status")
    if st not in STATUS:
        errs.append(f"R1: status '{st}' not in {sorted(STATUS)}")
    ev = _get(data, "evidencia")
    if st == "done" and (not ev or ev == "[LACUNA]"):
        errs.append("R3: done requires verifiable evidence")
    br = _get(data, "bloqueios/riscos", "bloqueios riscos")
    pa = _get(data, "proxima acao recomendada", "proxima acao")
    if st in {"blocked", "partial"} and (not br or not pa):
        errs.append("R4: blocked/partial require bloqueios/riscos and proxima acao recomendada")

    cc = _get(data, "contexto classe", "contexto_classe")
    if cc and cc not in DP4_CONTEXTO_CLASSES and cc != "[LACUNA]":
        errs.append(f"R8: contexto_classe '{cc}' must be in {sorted(DP4_CONTEXTO_CLASSES)} or [LACUNA]")
    tr_raw = _get(data, "truncamento")
    tr = norm_value(tr_raw) if tr_raw else "none"
    if tr in {"none", "nenhum", "nao", "no"}:
        tr = "none"
    if tr_raw and tr not in DP4_TRUNC:
        errs.append(f"R8: truncamento '{tr_raw}' must be one of {sorted(DP4_TRUNC)}")
    ecp_raw = _get(data, "evidencia critica preservada", "evidencia_critica_preservada")
    ecp_norm = norm_value(ecp_raw) if ecp_raw else ""
    if ecp_raw and ecp_norm not in DP4_ECP:
        errs.append(f"R8: evidencia_critica_preservada '{ecp_raw}' must be in {sorted(DP4_ECP)}")
    io = _get(data, "itens omitidos resumo", "itens_omitidos_resumo")
    be = _get(data, "budget estimado", "budget_estimado")
    be_key_present = _has(data, "budget estimado", "budget_estimado")
    if be_key_present and not be:
        errs.append("R10: budget_estimado present but empty; use [PREMISSA] or [LACUNA] when unavailable")
    if tr == "aplicado":
        # A-014: R8-R10 exigidos/consistentes quando truncamento=aplicado
        if not cc:
            errs.append("R8/A-014: truncamento=aplicado requires contexto_classe")
        if not be:
            errs.append("R10/A-014: truncamento=aplicado requires budget_estimado")
        if not ecp_raw:
            errs.append("R8/A-014: truncamento=aplicado requires evidencia_critica_preservada")
        if not io or io == "[]":
            errs.append("R9: truncamento=aplicado requires itens_omitidos_resumo")
        # A-014: P0-P2 não podem ser truncados silenciosamente (heurístico checkável)
        if ecp_norm == "nao":
            errs.append("R9/A-014: evidencia_critica_preservada=nao is incompatible with truncamento=aplicado (P0-P2 must not be silently truncated)")
        if io and re.search(r"\bP[012]\b", io):
            errs.append("R9/A-014: itens_omitidos_resumo indicates P0/P1/P2 omission; P0-P2 must not be truncated silently (heuristic; document [LACUNA processual] if false positive)")
    if tr == "[LACUNA]" and st == "done":
        errs.append("R9: truncamento=[LACUNA] incompatible with status=done without explicit justification")

    # A-015: gate segurança externa — evidência externa não pode sustentar done sem validação local.
    summary_text = "\n".join(str(v) for v in data.values())
    has_externa_nv = bool(re.search(r"externa_nao_validada", summary_text, re.I))
    has_confirmada = bool(re.search(r"confirmada_localmente|validad[ao](?:_|\s+)localmente", summary_text, re.I))
    if has_externa_nv and st == "done" and not has_confirmada:
        errs.append(
            "A-015: evidencia externa marcada como externa_nao_validada nao pode sustentar status=done sem confirmada_localmente/validacao local registrada (heuristico; [LACUNA processual])"
        )
    return errs


def is_str_list(v: Any) -> bool:
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def validate_context_budget(obj: Any, path: str = "$") -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, dict):
        return [f"{path}: must be object"]
    req = ["class", "max_input_tokens_est", "max_output_tokens_est", "priority_evidence", "truncation_policy"]
    for k in req:
        if k not in obj:
            errs.append(f"{path}.{k}: missing required field")
    cls = obj.get("class")
    if cls is not None and cls not in CB_CLASSES:
        errs.append(f"{path}.class: '{cls}' not in {sorted(CB_CLASSES)}")
    for k in ["max_input_tokens_est", "max_output_tokens_est"]:
        v = obj.get(k)
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v < 0):
            errs.append(f"{path}.{k}: must be integer >= 0")
    pe = obj.get("priority_evidence")
    if pe is not None and not is_str_list(pe):
        errs.append(f"{path}.priority_evidence: must be array of strings")
    tp = obj.get("truncation_policy")
    if tp is not None and (not isinstance(tp, str) or not tp.strip()):
        errs.append(f"{path}.truncation_policy: must be non-empty string")
    return errs


def validate_mission_contract(obj: Any, path: str = "$", *, require_full: bool = True) -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, dict):
        return [f"{path}: must be object"]
    # Base fields per delegacao-e-board.md example; full fields per contrato-missao-general.md.
    req_base = ["skill_path", "allowed_inputs", "expected_outputs", "forbidden_actions", "local_validation_required"]
    req_full = req_base + ["expected_evidence"]
    req = req_full if require_full else req_base
    for k in req:
        if k not in obj:
            errs.append(f"{path}.{k}: missing required field")
    if require_full and ("objective" not in obj and "objetivo" not in obj):
        errs.append(f"{path}.objective|objetivo: missing required field (alias accepted)")
    for k in ["objective", "objetivo"]:
        if k in obj and (not isinstance(obj[k], str) or not obj[k].strip()):
            errs.append(f"{path}.{k}: must be non-empty string")
    if "skill_path" in obj and not isinstance(obj["skill_path"], str):
        errs.append(f"{path}.skill_path: must be string")
    for k in ["allowed_inputs", "expected_outputs", "forbidden_actions", "expected_evidence"]:
        if k in obj and not is_str_list(obj[k]):
            errs.append(f"{path}.{k}: must be array of strings")
    lvr = obj.get("local_validation_required")
    if lvr is not None and not isinstance(lvr, bool):
        errs.append(f"{path}.local_validation_required: must be boolean")
    return errs


def validate_delegation_plan(obj: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, dict):
        return ["$: must be object"]
    plan = obj.get("delegation_plan") if "delegation_plan" in obj else obj
    if not isinstance(plan, dict):
        return ["$.delegation_plan: must be object"]
    for k in ["owner_role", "objective", "subtasks", "integration_criteria"]:
        if k not in plan:
            errs.append(f"$.{k}: missing required field")
    role = plan.get("owner_role")
    if role is not None and role not in OWNER_ROLES:
        errs.append(f"$.owner_role: '{role}' not in {sorted(OWNER_ROLES)}")
    if "objective" in plan and (not isinstance(plan["objective"], str) or not plan["objective"].strip()):
        errs.append("$.objective: must be non-empty string")
    subtasks = plan.get("subtasks")
    if subtasks is not None:
        if not isinstance(subtasks, list) or not subtasks:
            errs.append("$.subtasks: must be non-empty array")
        else:
            for i, st in enumerate(subtasks):
                sp = f"$.subtasks[{i}]"
                if not isinstance(st, dict):
                    errs.append(f"{sp}: must be object")
                    continue
                for k in ["id", "agent", "objective", "scope", "depends_on", "deliverable", "expected_evidence", "done_when", "risks"]:
                    if k not in st:
                        errs.append(f"{sp}.{k}: missing required field")
                for k in ["id", "agent", "objective"]:
                    if k in st and (not isinstance(st[k], str) or not st[k].strip()):
                        errs.append(f"{sp}.{k}: must be non-empty string")
                for k in ["depends_on", "expected_evidence", "done_when", "risks", "pending_decisions"]:
                    if k in st and not is_str_list(st[k]):
                        errs.append(f"{sp}.{k}: must be array of strings")
                ee = st.get("expected_evidence")
                if isinstance(ee, list) and len(ee) < 1:
                    errs.append(f"{sp}.expected_evidence: must have at least 1 item (BL-014)")
                mc = st.get("mission_contract")
                if mc is not None:
                    errs.extend(validate_mission_contract(mc, f"{sp}.mission_contract", require_full=False))
                cb = st.get("context_budget")
                if cb is not None:
                    errs.extend(validate_context_budget(cb, f"{sp}.context_budget"))
                agent = st.get("agent")
                if agent == "@general" and mc is None:
                    errs.append(f"{sp}.mission_contract: required when agent=@general (delegacao-e-board.md §1)")
    ic = plan.get("integration_criteria")
    if ic is not None and not is_str_list(ic):
        errs.append("$.integration_criteria: must be array of strings")
    th = plan.get("transversal_handoffs")
    if th is not None:
        if not isinstance(th, list):
            errs.append("$.transversal_handoffs: must be array")
        else:
            for i, h in enumerate(th):
                hp = f"$.transversal_handoffs[{i}]"
                if not isinstance(h, dict):
                    errs.append(f"{hp}: must be object")
                    continue
                for k in ["from", "to", "payload"]:
                    if k not in h or not isinstance(h.get(k), str):
                        errs.append(f"{hp}.{k}: missing/invalid string")
    return errs


def validate_typed_ref(obj: Any, path: str) -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, dict):
        return [f"{path}: must be object"]
    allowed = {"kind", "value", "label", "verified"}
    extra = set(obj.keys()) - allowed
    if extra:
        errs.append(f"{path}: unknown fields {sorted(extra)}")
    for k in ["kind", "value"]:
        if k not in obj:
            errs.append(f"{path}.{k}: missing required field")
    kind = obj.get("kind")
    if kind is not None:
        if not isinstance(kind, str) or not TYPED_REF_KIND_RE.match(kind) or len(kind) > 32:
            errs.append(f"{path}.kind: must match ^[a-z][a-z0-9_-]*$ and len<=32")
    value = obj.get("value")
    if value is not None:
        if not isinstance(value, str) or not value.strip() or len(value) > 512:
            errs.append(f"{path}.value: must be non-empty string len<=512")
        elif "\n" in value or "\r" in value:
            errs.append(f"{path}.value: must not contain line breaks")
    label = obj.get("label")
    if label is not None and (not isinstance(label, str) or len(label) > 256):
        errs.append(f"{path}.label: must be string len<=256")
    verified = obj.get("verified")
    if verified is not None and verified not in TRACE_REF_VERIFIED:
        errs.append(f"{path}.verified: '{verified}' not in {sorted(TRACE_REF_VERIFIED)}")
    # R-EV1 structural check (kind:value shape) - kind and value already validate separately.
    if isinstance(kind, str) and isinstance(value, str) and kind and value:
        if not re.match(r"^[a-z][a-z0-9_-]*:.+", f"{kind}:{value}"):
            errs.append(f"{path}: typed ref must match <tipo>:<valor>")
    return errs


def _validate_typed_ref_array(obj: Any, path: str, *, min_items: int = 0) -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, list):
        return [f"{path}: must be array"]
    if len(obj) < min_items:
        errs.append(f"{path}: must have at least {min_items} item(s)")
    for i, item in enumerate(obj):
        errs.extend(validate_typed_ref(item, f"{path}[{i}]"))
    return errs


def validate_work_item_trace(obj: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, dict):
        return ["$: must be object"]
    allowed_top = {"schema_version", "trace_id", "work_item", "flow", "classification", "steps", "summary", "refs"}
    extra = set(obj.keys()) - allowed_top
    if extra:
        errs.append(f"$: unknown fields {sorted(extra)}")
    for k in ["schema_version", "trace_id", "work_item", "flow", "classification", "steps", "summary", "refs"]:
        if k not in obj:
            errs.append(f"$.{k}: missing required field")

    if obj.get("schema_version") != "work-item-trace.v1":
        errs.append("$.schema_version: must be 'work-item-trace.v1'")
    trace_id = obj.get("trace_id")
    if trace_id is not None and (not isinstance(trace_id, str) or not re.match(r"^[A-Za-z0-9._:-]+$", trace_id) or len(trace_id) < 3 or len(trace_id) > 128):
        errs.append("$.trace_id: must match ^[A-Za-z0-9._:-]+$ and len 3..128")

    wi = obj.get("work_item")
    if isinstance(wi, dict):
        wi_allowed = {"id", "title", "type", "source_refs"}
        wi_extra = set(wi.keys()) - wi_allowed
        if wi_extra:
            errs.append(f"$.work_item: unknown fields {sorted(wi_extra)}")
        for k in ["id", "title", "type"]:
            if k not in wi:
                errs.append(f"$.work_item.{k}: missing required field")
        if "id" in wi and (not isinstance(wi["id"], str) or not wi["id"].strip() or len(wi["id"]) > 128):
            errs.append("$.work_item.id: must be non-empty string len<=128")
        if "title" in wi and (not isinstance(wi["title"], str) or not wi["title"].strip() or len(wi["title"]) > 256):
            errs.append("$.work_item.title: must be non-empty string len<=256")
        if "type" in wi and wi["type"] not in TRACE_WORK_ITEM_TYPES:
            errs.append(f"$.work_item.type: '{wi['type']}' not in {sorted(TRACE_WORK_ITEM_TYPES)}")
        if "source_refs" in wi:
            errs.extend(_validate_typed_ref_array(wi["source_refs"], "$.work_item.source_refs"))
    elif wi is not None:
        errs.append("$.work_item: must be object")

    flow = obj.get("flow")
    if isinstance(flow, dict):
        flow_allowed = {"name", "entrypoint", "objective"}
        flow_extra = set(flow.keys()) - flow_allowed
        if flow_extra:
            errs.append(f"$.flow: unknown fields {sorted(flow_extra)}")
        for k in ["name", "entrypoint", "objective"]:
            if k not in flow:
                errs.append(f"$.flow.{k}: missing required field")
        for k, mx in [("name", 128), ("entrypoint", 256), ("objective", 500)]:
            if k in flow and (not isinstance(flow[k], str) or not flow[k].strip() or len(flow[k]) > mx):
                errs.append(f"$.flow.{k}: must be non-empty string len<={mx}")
    elif flow is not None:
        errs.append("$.flow: must be object")

    cls = obj.get("classification")
    if isinstance(cls, dict):
        cls_allowed = {"normative", "verifiable", "runtime_enforced"}
        cls_extra = set(cls.keys()) - cls_allowed
        if cls_extra:
            errs.append(f"$.classification: unknown fields {sorted(cls_extra)}")
        for k in cls_allowed:
            if k not in cls:
                errs.append(f"$.classification.{k}: missing required field")
            elif not isinstance(cls[k], str) or not cls[k].strip():
                errs.append(f"$.classification.{k}: must be non-empty string")
    elif cls is not None:
        errs.append("$.classification: must be object")

    steps = obj.get("steps")
    if isinstance(steps, list):
        if not steps:
            errs.append("$.steps: must have at least 1 item")
        for i, st in enumerate(steps):
            sp = f"$.steps[{i}]"
            if not isinstance(st, dict):
                errs.append(f"{sp}: must be object")
                continue
            st_allowed = {"id", "name", "status", "actor", "inputs", "outputs", "evidence_refs", "notes"}
            st_extra = set(st.keys()) - st_allowed
            if st_extra:
                errs.append(f"{sp}: unknown fields {sorted(st_extra)}")
            for k in ["id", "name", "status", "evidence_refs"]:
                if k not in st:
                    errs.append(f"{sp}.{k}: missing required field")
            if "id" in st and (not isinstance(st["id"], str) or not st["id"].strip() or len(st["id"]) > 64):
                errs.append(f"{sp}.id: must be non-empty string len<=64")
            if "name" in st and (not isinstance(st["name"], str) or not st["name"].strip() or len(st["name"]) > 256):
                errs.append(f"{sp}.name: must be non-empty string len<=256")
            if "status" in st and st["status"] not in TRACE_STEP_STATUS:
                errs.append(f"{sp}.status: '{st['status']}' not in {sorted(TRACE_STEP_STATUS)}")
            if "actor" in st and (not isinstance(st["actor"], str) or len(st["actor"]) > 128):
                errs.append(f"{sp}.actor: must be string len<=128")
            if "inputs" in st:
                errs.extend(_validate_typed_ref_array(st["inputs"], f"{sp}.inputs"))
            if "outputs" in st:
                errs.extend(_validate_typed_ref_array(st["outputs"], f"{sp}.outputs"))
            if "evidence_refs" in st:
                errs.extend(_validate_typed_ref_array(st["evidence_refs"], f"{sp}.evidence_refs"))
            if "notes" in st and (not isinstance(st["notes"], str) or len(st["notes"]) > 1000):
                errs.append(f"{sp}.notes: must be string len<=1000")
    elif steps is not None:
        errs.append("$.steps: must be array")

    summary = obj.get("summary")
    if isinstance(summary, dict):
        s_allowed = {"status", "outcome", "evidence_refs", "dp4_summary_ref", "limitations"}
        s_extra = set(summary.keys()) - s_allowed
        if s_extra:
            errs.append(f"$.summary: unknown fields {sorted(s_extra)}")
        for k in ["status", "outcome", "evidence_refs", "limitations"]:
            if k not in summary:
                errs.append(f"$.summary.{k}: missing required field")
        if "status" in summary and summary["status"] not in TRACE_STATUS:
            errs.append(f"$.summary.status: '{summary['status']}' not in {sorted(TRACE_STATUS)}")
        if "outcome" in summary and (not isinstance(summary["outcome"], str) or not summary["outcome"].strip()):
            errs.append("$.summary.outcome: must be non-empty string")
        if "evidence_refs" in summary:
            errs.extend(_validate_typed_ref_array(summary["evidence_refs"], "$.summary.evidence_refs", min_items=1))
        if "dp4_summary_ref" in summary:
            errs.extend(validate_typed_ref(summary["dp4_summary_ref"], "$.summary.dp4_summary_ref"))
        if "limitations" in summary:
            lim = summary["limitations"]
            if not isinstance(lim, list) or not all(isinstance(x, str) and x.strip() for x in lim):
                errs.append("$.summary.limitations: must be array of non-empty strings")
    elif summary is not None:
        errs.append("$.summary: must be object")

    refs = obj.get("refs")
    if isinstance(refs, dict):
        r_allowed = {"typed_evidence_spec", "dp4_contract", "related"}
        r_extra = set(refs.keys()) - r_allowed
        if r_extra:
            errs.append(f"$.refs: unknown fields {sorted(r_extra)}")
        for k in ["typed_evidence_spec", "dp4_contract"]:
            if k not in refs:
                errs.append(f"$.refs.{k}: missing required field")
            else:
                errs.extend(validate_typed_ref(refs[k], f"$.refs.{k}"))
        if "related" in refs:
            errs.extend(_validate_typed_ref_array(refs["related"], "$.refs.related"))
    elif refs is not None:
        errs.append("$.refs: must be object")

    return errs


def load_ext_registry_module():
    path = REPO_ROOT / "scripts" / "validate-ext-registry.py"
    spec = importlib.util.spec_from_file_location("validate_ext_registry", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _is_iso_ts(v: Any) -> bool:
    if not isinstance(v, str) or not v.strip():
        return False
    try:
        from datetime import datetime
        datetime.fromisoformat(v.replace("Z", "+00:00"))
        return True
    except Exception:
        return False


def validate_evidence(obj: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, dict):
        return ["input deve ser objeto JSON"]
    req = [
        "schema_version", "smoke_id", "ts", "captured_at", "transport_attempted",
        "transport_selected", "connected", "target", "steps", "result", "no_external_submit", "notes",
    ]
    for k in req:
        if k not in obj:
            errs.append(f"MISSING_FIELD: {k}")
    if errs:
        return errs
    allowed = set(req)
    extra = set(obj.keys()) - allowed
    if extra:
        errs.append(f"ADDITIONAL_PROPERTY: {sorted(extra)}")
    if obj.get("schema_version") != "evidence.v1":
        errs.append("SCHEMA_VERSION: esperado evidence.v1")
    if not isinstance(obj.get("smoke_id"), str) or len(obj["smoke_id"]) < 3:
        errs.append("smoke_id: string minLength 3")
    for k in ("ts", "captured_at"):
        if not _is_iso_ts(obj.get(k)):
            errs.append(f"{k}: ISO8601 inválido/ausente")
    ta = obj.get("transport_attempted")
    if not isinstance(ta, list) or not ta or not all(isinstance(x, str) and x.strip() for x in ta):
        errs.append("transport_attempted: array não vazia de strings")
    ts = obj.get("transport_selected")
    if ts is not None and (not isinstance(ts, str) or not ts.strip()):
        errs.append("transport_selected: string não vazia ou null")
    if not isinstance(obj.get("connected"), bool):
        errs.append("connected: boolean")
    target = obj.get("target")
    if not isinstance(target, dict):
        errs.append("target: objeto")
    else:
        t_allowed = {"url", "title", "fingerprint_real_ou_lacuna"}
        extra_t = set(target.keys()) - t_allowed
        if extra_t:
            errs.append(f"target.ADDITIONAL_PROPERTY: {sorted(extra_t)}")
        for k in ("url", "title", "fingerprint_real_ou_lacuna"):
            if k not in target:
                errs.append(f"target.MISSING_FIELD: {k}")
        if not isinstance(target.get("url"), str) or not target.get("url", "").strip():
            errs.append("target.url: string não vazia")
        if not isinstance(target.get("title"), str):
            errs.append("target.title: string")
        fp = target.get("fingerprint_real_ou_lacuna")
        if not isinstance(fp, str) or not fp.strip():
            errs.append("target.fingerprint_real_ou_lacuna: string não vazia (fingerprint real ou lacuna explícita)")
    steps = obj.get("steps")
    if not isinstance(steps, list) or not steps:
        errs.append("steps: array não vazia")
    else:
        for i, st in enumerate(steps):
            sp = f"steps[{i}]"
            if not isinstance(st, dict):
                errs.append(f"{sp}: objeto")
                continue
            s_allowed = {"name", "ok", "detail", "captured_at"}
            extra_s = set(st.keys()) - s_allowed
            if extra_s:
                errs.append(f"{sp}.ADDITIONAL_PROPERTY: {sorted(extra_s)}")
            if not isinstance(st.get("name"), str) or not st.get("name", "").strip():
                errs.append(f"{sp}.name: string não vazia")
            if not isinstance(st.get("ok"), bool):
                errs.append(f"{sp}.ok: boolean")
            if "detail" in st and not isinstance(st.get("detail"), str):
                errs.append(f"{sp}.detail: string")
            if "captured_at" in st and not _is_iso_ts(st.get("captured_at")):
                errs.append(f"{sp}.captured_at: ISO8601 inválido")
    if obj.get("result") not in {"pass", "fail", "blocked"}:
        errs.append("result: enum pass|fail|blocked")
    if not isinstance(obj.get("no_external_submit"), bool):
        errs.append("no_external_submit: boolean")
    if not isinstance(obj.get("notes"), str):
        errs.append("notes: string")
    return errs


def validate_ext_registry_event_input(path_or_stdin: str, strict: bool) -> list[str]:
    text = load_text(path_or_stdin)
    stripped = text.strip()
    if not stripped:
        return ["input: empty"]
    # JSONL or single JSON object
    objs = []
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            objs = [json.loads(stripped)]
        except Exception:
            objs = []
    if not objs:
        for i, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except Exception as ex:
                return [f"line {i}: invalid JSON: {ex}"]
            if not isinstance(obj, dict):
                return [f"line {i}: expected JSON object"]
            objs.append(obj)
    if not objs:
        return ["input: no JSON objects found"]
    mod = load_ext_registry_module()
    errs: list[str] = []
    seen_event_ids: set[str] = set()
    last_rev_by_id: dict[str, int] = {}
    for idx, obj in enumerate(objs, start=1):
        line = idx
        eobjs = mod.validate_event(obj, line, strict)
        errs.extend([f"line {line} {x.code}: {x.msg}" for x in eobjs])
        eid = obj.get("event_id")
        if isinstance(eid, str):
            if eid in seen_event_ids:
                errs.append(f"line {line} DUP_EVENT_ID: {eid}")
            seen_event_ids.add(eid)
        rid = obj.get("id")
        rev = obj.get("revision")
        if isinstance(rid, str) and isinstance(rev, int):
            prev = last_rev_by_id.get(rid)
            if prev is not None and rev == prev:
                errs.append(f"line {line} REV_DUP: revisão duplicada para {rid}: {rev}")
            if prev is not None and rev < prev and strict:
                errs.append(f"line {line} REV_MONOTONIC: revision não monotônica para {rid}: {prev}->{rev}")
            last_rev_by_id[rid] = max(rev, prev or 0)
    return errs


def cmd_validate(args: argparse.Namespace) -> int:
    t = args.type
    schema_path = resolve_schema_path(t)
    schema_obj = None
    schema_errs: list[str] = []
    try:
        schema_obj, schema_errs = load_schema(t)
    except Exception as ex:
        schema_errs = [f"schema: load error: {ex}"]
    try:
        if t == "dp4-summary":
            # Accept markdown text or JSON object
            text = load_text(args.input)
            data = parse_dp4_markdown(text)
            if not data:
                # try JSON
                try:
                    obj = json.loads(text)
                    data = parse_dp4_jsonish(obj)
                except Exception:
                    data = {}
            errs = validate_dp4(data)
        elif t == "delegation-plan":
            obj = load_json(args.input)
            errs = validate_delegation_plan(obj)
        elif t == "mission-contract":
            obj = load_json(args.input)
            errs = validate_mission_contract(obj)
        elif t == "context-budget":
            obj = load_json(args.input)
            errs = validate_context_budget(obj)
        elif t == "ext-registry-event":
            errs = validate_ext_registry_event_input(args.input, strict=args.strict)
        elif t == "work-item-trace":
            obj = load_json(args.input)
            errs = validate_work_item_trace(obj)
        elif t == "evidence":
            obj = load_json(args.input)
            errs = validate_evidence(obj)
        else:
            errs = [f"unknown type: {t}"]
    except Exception as ex:
        errs = [f"input_error: {ex}"]

    errs = schema_errs + errs
    ok = len(errs) == 0
    schema_meta = {
        "path": str(schema_path) if schema_path else None,
        "loaded": schema_obj is not None,
        "id": schema_obj.get("$id") if isinstance(schema_obj, dict) else None,
    }
    if args.json:
        print(json.dumps({"ok": ok, "type": t, "input": args.input, "schema": schema_meta, "errors": errs}, ensure_ascii=False))
    else:
        print("OK" if ok else "INVALID")
        for e in errs:
            print(f"- {e}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Valida contratos/schemas A-013 (stdlib-only)")
    ap.add_argument("--type", required=True, choices=["dp4-summary", "delegation-plan", "mission-contract", "context-budget", "ext-registry-event", "work-item-trace", "evidence"])
    ap.add_argument("--input", required=True, help="Caminho do arquivo ou '-' para stdin")
    ap.add_argument("--strict", action="store_true", help="Modo estrito (aplicável a ext-registry-event)")
    ap.add_argument("--json", action="store_true", help="Saída JSON")
    args = ap.parse_args()
    return cmd_validate(args)


if __name__ == "__main__":
    raise SystemExit(main())
