#!/usr/bin/env python3
"""Gera snapshot operacional derivado (operational-snapshot.v1) — report-only.

Artefato derivado (authority=non_sot_derived_view). NÃO é SoT e NÃO prevalece
sobre references/* nem docs/ARCHITECTURE.md §5.3. Sem telemetria real-time:
snapshot de tempo de validação.

Stdlib-only. Sem rede. Sem rerun de gates P0 bloqueantes. Sem --collect.

Uso:
  python3 scripts/generate-operational-snapshot.py [--output PATH] [--check]
      [--gate-readiness-artifact PATH]

Exit: 0 = Geração/verificação OK (snapshot gerado ou sem drift; determinismo/IO ok).
  NÃO indica saúde operacional PASS/WARN — health/status ficam no payload.
  1 = drift detectado, target ausente em --check, ou falha de checagem.
  2 = erro de I/O/uso/contrato.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "operational-snapshot.v1"
KIND = "derived_operational_snapshot"
AUTHORITY = "non_sot_derived_view"
GENERATOR_NAME = "generate-operational-snapshot.py"
GENERATOR_VERSION = "1"
SOURCE_REPO = "opencode-orchestrator"
DEFAULT_OUTPUT = "/tmp/opencode/operational-snapshot.v1.json"
DETAIL_TAIL_MAX = 800

SOT_REFS = [
    "docs/ARCHITECTURE.md#5.3",
    "references/event-envelope.schema.json",
    "references/event-envelope.v1.example.json",
    "references/eval-corpus.v1.jsonl",
    "references/sovereign-boundary-matrix.v1.json",
    "references/slo-budget-catalog.v1.json",
]

# Project tasks (input versionado curado, report-only). Não é SoT.
PROJECT_TASKS_REL = "docs/status/project-tasks.json"
PROJECT_TASKS_SCHEMA = "project-tasks.v1"
TASK_STATUS_ENUM = {"pendente", "em_andamento", "concluido", "bloqueado"}

# Adapters declarativos (JSON-first, fallback tipado). Ordem estável por id.
ADAPTERS_SPEC: list[dict[str, Any]] = [
    {
        "id": "routing_catalog_sample",
        "kind": "json_stdout",
        "cmd": [
            "python3",
            "scripts/validate-routing-catalog.py",
            "--input",
            "docs/routing-catalog-sample.proposta.json",
            "--json",
        ],
        "declared_inputs": ["docs/routing-catalog-sample.proposta.json"],
        "success_rule": "json_parseable_and_ok_true",
        "exit_2": "parse_error",
    },
    {
        "id": "s3_corpus_report",
        "kind": "json_stdout",
        "cmd": ["python3", "scripts/validate-s3-corpus-report.py", "--json"],
        "declared_inputs": [
            "tests/fixtures/s3-payload-real/corpus-manifest.json",
        ],
        "success_rule": "json_payload_clean_no_mismatches_no_infra_no_error",
        "exit_2": "exec_error_typed",
    },
    {
        "id": "gate_readiness",
        "kind": "adapter_json_local_optional",
        "cmd_template": [
            "python3",
            "scripts/gate-readiness.py",
            "--artifact",
            "<ARTIFACT>",
            "--json",
        ],
        "declared_inputs": [],  # artifact adicionado dinamicamente quando informado
        "success_rule": "verdict_READY_pass_NOT_READY_warn_other_unknown;exit0_not_ready_is_warn",
        "exit_2": "fail_invalid_artifact",
        "exit_3": "unknown_exec_error_lacuna",
    },
]

# Allowlist de campos (defesa em profundidade).
TOP_LEVEL_KEYS = {
    "schema_version",
    "kind",
    "authority",
    "source_repo",
    "source_commit",
    "input_fingerprint",
    "generator",
    "sot_refs",
    "results",
    "drift",
    "health",
    "limitations",
    "tasks",
}
RESULT_KEYS = {
    "id",
    "status",
    "status_basis",
    "reason_code",
    "epistemic",
    "evidence_ref",
    "note",
    "result",
}
EVIDENCE_KEYS = {"type", "locator"}
DRIFT_KEYS = {"detected", "reasons"}
HEALTH_KEYS = {"ok", "summary"}
GENERATOR_KEYS = {"name", "version"}
TASKS_KEYS = {"source", "schema_version", "summary", "items", "status", "note"}
TASKS_SUMMARY_KEYS = {"total", "pendente", "em_andamento", "concluido", "bloqueado"}
TASK_ITEM_KEYS = {
    "id",
    "title",
    "status",
    "owner",
    "scope",
    "acceptance",
    "evidence",
    "blocked_by",
    "notes",
    "updated_at",
    "plan_ref",
}

STATUS_ENUM = {"pass", "fail", "warn", "skip", "unknown"}
STATUS_BASIS_ENUM = {"adapter_json", "exit_code", "text_rule", "ci_step_result", "manual_input"}
REASON_CODE_ENUM = {"not_run", "not_mapped", "parse_error", "not_applicable", "invalid_artifact", "exec_error"}
EPISTEMIC_ENUM = {"factual", "inferido", "lacuna", "premissa"}
EVIDENCE_TYPE_ENUM = {"file", "file_line", "cmd", "ci_step", "artifact", "url", "unknown"}

# Redaction defesa em profundidade (não é filtro de segredo completo; reduz vazamento acidental).
_REDACT_AUTH = re.compile(
    r"(?i)(authorization\s*[:=]\s*)(?:bearer\s+)?([^\s\"',;]+)"
)
_REDACT_KV = re.compile(
    r"(?i)((?:api[_-]?key|token|secret|password)\s*[:=]\s*)([^\s\"',;]+)"
)
_REDACT_BEARER = re.compile(r"(?i)(bearer\s+)([^\s\"',;]+)")
_REDACT_BARE = re.compile(r"(?i)\b(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,})\b")


def _redact(text: str) -> str:
    if not isinstance(text, str):
        return text
    text = _REDACT_AUTH.sub(lambda m: m.group(1) + "[REDACTED]", text)
    text = _REDACT_BEARER.sub(lambda m: m.group(1) + "[REDACTED]", text)
    text = _REDACT_KV.sub(lambda m: m.group(1) + "[REDACTED]", text)
    text = _REDACT_BARE.sub("[REDACTED]", text)
    return text


def _truncate_tail(text: str, limit: int = DETAIL_TAIL_MAX) -> str:
    if not isinstance(text, str):
        return text
    text = _redact(text)
    if len(text) <= limit:
        return text
    return text[-limit:]


def canonical(obj: Any) -> bytes:
    """JSON canônico determinístico: UTF-8, LF, indent=2, sort_keys, newline final."""
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except Exception:
        # Não vazar path absoluto: usar apenas o nome como fallback marcado.
        return path.name


def _safe_locator(rel_path: str | None = None, cmd: list[str] | None = None) -> str | None:
    if rel_path:
        # garantir relativo/portátil
        if rel_path.startswith("/") or "\\" in rel_path or ".." in rel_path.split("/"):
            return Path(rel_path).name
        return rel_path
    if cmd:
        # comando sem stdout/stderr; apenas a forma declarada
        return " ".join(cmd)
    return None


def _evidence(type_: str, locator: str | None = None) -> dict[str, Any]:
    if type_ not in EVIDENCE_TYPE_ENUM:
        type_ = "unknown"
    ev: dict[str, Any] = {"type": type_}
    if locator is not None:
        ev["locator"] = locator
    return ev


def _validate_result_shape(result: dict[str, Any]) -> dict[str, Any]:
    # Allowlist + enums defensivos (nunca incluir campos fora do contrato).
    out: dict[str, Any] = {}
    for k in ("id", "status", "status_basis", "epistemic", "evidence_ref"):
        if k not in result:
            raise ValueError(f"result sem campo obrigatório: {k}")
    if result["status"] not in STATUS_ENUM:
        raise ValueError(f"status inválido: {result['status']}")
    if result["status_basis"] not in STATUS_BASIS_ENUM:
        raise ValueError(f"status_basis inválido: {result['status_basis']}")
    if result["epistemic"] not in EPISTEMIC_ENUM:
        raise ValueError(f"epistemic inválido: {result['epistemic']}")
    ev = result["evidence_ref"]
    if not isinstance(ev, dict) or "type" not in ev:
        raise ValueError("evidence_ref inválido")
    for k in sorted(RESULT_KEYS):
        if k not in result:
            continue
        if k == "evidence_ref":
            ev_out = {ek: ev[ek] for ek in sorted(EVIDENCE_KEYS) if ek in ev}
            if ev_out.get("type") not in EVIDENCE_TYPE_ENUM:
                ev_out["type"] = "unknown"
            out["evidence_ref"] = ev_out
        elif k == "note":
            out["note"] = _truncate_tail(str(result["note"]))
        elif k == "result":
            # result.result deve ser objeto pequeno e allowlisted pelo chamador; manter como dict simples
            val = result["result"]
            if isinstance(val, dict):
                out["result"] = val
            else:
                out["result"] = {"value": _truncate_tail(str(val), 200)}
        elif k == "reason_code":
            if result["reason_code"] not in REASON_CODE_ENUM:
                raise ValueError(f"reason_code inválido: {result['reason_code']}")
            out["reason_code"] = result["reason_code"]
        else:
            out[k] = result[k]
    # garantir ausência de chaves não allowlisted
    extra = set(result.keys()) - RESULT_KEYS
    if extra:
        raise ValueError(f"campos não allowlisted no result: {sorted(extra)}")
    return out


def _run_cmd(cmd: list[str], cwd: Path, timeout_s: int = 60) -> dict[str, Any]:
    """Executa comando local sem shell. Nunca retorna stdout/stderr brutos ao payload."""
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_s,
        )
        return {
            "ok": True,
            "exit_code": proc.returncode,
            "stdout": proc.stdout or "",
            "stderr": proc.stderr or "",
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "ok": False,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "exception": type(exc).__name__,
        }


def _parse_json_stdout(stdout: str) -> tuple[Any | None, str | None]:
    raw = (stdout or "").strip()
    if not raw:
        return None, "empty_stdout"
    try:
        return json.loads(raw), None
    except Exception:
        return None, "json_parse_error"


def _adapter_routing_catalog(root: Path) -> dict[str, Any]:
    spec = ADAPTERS_SPEC[0]
    cmd = list(spec["cmd"])
    run = _run_cmd(cmd, cwd=root)
    evidence = _evidence("cmd", _safe_locator(cmd=cmd))
    base: dict[str, Any] = {
        "id": "routing_catalog_sample",
        "status_basis": "adapter_json",
        "evidence_ref": evidence,
    }
    if not run["ok"]:
        return {
            **base,
            "status": "unknown",
            "reason_code": "exec_error",
            "epistemic": "lacuna",
            "note": f"exec_error:{run.get('exception', 'unknown')}",
        }
    exit_code = int(run["exit_code"])
    payload, perr = _parse_json_stdout(run["stdout"])
    if exit_code == 2 or perr is not None or not isinstance(payload, dict):
        return {
            **base,
            "status": "fail",
            "reason_code": "parse_error",
            "epistemic": "factual",
            "note": "parse_error: saída JSON não parseável ou exit=2",
            "result": {"exit_code": exit_code},
        }
    ok = payload.get("ok") is True
    issues_count = payload.get("issues_count")
    res: dict[str, Any] = {"ok": ok, "exit_code": exit_code}
    if isinstance(issues_count, int):
        res["issues_count"] = issues_count
    if ok:
        return {**base, "status": "pass", "epistemic": "factual", "result": res}
    return {
        **base,
        "status": "fail",
        "reason_code": "not_mapped",
        "epistemic": "factual",
        "note": "validator reportou ok=false",
        "result": res,
    }


def _adapter_s3_corpus_report(root: Path) -> dict[str, Any]:
    spec = ADAPTERS_SPEC[1]
    cmd = list(spec["cmd"])
    run = _run_cmd(cmd, cwd=root)
    evidence = _evidence("cmd", _safe_locator(cmd=cmd))
    base: dict[str, Any] = {
        "id": "s3_corpus_report",
        "status_basis": "adapter_json",
        "evidence_ref": evidence,
    }
    if not run["ok"]:
        return {
            **base,
            "status": "unknown",
            "reason_code": "exec_error",
            "epistemic": "lacuna",
            "note": f"exec_error:{run.get('exception', 'unknown')}",
        }
    exit_code = int(run["exit_code"])
    payload, perr = _parse_json_stdout(run["stdout"])
    if perr is not None or not isinstance(payload, dict):
        # contrato real: script tenta emitir JSON mesmo em erro de manifest; se não parseou, é falha de parse/exec
        return {
            **base,
            "status": "fail",
            "reason_code": "parse_error",
            "epistemic": "factual",
            "note": "parse_error: saída JSON não parseável",
            "result": {"exit_code": exit_code},
        }
    # Erro de infra do próprio script (manifest load falhou): {"ok": False, "report_only": True, "error": ...}
    if payload.get("ok") is False and "summary" not in payload:
        err = _truncate_tail(str(payload.get("error", "manifest_error")), 200)
        return {
            **base,
            "status": "fail",
            "reason_code": "exec_error",
            "epistemic": "factual",
            "note": f"erro_report_only:{err}",
            "result": {"exit_code": exit_code, "report_only": bool(payload.get("report_only"))},
        }
    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    mismatches_total = summary.get("mismatches_total")
    infra_errors = summary.get("infra_errors")
    fps = summary.get("false_positives")
    fns = summary.get("false_negatives")
    clean = (
        isinstance(mismatches_total, int)
        and isinstance(infra_errors, int)
        and mismatches_total == 0
        and infra_errors == 0
    )
    res: dict[str, Any] = {"exit_code": exit_code}
    for k, v in ("mismatches_total", mismatches_total), ("infra_errors", infra_errors), ("false_positives", fps), ("false_negatives", fns):
        if isinstance(v, int):
            res[k] = v
    if clean:
        return {**base, "status": "pass", "epistemic": "factual", "result": res}
    # Mismatches/infra observados: warn (report-only, sinal observável) — não pass.
    return {
        **base,
        "status": "warn",
        "reason_code": "not_mapped",
        "epistemic": "factual",
        "note": "mismatches ou infra_errors observados no corpus report",
        "result": res,
    }


def _adapter_gate_readiness(root: Path, artifact_path: str | None) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "gate_readiness",
        "status_basis": "adapter_json",
        "evidence_ref": _evidence("artifact", _safe_locator(rel_path=artifact_path) if artifact_path else None),
    }
    if not artifact_path:
        return {
            **base,
            "status": "unknown",
            "reason_code": "not_run",
            "epistemic": "lacuna",
            "note": "[LACUNA] gate-readiness não executado: artifact local não informado (--gate-readiness-artifact ausente).",
        }
    artifact = Path(artifact_path)
    if not artifact.is_absolute():
        # resolver relativo ao root, mas manter locator relativo
        artifact_resolved = (root / artifact).resolve()
    else:
        artifact_resolved = artifact
    # locator seguro: se absoluto, não vazar path completo
    locator = _rel(artifact_resolved, root) if not artifact.is_absolute() else artifact_resolved.name
    base["evidence_ref"] = _evidence("artifact", locator)
    if not artifact_resolved.exists():
        return {
            **base,
            "status": "unknown",
            "reason_code": "not_run",
            "epistemic": "lacuna",
            "note": "[LACUNA] gate-readiness não executado: artifact local ausente.",
        }
    # Ler artifact local e executar gate-readiness.py --artifact <local> --json (sem --collect)
    cmd = ["python3", "scripts/gate-readiness.py", "--artifact", str(artifact_resolved), "--json"]
    run = _run_cmd(cmd, cwd=root)
    if not run["ok"]:
        return {
            **base,
            "status": "unknown",
            "reason_code": "exec_error",
            "epistemic": "lacuna",
            "note": f"[LACUNA] exec_error:{run.get('exception', 'unknown')}",
        }
    exit_code = int(run["exit_code"])
    payload, perr = _parse_json_stdout(run["stdout"])
    if exit_code == 2:
        return {
            **base,
            "status": "fail",
            "reason_code": "invalid_artifact",
            "epistemic": "factual",
            "note": "invalid_artifact: gate-readiness retornou exit=2",
            "result": {"exit_code": exit_code},
        }
    if exit_code == 3:
        return {
            **base,
            "status": "unknown",
            "reason_code": "exec_error",
            "epistemic": "lacuna",
            "note": "[LACUNA] gate-readiness retornou exit=3 (coleta/exec indisponível).",
            "result": {"exit_code": exit_code},
        }
    if perr is not None or not isinstance(payload, dict):
        return {
            **base,
            "status": "fail",
            "reason_code": "parse_error",
            "epistemic": "factual",
            "note": "parse_error: saída JSON inválida do gate-readiness",
            "result": {"exit_code": exit_code},
        }
    # Mapear veredito. BUG a evitar: exit 0 NÃO significa READY.
    gates = payload.get("gates") if isinstance(payload.get("gates"), list) else []
    verdicts = [str(g.get("verdict")) for g in gates if isinstance(g, dict) and "verdict" in g]
    # Resumo determinístico (sem dados voláteis)
    res = {"exit_code": exit_code, "gates_total": len(verdicts)}
    if verdicts:
        res["ready"] = sum(1 for v in verdicts if v == "READY")
        res["not_ready"] = sum(1 for v in verdicts if v == "NOT_READY")
        res["other"] = sum(1 for v in verdicts if v not in ("READY", "NOT_READY"))
    # Decisão: READY => pass; NOT_READY => warn; outro/misto => unknown (conservador)
    if verdicts and all(v == "READY" for v in verdicts):
        return {**base, "status": "pass", "epistemic": "factual", "result": res}
    if verdicts and all(v == "NOT_READY" for v in verdicts):
        return {
            **base,
            "status": "warn",
            "epistemic": "factual",
            "note": "gate-readiness: NOT_READY (evidência insuficiente para promoção).",
            "result": res,
        }
    if verdicts:
        # mistura ou veredito desconhecido
        return {
            **base,
            "status": "unknown",
            "reason_code": "not_mapped",
            "epistemic": "lacuna",
            "note": "gate-readiness: veredito misto/desconhecido; mapeamento conservador.",
            "result": res,
        }
    # sem gates no payload
    return {
        **base,
        "status": "unknown",
        "reason_code": "invalid_artifact",
        "epistemic": "lacuna",
        "note": "artifact sem gates; mapeamento inconclusivo.",
        "result": res,
    }


def _tasks_unknown(reason: str, note: str) -> dict[str, Any]:
    return {
        "source": PROJECT_TASKS_REL,
        "schema_version": "unknown",
        "status": "unknown",
        "summary": {"total": 0, "pendente": 0, "em_andamento": 0, "concluido": 0, "bloqueado": 0},
        "items": [],
        "note": _truncate_tail(f"[LACUNA] {note}", 300),
        "_issue": reason,  # internal; stripped before validation
    }


def _sanitize_task_item(raw: Any, idx: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError(f"task[{idx}] não é objeto")
    required = ["id", "title", "status", "owner", "scope", "acceptance", "evidence", "blocked_by", "notes", "updated_at"]
    missing = [k for k in required if k not in raw]
    if missing:
        raise ValueError(f"task[{idx}] campos ausentes: {missing}")
    extra = set(raw.keys()) - TASK_ITEM_KEYS
    if extra:
        raise ValueError(f"task[{idx}] campos não allowlisted: {sorted(extra)}")
    status = raw.get("status")
    if status not in TASK_STATUS_ENUM:
        raise ValueError(f"task[{idx}] status inválido: {status!r}")
    for k in ("id", "title", "status", "owner", "scope", "notes", "updated_at"):
        if not isinstance(raw.get(k), str):
            raise ValueError(f"task[{idx}] campo string inválido: {k}")
    for k in ("id", "title", "owner", "scope", "updated_at"):
        if not str(raw.get(k)).strip():
            raise ValueError(f"task[{idx}] campo string vazio: {k}")
    for k in ("acceptance", "evidence", "blocked_by"):
        v = raw.get(k)
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            raise ValueError(f"task[{idx}] campo lista[string] inválido: {k}")
    if "plan_ref" in raw and not isinstance(raw.get("plan_ref"), str):
        raise ValueError(f"task[{idx}] campo string inválido: plan_ref")
    if status == "bloqueado" and len(raw.get("blocked_by", [])) == 0:
        # contrato: se bloqueado, blocked_by não vazio; tratar como issue tipada.
        raise ValueError(f"task[{idx}] bloqueado sem blocked_by")
    # allowlist + cópia defensiva (redaction leve em strings; sem campos extras)
    out: dict[str, Any] = {}
    for k in ("id", "title", "status", "owner", "scope", "acceptance", "evidence", "blocked_by", "notes", "updated_at"):
        v = raw[k]
        if isinstance(v, str):
            out[k] = _redact(v)
        elif isinstance(v, list):
            out[k] = [_redact(x) for x in v]
        else:
            out[k] = v
    # plan_ref opcional (compat): preserva quando presente
    if "plan_ref" in raw:
        out["plan_ref"] = _redact(raw["plan_ref"])
    return out


def _load_project_tasks(root: Path) -> dict[str, Any]:
    """Carrega project-tasks.json (report-only). Nunca falha silenciosamente."""
    p = (root / PROJECT_TASKS_REL).resolve()
    if not p.exists():
        return _tasks_unknown("tasks_input_missing", f"input ausente: {PROJECT_TASKS_REL}")
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError as exc:
        return _tasks_unknown("tasks_input_unreadable", f"erro I/O ao ler {PROJECT_TASKS_REL}: {type(exc).__name__}")
    try:
        payload = json.loads(raw)
    except Exception as exc:
        return _tasks_unknown("tasks_input_invalid_json", f"JSON inválido em {PROJECT_TASKS_REL}: {type(exc).__name__}")
    if not isinstance(payload, dict):
        return _tasks_unknown("tasks_input_invalid_schema", f"schema inválido em {PROJECT_TASKS_REL}: raiz não é objeto")
    if payload.get("schema_version") != PROJECT_TASKS_SCHEMA:
        return _tasks_unknown(
            "tasks_input_invalid_schema",
            f"schema_version inválido em {PROJECT_TASKS_REL}: {payload.get('schema_version')!r}",
        )
    tasks = payload.get("tasks")
    if not isinstance(tasks, list):
        return _tasks_unknown("tasks_input_invalid_schema", f"campo tasks inválido em {PROJECT_TASKS_REL}: esperado lista")
    try:
        items = [_sanitize_task_item(t, i) for i, t in enumerate(tasks)]
    except ValueError as exc:
        return _tasks_unknown("tasks_input_invalid_schema", str(exc))
    # ordenação determinística por id
    items.sort(key=lambda x: str(x.get("id", "")))
    summary = {k: 0 for k in ("total", "pendente", "em_andamento", "concluido", "bloqueado")}
    summary["total"] = len(items)
    for it in items:
        st = it.get("status")
        if st in summary:
            summary[st] += 1
    return {
        "source": PROJECT_TASKS_REL,
        "schema_version": PROJECT_TASKS_SCHEMA,
        "status": "ok",
        "summary": summary,
        "items": items,
    }


def _validate_tasks_block(tasks: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(tasks, dict):
        raise ValueError("tasks inválido")
    extra = set(tasks.keys()) - TASKS_KEYS
    if extra:
        raise ValueError(f"campos não allowlisted em tasks: {sorted(extra)}")
    for k in ("source", "schema_version", "summary", "items", "status"):
        if k not in tasks:
            raise ValueError(f"tasks sem campo obrigatório: {k}")
    if tasks["status"] not in {"ok", "unknown"}:
        raise ValueError(f"tasks.status inválido: {tasks['status']!r}")
    summary = tasks["summary"]
    if not isinstance(summary, dict) or set(summary.keys()) - TASKS_SUMMARY_KEYS:
        raise ValueError("tasks.summary inválido")
    for k in TASKS_SUMMARY_KEYS:
        if k not in summary or not isinstance(summary[k], int) or summary[k] < 0:
            raise ValueError(f"tasks.summary.{k} inválido")
    items = tasks["items"]
    if not isinstance(items, list):
        raise ValueError("tasks.items inválido")
    norm_items: list[dict[str, Any]] = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            raise ValueError(f"tasks.items[{i}] inválido")
        extra_i = set(it.keys()) - TASK_ITEM_KEYS
        if extra_i:
            raise ValueError(f"tasks.items[{i}] campos não allowlisted: {sorted(extra_i)}")
        norm_items.append({k: it[k] for k in TASK_ITEM_KEYS if k in it})
    out = {
        "source": str(tasks["source"]),
        "schema_version": str(tasks["schema_version"]),
        "status": tasks["status"],
        "summary": {k: int(summary[k]) for k in ("total", "pendente", "em_andamento", "concluido", "bloqueado")},
        "items": norm_items,
    }
    if "note" in tasks and tasks["note"] is not None:
        out["note"] = _truncate_tail(str(tasks["note"]), 300)
    return out


def _collect_declared_inputs(root: Path, artifact_arg: str | None) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    seen: set[str] = set()

    def add_rel(rel: str) -> None:
        if rel in seen:
            return
        seen.add(rel)
        p = (root / rel).resolve()
        if not p.exists() or not p.is_file():
            items.append({"path_rel": rel, "sha256_bytes": "MISSING"})
            return
        # garantir que está dentro do root (portabilidade)
        try:
            rel_norm = p.relative_to(root.resolve()).as_posix()
        except Exception:
            rel_norm = rel
        items.append({"path_rel": rel_norm, "sha256_bytes": sha256_file(p)})

    for spec in ADAPTERS_SPEC:
        for rel in spec.get("declared_inputs", []):
            if isinstance(rel, str):
                add_rel(rel)
    # Input curado de acompanhamento (report-only); sempre declarado para fingerprint estável.
    add_rel(PROJECT_TASKS_REL)
    if artifact_arg:
        # incluir artifact local como input declarado (se relativo ao root) - sem vazar absoluto
        art = Path(artifact_arg)
        if not art.is_absolute():
            add_rel(art.as_posix())
        else:
            # path absoluto: não incluir no fingerprint como path absoluto; usar nome + hash se existir
            p = art.resolve()
            key = f"__abs__/{p.name}"
            if key not in seen:
                seen.add(key)
                if p.exists() and p.is_file():
                    items.append({"path_rel": key, "sha256_bytes": sha256_file(p)})
                else:
                    items.append({"path_rel": key, "sha256_bytes": "MISSING"})
    items.sort(key=lambda x: x["path_rel"])
    return items


def _adapters_spec_hash() -> str:
    # Hash do spec declarativo estável (sem campos dinâmicos).
    return sha256_bytes(canonical(ADAPTERS_SPEC))


def compute_input_fingerprint(root: Path, artifact_arg: str | None) -> str:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "generator_version": GENERATOR_VERSION,
        "adapters_spec_hash": _adapters_spec_hash(),
        "inputs": _collect_declared_inputs(root, artifact_arg),
    }
    return sha256_bytes(canonical(payload))


def build_state(root: Path, artifact_arg: str | None) -> dict[str, Any]:
    results = [
        _validate_result_shape(_adapter_routing_catalog(root)),
        _validate_result_shape(_adapter_s3_corpus_report(root)),
        _validate_result_shape(_adapter_gate_readiness(root, artifact_arg)),
    ]
    # ordenar por id (contrato)
    results.sort(key=lambda r: r["id"])

    tasks_raw = _load_project_tasks(root)
    tasks_issue = tasks_raw.pop("_issue", None)
    tasks = _validate_tasks_block(tasks_raw)

    status_counts: dict[str, int] = {k: 0 for k in sorted(STATUS_ENUM)}
    for r in results:
        status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
    has_fail = status_counts.get("fail", 0) > 0
    has_warn = status_counts.get("warn", 0) > 0
    has_unknown = status_counts.get("unknown", 0) > 0
    # Problema tipado no input de tasks (report-only) reflete health/drift sem inventar tarefas.
    tasks_problem = tasks.get("status") != "ok"
    if tasks_problem:
        has_unknown = True
    ok = not (has_fail or has_warn or has_unknown)
    if ok:
        summary = "all_pass"
    elif has_fail:
        summary = "has_fail"
    elif has_warn:
        summary = "has_warn"
    else:
        summary = "has_unknown"

    drift_reasons: list[str] = []
    if tasks_issue:
        drift_reasons.append(str(tasks_issue))

    limitations = [
        "non_sot_derived_view: não substitui SoTs (references/*, docs/ARCHITECTURE.md §5.3).",
        "validation-time snapshot: sem telemetria real-time.",
        "sem rerun de gates P0 bloqueantes; sem gate-readiness --collect; sem rede.",
        "gate_readiness usa artifact local apenas quando --gate-readiness-artifact é informado; caso contrário unknown/lacuna.",
        "adapters JSON-first com fallback tipado; exit 0 não implica pass.",
        "project-tasks é input versionado curado (report-only); não é SoT nem telemetria em tempo real.",
    ]
    if tasks_problem:
        limitations.append(
            f"[LACUNA] project-tasks indisponível/inválido ({tasks_issue or 'unknown'}): bloco tasks sem inventário confiável."
        )

    state: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "kind": KIND,
        "authority": AUTHORITY,
        "source_repo": SOURCE_REPO,
        # source_commit omitido quando desconhecido (determinismo)
        "input_fingerprint": compute_input_fingerprint(root, artifact_arg),
        "generator": {"name": GENERATOR_NAME, "version": GENERATOR_VERSION},
        "sot_refs": list(SOT_REFS),
        "results": results,
        "drift": {"detected": bool(drift_reasons), "reasons": sorted(set(drift_reasons))},
        "health": {"ok": ok, "summary": summary},
        "limitations": limitations,
        "tasks": tasks,
    }
    return _validate_top_level(state)


def _validate_top_level(state: dict[str, Any]) -> dict[str, Any]:
    extra = set(state.keys()) - TOP_LEVEL_KEYS
    if extra:
        raise ValueError(f"campos não allowlisted no top-level: {sorted(extra)}")
    # validar subestruturas mínimas
    gen = state["generator"]
    if not isinstance(gen, dict) or set(gen.keys()) - GENERATOR_KEYS:
        raise ValueError("generator inválido")
    drift = state["drift"]
    if not isinstance(drift, dict) or set(drift.keys()) - DRIFT_KEYS:
        raise ValueError("drift inválido")
    health = state["health"]
    if not isinstance(health, dict) or set(health.keys()) - HEALTH_KEYS:
        raise ValueError("health inválido")
    if not isinstance(state.get("sot_refs"), list):
        raise ValueError("sot_refs inválido")
    if not isinstance(state.get("results"), list):
        raise ValueError("results inválido")
    if not isinstance(state.get("limitations"), list):
        raise ValueError("limitations inválido")
    return state


def _build_with_drift(state: dict[str, Any], detected: bool, reasons: list[str]) -> dict[str, Any]:
    new_state = dict(state)
    new_state["drift"] = {"detected": bool(detected), "reasons": sorted(set(reasons))}
    return _validate_top_level(new_state)


def cmd_generate(output: Path, artifact_arg: str | None, check: bool) -> int:
    root = _repo_root()
    state = build_state(root, artifact_arg)
    target_bytes = canonical(state)

    if check:
        # NO-WRITE: não criar arquivo nem dir pai.
        try:
            existing = output.read_bytes()
        except FileNotFoundError:
            drift_state = _build_with_drift(state, True, ["target_missing"])
            # imprime relatório canônico no stdout (sem escrever arquivo)
            sys.stdout.write(canonical(drift_state).decode("utf-8"))
            print(f"[DRIFT] target ausente: {output}", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"erro I/O ao ler target para --check: {exc}", file=sys.stderr)
            return 2
        if existing == target_bytes:
            sys.stdout.write(target_bytes.decode("utf-8"))
            print(f"[OK] snapshot sem drift: {output}", file=sys.stderr)
            return 0
        drift_state = _build_with_drift(state, True, ["content_mismatch"])
        sys.stdout.write(canonical(drift_state).decode("utf-8"))
        print(f"[DRIFT] snapshot divergente: {output}", file=sys.stderr)
        return 1

    # Modo escrita
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(target_bytes)
    except OSError as exc:
        print(f"erro I/O ao escrever snapshot: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(target_bytes.decode("utf-8"))
    print(f"[OK] snapshot gerado: {output}", file=sys.stderr)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Gera snapshot operacional derivado (operational-snapshot.v1). "
            "Non-SoT/derived. Sem rede. Sem rerun de gates P0. Sem --collect. "
            "Exit 0 = Geração/verificação OK (sem drift; IO/determinismo ok), NÃO indica saúde operacional PASS/WARN; "
            "health/status estão no payload."
        )
    )
    ap.add_argument(
        "--output",
        default=DEFAULT_OUTPUT,
        help=f"Caminho do snapshot (default: {DEFAULT_OUTPUT})",
    )
    ap.add_argument(
        "--check",
        action="store_true",
        help="NO-WRITE: compara bytes canônicos; exit 1 em drift/missing, exit 2 em erro I/O/uso (exit 0 não significa health pass).",
    )
    ap.add_argument(
        "--gate-readiness-artifact",
        default=None,
        help="Artifact local JSON para gate-readiness (opcional; sem --collect/rede).",
    )
    args = ap.parse_args()

    output = Path(args.output)
    try:
        return cmd_generate(output, args.gate_readiness_artifact, args.check)
    except ValueError as exc:
        print(f"erro de contrato/schema: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"erro I/O: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
