#!/usr/bin/env python3
"""Enforcement local (Degrau B) para gates de envio externo.

Subcomandos:
  preflight   Valida artefato de preflight (connected:true + freshness).
  hash        Valida SHA-256 do pacote contra hash aprovado (match exato).
  approval    Valida registro de aprovação Gate Humano 1 vinculante (RC-B).
  plan-gate   Valida transição plano-aprovado->execução (RC-C).
  fingerprint Valida anti-duplicata por fingerprint pre/post (RC-B suporte).
  bundle      Valida bundle mínimo de evidência (RC-D suporte).
  retry-guard Valida anti-retry cego após submit (RC-A).

Saída: JSON em stdout. Exit 0=pass, 2=blocked/falha fechada. Nunca navega.
Telemetria: append JSONL por invocação (default .opencode/audit/external-gate-events.jsonl).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HEX64_RE = re.compile(r"^[a-fA-F0-9]{64}$")
ISO8601_HINT = "ISO8601 (ex.: 2026-12-11T22:00:00Z)"
DEFAULT_TELEMETRY_LOG = ".opencode/audit/external-gate-events.jsonl"


def _emit(payload: dict[str, Any], exit_code: int) -> int:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    return exit_code


def _parse_iso8601(value: str) -> datetime:
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        # Naive timestamp é ambíguo; tratar como UTC para determinismo explícito.
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _safe_argv(argv: list[str]) -> list[str]:
    # Mantém paths/hashes/flags; não há segredos esperados. Remove nada por padrão.
    return list(argv)


def _telemetry_path(args: argparse.Namespace) -> Path:
    raw = getattr(args, "telemetry_log", None) or DEFAULT_TELEMETRY_LOG
    return Path(raw)


def _append_telemetry(event: dict[str, Any], log_path: Path) -> str | None:
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
        return None
    except Exception as e:
        return f"{e.__class__.__name__}: {e}"


def _finalize(payload: dict[str, Any], exit_code: int, args: argparse.Namespace,
              *, gate: str, reason: str, status: str, argv: list[str]) -> int:
    log_path = _telemetry_path(args)
    payload["telemetry_log"] = str(log_path)
    event = {
        "ts": _iso_utc(_now_utc()),
        "gate": gate,
        "status": status,
        "reason": reason,
        "exit_code": exit_code,
        "argv": _safe_argv(argv),
        "cwd": os.getcwd(),
        "pid": os.getpid(),
    }
    err = _append_telemetry(event, log_path)
    if err:
        # Fail-open de telemetria apenas; decisão do gate permanece.
        payload["telemetry_error"] = err
    return _emit(payload, exit_code)


def _load_json_object(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not path.exists() or not path.is_file():
        return None, "ausente"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return None, f"json_invalido:{e.__class__.__name__}"
    if not isinstance(data, dict):
        return None, "raiz_nao_objeto"
    return data, None


# -------------------------
# preflight (RC-A suporte)
# -------------------------

def _blocked_preflight(reason: str, *, artifact_path: str, connected: Any = None,
                       captured_at: Any = None, age_seconds: Any = None,
                       max_age_seconds: int, next_step: str) -> dict[str, Any]:
    return {
        "ok": False,
        "gate": "preflight",
        "status": "blocked",
        "reason": reason,
        "artifact_path": artifact_path,
        "connected": connected,
        "captured_at": captured_at,
        "age_seconds": age_seconds,
        "max_age_seconds": max_age_seconds,
        "nextStep": next_step,
    }


def cmd_preflight(args: argparse.Namespace, argv: list[str]) -> int:
    artifact = Path(args.artifact)
    artifact_path = str(artifact)
    max_age = int(args.max_age_seconds)
    gate = "preflight"
    if max_age < 0:
        payload = _blocked_preflight(
            "max_age_seconds inválido: deve ser >= 0",
            artifact_path=artifact_path,
            max_age_seconds=max_age,
            next_step="Informar --max-age-seconds >= 0.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    if not artifact.exists():
        payload = _blocked_preflight(
            "artefato de preflight ausente",
            artifact_path=artifact_path,
            max_age_seconds=max_age,
            next_step="Gerar artefato de preflight recente (connected:true) antes do envio.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    try:
        data = json.loads(artifact.read_text(encoding="utf-8"))
    except Exception as e:
        payload = _blocked_preflight(
            f"artefato de preflight inválido (JSON ilegível): {e.__class__.__name__}",
            artifact_path=artifact_path,
            max_age_seconds=max_age,
            next_step="Regerar o artefato como JSON válido com campos connected e captured_at.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    if not isinstance(data, dict):
        payload = _blocked_preflight(
            "artefato de preflight inválido: raiz deve ser objeto JSON",
            artifact_path=artifact_path,
            max_age_seconds=max_age,
            next_step="Regerar o artefato como objeto JSON com connected/captured_at.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    connected = data.get("connected")
    captured_at_raw = data.get("captured_at")
    pairing_state = data.get("pairingState")

    if connected is not True:
        payload = _blocked_preflight(
            "preflight bloqueado: connected deve ser true",
            artifact_path=artifact_path,
            connected=connected,
            captured_at=captured_at_raw,
            max_age_seconds=max_age,
            next_step="Executar preflight real e só prosseguir quando connected==true.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    # Conservador: se pairingState presente, exigir estado conectado.
    if pairing_state is not None:
        ok_pairing = False
        if isinstance(pairing_state, str):
            ok_pairing = pairing_state.strip().lower() == "connected"
        elif isinstance(pairing_state, bool):
            ok_pairing = pairing_state is True
        if not ok_pairing:
            payload = _blocked_preflight(
                "preflight bloqueado: pairingState presente mas não conectado",
                artifact_path=artifact_path,
                connected=connected,
                captured_at=captured_at_raw,
                max_age_seconds=max_age,
                next_step="Refazer preflight até pairingState indicar connected.",
            )
            return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    if not isinstance(captured_at_raw, str) or not captured_at_raw.strip():
        payload = _blocked_preflight(
            "preflight bloqueado: captured_at ausente ou inválido",
            artifact_path=artifact_path,
            connected=connected,
            captured_at=captured_at_raw,
            max_age_seconds=max_age,
            next_step="Regerar artefato com captured_at ISO8601 recente.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    try:
        captured_at = _parse_iso8601(captured_at_raw)
    except Exception:
        payload = _blocked_preflight(
            "preflight bloqueado: captured_at não é ISO8601 válido",
            artifact_path=artifact_path,
            connected=connected,
            captured_at=captured_at_raw,
            max_age_seconds=max_age,
            next_step=f"Regerar artefato com captured_at {ISO8601_HINT}.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    try:
        now = _parse_iso8601(args.now) if args.now else _now_utc()
    except Exception:
        payload = _blocked_preflight(
            "parâmetro --now inválido (ISO8601 esperado)",
            artifact_path=artifact_path,
            connected=connected,
            captured_at=captured_at_raw,
            max_age_seconds=max_age,
            next_step="Informar --now em ISO8601 ou omitir para usar hora atual.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    age_seconds = int((now - captured_at).total_seconds())
    if age_seconds < 0:
        payload = _blocked_preflight(
            "preflight bloqueado: captured_at está no futuro (clock skew)",
            artifact_path=artifact_path,
            connected=connected,
            captured_at=captured_at_raw,
            age_seconds=age_seconds,
            max_age_seconds=max_age,
            next_step="Verificar relógio/artefato; regerar preflight com timestamp correto.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)
    if age_seconds > max_age:
        payload = _blocked_preflight(
            f"preflight bloqueado: artefato stale (age_seconds={age_seconds} > max_age_seconds={max_age})",
            artifact_path=artifact_path,
            connected=connected,
            captured_at=captured_at_raw,
            age_seconds=age_seconds,
            max_age_seconds=max_age,
            next_step="Reexecutar preflight; artefato deve ser recente e connected:true.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    payload = {
        "ok": True,
        "gate": "preflight",
        "status": "pass",
        "reason": "preflight válido: connected:true e artefato dentro da janela de freshness",
        "artifact_path": artifact_path,
        "connected": True,
        "captured_at": captured_at_raw,
        "age_seconds": age_seconds,
        "max_age_seconds": max_age,
    }
    return _finalize(payload, 0, args, gate=gate, reason=payload["reason"], status="pass", argv=argv)


# -------------------------
# hash (RC-B suporte)
# -------------------------

def _blocked_hash(reason: str, *, package_path: str, approved_sha256: Any = None,
                  computed_sha256: Any = None, approval_record: Any = None,
                  next_step: str) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ok": False,
        "gate": "hash",
        "status": "blocked",
        "reason": reason,
        "package_path": package_path,
        "approved_sha256": approved_sha256,
        "computed_sha256": computed_sha256,
        "match": False,
        "nextStep": next_step,
    }
    if approval_record is not None:
        payload["approval_record"] = approval_record
    return payload


def cmd_hash(args: argparse.Namespace, argv: list[str]) -> int:
    package = Path(args.package)
    package_path = str(package)
    approved_raw = args.approved_sha256
    approval_record = str(args.approval_record) if args.approval_record else None
    gate = "hash"

    if not isinstance(approved_raw, str) or not HEX64_RE.fullmatch(approved_raw.strip()):
        payload = _blocked_hash(
            "hash aprovado inválido: esperado sha256 hex de 64 caracteres",
            package_path=package_path,
            approved_sha256=approved_raw,
            computed_sha256=None,
            approval_record=approval_record,
            next_step="Fornecer --approved-sha256 com 64 chars hex (sha256 do pacote aprovado).",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)
    approved = approved_raw.strip().lower()

    if not package.exists() or not package.is_file():
        payload = _blocked_hash(
            "pacote ausente ou não é arquivo",
            package_path=package_path,
            approved_sha256=approved,
            computed_sha256=None,
            approval_record=approval_record,
            next_step="Confirmar o caminho do pacote exato aprovado para envio.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    computed = _sha256_file(package)

    if computed != approved:
        payload = _blocked_hash(
            "hash mismatch: pacote não corresponde ao hash aprovado (falha fechada)",
            package_path=package_path,
            approved_sha256=approved,
            computed_sha256=computed,
            approval_record=approval_record,
            next_step="Regerar pacote e obter nova aprovação/hashes, ou usar o pacote aprovado exato.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=payload["reason"], status="blocked", argv=argv)

    payload: dict[str, Any] = {
        "ok": True,
        "gate": "hash",
        "status": "pass",
        "reason": "hash match exato: pacote corresponde ao aprovado",
        "package_path": package_path,
        "approved_sha256": approved,
        "computed_sha256": computed,
        "match": True,
    }
    if approval_record is not None:
        payload["approval_record"] = approval_record
    return _finalize(payload, 0, args, gate=gate, reason=payload["reason"], status="pass", argv=argv)


# -------------------------
# approval (RC-B Gate Humano 1 vinculante)
# -------------------------

def _blocked_approval(reason: str, *, package_path: str, approval_record_path: str,
                      approved_sha256: Any = None, computed_sha256: Any = None,
                      match: bool = False, approved_by: Any = None,
                      ext_id: Any = None, target: Any = None,
                      next_step: str) -> dict[str, Any]:
    return {
        "ok": False,
        "gate": "approval",
        "status": "blocked",
        "reason": reason,
        "package_path": package_path,
        "approved_sha256": approved_sha256,
        "computed_sha256": computed_sha256,
        "match": match,
        "approval_record_path": approval_record_path,
        "approved_by": approved_by,
        "ext_id": ext_id,
        "target": target,
        "nextStep": next_step,
    }


def cmd_approval(args: argparse.Namespace, argv: list[str]) -> int:
    gate = "approval"
    package = Path(args.package)
    record_path = Path(args.approval_record)
    package_path = str(package)
    approval_record_path = str(record_path)
    expected_ext_id = args.expected_ext_id
    expected_target = args.expected_target

    rec, rec_err = _load_json_object(record_path)
    if rec is None:
        reason = "registro de aprovação ausente" if rec_err == "ausente" else f"registro de aprovação inválido ({rec_err})"
        payload = _blocked_approval(
            reason,
            package_path=package_path,
            approval_record_path=approval_record_path,
            next_step="Fornecer registro JSON válido de aprovação (Gate Humano 1) com campos obrigatórios.",
        )
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    schema_version = rec.get("schema_version")
    decision = rec.get("decision")
    approved_by = rec.get("approved_by")
    approved_at_raw = rec.get("approved_at")
    approved_sha256_raw = rec.get("approved_sha256")
    ext_id = rec.get("ext_id")
    target = rec.get("target")

    # Validações de campos do registro
    if not _is_non_empty_str(schema_version):
        reason = "registro de aprovação inválido: schema_version ausente ou vazio"
        payload = _blocked_approval(reason, package_path=package_path, approval_record_path=approval_record_path,
                                    approved_sha256=approved_sha256_raw, approved_by=approved_by, ext_id=ext_id, target=target,
                                    next_step="Preencher schema_version no registro de aprovação.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if decision != "approved":
        reason = f"registro de aprovação bloqueado: decision deve ser 'approved' (recebido={decision!r})"
        payload = _blocked_approval(reason, package_path=package_path, approval_record_path=approval_record_path,
                                    approved_sha256=approved_sha256_raw, approved_by=approved_by, ext_id=ext_id, target=target,
                                    next_step="Obter aprovação humana explícita (decision='approved') antes do envio.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if not _is_non_empty_str(approved_by):
        reason = "registro de aprovação inválido: approved_by ausente ou vazio"
        payload = _blocked_approval(reason, package_path=package_path, approval_record_path=approval_record_path,
                                    approved_sha256=approved_sha256_raw, approved_by=approved_by, ext_id=ext_id, target=target,
                                    next_step="Preencher approved_by com identificador do aprovador humano.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if not _is_non_empty_str(approved_at_raw):
        reason = "registro de aprovação inválido: approved_at ausente ou inválido"
        payload = _blocked_approval(reason, package_path=package_path, approval_record_path=approval_record_path,
                                    approved_sha256=approved_sha256_raw, approved_by=approved_by, ext_id=ext_id, target=target,
                                    next_step=f"Preencher approved_at com timestamp {ISO8601_HINT}.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    try:
        _parse_iso8601(approved_at_raw)
    except Exception:
        reason = "registro de aprovação inválido: approved_at não é ISO8601 válido"
        payload = _blocked_approval(reason, package_path=package_path, approval_record_path=approval_record_path,
                                    approved_sha256=approved_sha256_raw, approved_by=approved_by, ext_id=ext_id, target=target,
                                    next_step=f"Corrigir approved_at para {ISO8601_HINT}.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    if not isinstance(approved_sha256_raw, str) or not HEX64_RE.fullmatch(approved_sha256_raw.strip()):
        reason = "registro de aprovação inválido: approved_sha256 ausente ou formato inválido (sha256 hex64)"
        payload = _blocked_approval(reason, package_path=package_path, approval_record_path=approval_record_path,
                                    approved_sha256=approved_sha256_raw, approved_by=approved_by, ext_id=ext_id, target=target,
                                    next_step="Preencher approved_sha256 com sha256 hex de 64 chars do pacote aprovado.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    approved_sha256 = approved_sha256_raw.strip().lower()

    # expected ext_id/target
    if expected_ext_id is not None:
        if not _is_non_empty_str(ext_id) or ext_id.strip() != str(expected_ext_id).strip():
            reason = "registro de aprovação bloqueado: ext_id divergente do esperado"
            payload = _blocked_approval(reason, package_path=package_path, approval_record_path=approval_record_path,
                                        approved_sha256=approved_sha256, approved_by=approved_by, ext_id=ext_id, target=target,
                                        next_step="Usar registro de aprovação correspondente ao ext_id esperado.")
            return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if expected_target is not None:
        if not _is_non_empty_str(target) or target.strip() != str(expected_target).strip():
            reason = "registro de aprovação bloqueado: target divergente do esperado"
            payload = _blocked_approval(reason, package_path=package_path, approval_record_path=approval_record_path,
                                        approved_sha256=approved_sha256, approved_by=approved_by, ext_id=ext_id, target=target,
                                        next_step="Usar registro de aprovação correspondente ao target esperado.")
            return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    # package hash
    if not package.exists() or not package.is_file():
        reason = "pacote ausente ou não é arquivo (não é possível validar hash aprovado)"
        payload = _blocked_approval(reason, package_path=package_path, approval_record_path=approval_record_path,
                                    approved_sha256=approved_sha256, computed_sha256=None, match=False,
                                    approved_by=approved_by, ext_id=ext_id, target=target,
                                    next_step="Confirmar caminho do pacote exato aprovado para envio.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    computed_sha256 = _sha256_file(package)
    if computed_sha256 != approved_sha256:
        reason = "hash mismatch: pacote não corresponde ao approved_sha256 do registro (falha fechada)"
        payload = _blocked_approval(reason, package_path=package_path, approval_record_path=approval_record_path,
                                    approved_sha256=approved_sha256, computed_sha256=computed_sha256, match=False,
                                    approved_by=approved_by, ext_id=ext_id, target=target,
                                    next_step="Regerar pacote e obter nova aprovação, ou usar o pacote aprovado exato.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    payload = {
        "ok": True,
        "gate": "approval",
        "status": "pass",
        "reason": "aprovação válida: registro aprovado e hash do pacote confere",
        "package_path": package_path,
        "approved_sha256": approved_sha256,
        "computed_sha256": computed_sha256,
        "match": True,
        "approval_record_path": approval_record_path,
        "approved_by": approved_by,
        "ext_id": ext_id,
        "target": target,
    }
    return _finalize(payload, 0, args, gate=gate, reason=payload["reason"], status="pass", argv=argv)


# -------------------------
# plan-gate (RC-C)
# -------------------------

def _blocked_plan_gate(reason: str, *, record_path: str, plan_id: Any = None,
                       approved_by: Any = None, scope: Any = None,
                       next_step: str) -> dict[str, Any]:
    return {
        "ok": False,
        "gate": "plan_gate",
        "status": "blocked",
        "reason": reason,
        "record_path": record_path,
        "plan_id": plan_id,
        "approved_by": approved_by,
        "scope": scope,
        "nextStep": next_step,
    }


def cmd_plan_gate(args: argparse.Namespace, argv: list[str]) -> int:
    gate = "plan_gate"
    record_path = Path(args.record)
    record_path_s = str(record_path)
    required_scope = args.required_scope
    max_age = args.max_age_seconds

    rec, rec_err = _load_json_object(record_path)
    if rec is None:
        reason = "registro de plano ausente" if rec_err == "ausente" else f"registro de plano inválido ({rec_err})"
        payload = _blocked_plan_gate(reason, record_path=record_path_s,
                                     next_step="Fornecer registro JSON válido de aprovação de plano.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    schema_version = rec.get("schema_version")
    decision = rec.get("decision")
    approved_by = rec.get("approved_by")
    approved_at_raw = rec.get("approved_at")
    plan_id = rec.get("plan_id")
    scope = rec.get("scope")

    if not _is_non_empty_str(schema_version):
        reason = "registro de plano inválido: schema_version ausente ou vazio"
        payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                     next_step="Preencher schema_version no registro de plano.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if decision != "approved":
        reason = f"transição bloqueada: decision deve ser 'approved' (recebido={decision!r})"
        payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                     next_step="Obter aprovação explícita do plano (decision='approved') antes da execução.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if not _is_non_empty_str(approved_by):
        reason = "registro de plano inválido: approved_by ausente ou vazio"
        payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                     next_step="Preencher approved_by no registro de aprovação do plano.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if not _is_non_empty_str(approved_at_raw):
        reason = "registro de plano inválido: approved_at ausente ou inválido"
        payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                     next_step=f"Preencher approved_at com timestamp {ISO8601_HINT}.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    try:
        approved_at = _parse_iso8601(approved_at_raw)
    except Exception:
        reason = "registro de plano inválido: approved_at não é ISO8601 válido"
        payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                     next_step=f"Corrigir approved_at para {ISO8601_HINT}.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if not _is_non_empty_str(plan_id):
        reason = "registro de plano inválido: plan_id ausente ou vazio"
        payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                     next_step="Preencher plan_id no registro de aprovação do plano.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if not _is_non_empty_str(scope):
        reason = "registro de plano inválido: scope ausente ou vazio"
        payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                     next_step="Preencher scope no registro de aprovação do plano.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    if required_scope is not None and str(scope).strip() != str(required_scope).strip():
        reason = "transição bloqueada: scope do registro diverge do scope requerido"
        payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                     next_step="Usar registro de aprovação correspondente ao scope requerido.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    age_seconds = None
    if max_age is not None:
        if int(max_age) < 0:
            reason = "max_age_seconds inválido: deve ser >= 0"
            payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                         next_step="Informar --max-age-seconds >= 0 ou omitir.")
            return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
        try:
            now = _parse_iso8601(args.now) if args.now else _now_utc()
        except Exception:
            reason = "parâmetro --now inválido (ISO8601 esperado)"
            payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                         next_step="Informar --now em ISO8601 ou omitir para usar hora atual.")
            return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
        age_seconds = int((now - approved_at).total_seconds())
        if age_seconds < 0:
            reason = "transição bloqueada: approved_at está no futuro (clock skew)"
            payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                         next_step="Verificar relógio/registro; corrigir approved_at.")
            return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
        if age_seconds > int(max_age):
            reason = f"transição bloqueada: aprovação de plano stale (age_seconds={age_seconds} > max_age_seconds={int(max_age)})"
            payload = _blocked_plan_gate(reason, record_path=record_path_s, plan_id=plan_id, approved_by=approved_by, scope=scope,
                                         next_step="Revalidar/aprovar o plano novamente antes da execução.")
            return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    payload: dict[str, Any] = {
        "ok": True,
        "gate": "plan_gate",
        "status": "pass",
        "reason": "transição permitida: plano aprovado válido para execução",
        "record_path": record_path_s,
        "plan_id": plan_id,
        "approved_by": approved_by,
        "scope": scope,
    }
    if age_seconds is not None:
        payload["age_seconds"] = age_seconds
        payload["max_age_seconds"] = int(max_age)
    return _finalize(payload, 0, args, gate=gate, reason=payload["reason"], status="pass", argv=argv)


# -------------------------
# fingerprint (RC-B suporte anti-duplicata)
# -------------------------

def _blocked_fingerprint(reason: str, *, pre_path: str, post_path: str,
                         package_sha256: Any = None, fingerprint: Any = None,
                         match_count: Any = None, next_step: str) -> dict[str, Any]:
    return {
        "ok": False,
        "gate": "fingerprint",
        "status": "blocked",
        "reason": reason,
        "pre_path": pre_path,
        "post_path": post_path,
        "package_sha256": package_sha256,
        "fingerprint": fingerprint,
        "match_count": match_count,
        "nextStep": next_step,
    }


def cmd_fingerprint(args: argparse.Namespace, argv: list[str]) -> int:
    gate = "fingerprint"
    pre_path = Path(args.pre)
    post_path = Path(args.post)
    pre_s, post_s = str(pre_path), str(post_path)

    pre, pre_err = _load_json_object(pre_path)
    if pre is None:
        reason = "pre ausente" if pre_err == "ausente" else f"pre inválido ({pre_err})"
        payload = _blocked_fingerprint(reason, pre_path=pre_s, post_path=post_s,
                                       next_step="Fornecer JSON de preflight/pre-send válido com package_sha256 e fingerprint.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    post, post_err = _load_json_object(post_path)
    if post is None:
        reason = "post ausente" if post_err == "ausente" else f"post inválido ({post_err})"
        payload = _blocked_fingerprint(reason, pre_path=pre_s, post_path=post_s,
                                       next_step="Fornecer JSON de pós-send válido com user_messages.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    package_sha256 = pre.get("package_sha256")
    fingerprint = pre.get("fingerprint")
    if not isinstance(package_sha256, str) or not HEX64_RE.fullmatch(package_sha256.strip()):
        reason = "pre inválido: package_sha256 ausente ou formato inválido"
        payload = _blocked_fingerprint(reason, pre_path=pre_s, post_path=post_s,
                                       package_sha256=package_sha256, fingerprint=fingerprint,
                                       next_step="Preencher pre.package_sha256 com sha256 hex64.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if not _is_non_empty_str(fingerprint):
        reason = "pre inválido: fingerprint ausente ou vazio"
        payload = _blocked_fingerprint(reason, pre_path=pre_s, post_path=post_s,
                                       package_sha256=package_sha256, fingerprint=fingerprint,
                                       next_step="Preencher pre.fingerprint com o fingerprint esperado da mensagem enviada.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    user_messages = post.get("user_messages")
    if not isinstance(user_messages, list):
        reason = "post inválido: user_messages deve ser lista"
        payload = _blocked_fingerprint(reason, pre_path=pre_s, post_path=post_s,
                                       package_sha256=package_sha256, fingerprint=fingerprint,
                                       next_step="Fornecer post.user_messages como lista de mensagens do usuário observadas.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    expected_fp = str(fingerprint).strip()
    match_count = 0
    for msg in user_messages:
        if not isinstance(msg, dict):
            continue
        msg_fp = msg.get("fingerprint")
        msg_sha = msg.get("sha256")
        if isinstance(msg_fp, str) and msg_fp.strip() == expected_fp:
            match_count += 1
            continue
        if isinstance(msg_sha, str) and msg_sha.strip() == expected_fp:
            match_count += 1

    if match_count == 0:
        reason = "send_unconfirmed: nenhuma mensagem do usuário corresponde ao fingerprint esperado"
        payload = _blocked_fingerprint(reason, pre_path=pre_s, post_path=post_s,
                                       package_sha256=package_sha256, fingerprint=expected_fp,
                                       match_count=match_count,
                                       next_step="Confirmar envio: capturar evidência pós-envio com fingerprint correspondente.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if match_count > 1:
        reason = "duplicate_risk: mais de uma mensagem do usuário corresponde ao fingerprint esperado"
        payload = _blocked_fingerprint(reason, pre_path=pre_s, post_path=post_s,
                                       package_sha256=package_sha256, fingerprint=expected_fp,
                                       match_count=match_count,
                                       next_step="Parar retry automático; validar manualmente duplicata antes de qualquer nova ação.")
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    payload = {
        "ok": True,
        "gate": "fingerprint",
        "status": "pass",
        "reason": "fingerprint confirmado: exatamente 1 mensagem do usuário correspondente",
        "pre_path": pre_s,
        "post_path": post_s,
        "package_sha256": package_sha256,
        "fingerprint": expected_fp,
        "match_count": match_count,
    }
    if isinstance(post.get("assistant_messages_count"), int):
        payload["assistant_messages_count"] = post["assistant_messages_count"]
    return _finalize(payload, 0, args, gate=gate, reason=payload["reason"], status="pass", argv=argv)


# -------------------------
# bundle (evidência mínima)
# -------------------------

def _has_glob(d: Path, pattern: str) -> list[str]:
    return sorted([p.name for p in d.glob(pattern) if p.is_file()])


def cmd_bundle(args: argparse.Namespace, argv: list[str]) -> int:
    gate = "bundle"
    d = Path(args.dir)
    dir_s = str(d)
    require_response = bool(args.require_response)

    if not d.exists() or not d.is_dir():
        reason = "diretório de evidência ausente ou inválido"
        payload = {
            "ok": False, "gate": gate, "status": "blocked", "reason": reason,
            "dir": dir_s, "require_response": require_response,
            "required": [], "present": [], "missing": ["<dir>"],
            "nextStep": "Informar --dir com caminho válido do bundle de evidência.",
        }
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    # Regras: pelo menos 1 preflight*.json, 1 navigate*.json, 1 snapshot*, 1 eval*,
    # 1 (close* OU BLOCKED-*.txt), evidence.json, rerun.md.
    checks: list[tuple[str, bool]] = []
    def add_check(label: str, ok: bool) -> None:
        checks.append((label, ok))

    add_check("preflight*.json", len(_has_glob(d, "preflight*.json")) >= 1)
    add_check("navigate*.json", len(_has_glob(d, "navigate*.json")) >= 1)
    add_check("snapshot*", len(_has_glob(d, "snapshot*")) >= 1)
    add_check("eval*", len(_has_glob(d, "eval*")) >= 1)
    close_or_blocked = len(_has_glob(d, "close*")) >= 1 or len(_has_glob(d, "BLOCKED-*.txt")) >= 1
    add_check("close*|BLOCKED-*.txt", close_or_blocked)
    add_check("evidence.json", (d / "evidence.json").is_file())
    add_check("rerun.md", (d / "rerun.md").is_file())

    if require_response:
        add_check("package.exact.md", (d / "package.exact.md").is_file())
        add_check("response.raw.md", (d / "response.raw.md").is_file())
        add_check("sha256.txt", (d / "sha256.txt").is_file())

    required = [name for name, _ in checks]
    present = [name for name, ok in checks if ok]
    missing = [name for name, ok in checks if not ok]

    if missing:
        reason = f"bundle de evidência incompleto: faltando {', '.join(missing)}"
        payload = {
            "ok": False, "gate": gate, "status": "blocked", "reason": reason,
            "dir": dir_s, "require_response": require_response,
            "required": required, "present": present, "missing": missing,
            "nextStep": "Completar artefatos de evidência faltantes antes de declarar envio/consulta concluída.",
        }
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    payload = {
        "ok": True, "gate": gate, "status": "pass",
        "reason": "bundle de evidência mínimo presente",
        "dir": dir_s, "require_response": require_response,
        "required": required, "present": present, "missing": [],
    }
    return _finalize(payload, 0, args, gate=gate, reason=payload["reason"], status="pass", argv=argv)


# -------------------------
# retry-guard (RC-A anti-retry cego)
# -------------------------

def cmd_retry_guard(args: argparse.Namespace, argv: list[str]) -> int:
    gate = "retry_guard"
    state_path = Path(args.state)
    state_s = str(state_path)

    state, err = _load_json_object(state_path)
    if state is None:
        reason = "estado ausente" if err == "ausente" else f"estado inválido ({err})"
        payload = {
            "ok": False, "gate": gate, "status": "blocked", "reason": reason,
            "state_path": state_s,
            "nextStep": "Fornecer estado JSON válido com submit_performed, human_reapproval, attempt.",
        }
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    submit_performed = state.get("submit_performed")
    human_reapproval = state.get("human_reapproval")
    attempt = state.get("attempt")
    same_payload = state.get("same_payload")

    # valida tipos básicos
    if not isinstance(submit_performed, bool):
        reason = "estado inválido: submit_performed deve ser boolean"
        payload = {"ok": False, "gate": gate, "status": "blocked", "reason": reason, "state_path": state_s,
                   "nextStep": "Preencher submit_performed como boolean."}
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if not isinstance(human_reapproval, bool):
        reason = "estado inválido: human_reapproval deve ser boolean"
        payload = {"ok": False, "gate": gate, "status": "blocked", "reason": reason, "state_path": state_s,
                   "nextStep": "Preencher human_reapproval como boolean."}
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if not isinstance(attempt, int) or attempt < 1:
        reason = "estado inválido: attempt deve ser int >= 1"
        payload = {"ok": False, "gate": gate, "status": "blocked", "reason": reason, "state_path": state_s,
                   "nextStep": "Preencher attempt como inteiro >= 1."}
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)
    if same_payload is not None and not isinstance(same_payload, bool):
        reason = "estado inválido: same_payload deve ser boolean quando presente"
        payload = {"ok": False, "gate": gate, "status": "blocked", "reason": reason, "state_path": state_s,
                   "nextStep": "Preencher same_payload como boolean ou omitir."}
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    if submit_performed is True and human_reapproval is not True:
        reason = "retry bloqueado: submit já realizado sem reaprovação humana"
        payload = {
            "ok": False, "gate": gate, "status": "blocked", "reason": reason,
            "state_path": state_s, "submit_performed": submit_performed,
            "human_reapproval": human_reapproval, "attempt": attempt,
            "same_payload": same_payload,
            "nextStep": "Obter reaprovação humana explícita antes de qualquer novo envio.",
        }
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    if attempt > 1 and human_reapproval is not True:
        reason = "retry bloqueado: attempt>1 sem reaprovação humana"
        payload = {
            "ok": False, "gate": gate, "status": "blocked", "reason": reason,
            "state_path": state_s, "submit_performed": submit_performed,
            "human_reapproval": human_reapproval, "attempt": attempt,
            "same_payload": same_payload,
            "nextStep": "Não repetir envio automaticamente; exigir reaprovação humana para nova tentativa.",
        }
        return _finalize(payload, 2, args, gate=gate, reason=reason, status="blocked", argv=argv)

    payload = {
        "ok": True, "gate": gate, "status": "pass",
        "reason": "retry permitido pelo estado informado (sem indício de retry cego pós-submit)",
        "state_path": state_s, "submit_performed": submit_performed,
        "human_reapproval": human_reapproval, "attempt": attempt,
        "same_payload": same_payload,
    }
    return _finalize(payload, 0, args, gate=gate, reason=payload["reason"], status="pass", argv=argv)


# -------------------------
# parser / main
# -------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="enforce-external-send-gates.py",
        description=(
            "Enforcement local (Degrau B) para gates de envio externo. "
            "Valida apenas artefatos locais; nunca navega nem executa browse."
        ),
    )
    p.add_argument("--telemetry-log", default=DEFAULT_TELEMETRY_LOG,
                   help=f"Caminho JSONL de telemetria (default: {DEFAULT_TELEMETRY_LOG}).")
    sub = p.add_subparsers(dest="command", required=True)

    pre = sub.add_parser("preflight", help="Valida artefato de preflight (connected:true + freshness).")
    pre.add_argument("--artifact", required=True)
    pre.add_argument("--max-age-seconds", type=int, default=1800)
    pre.add_argument("--now", default=None)
    pre.set_defaults(func=cmd_preflight)

    h = sub.add_parser("hash", help="Valida SHA-256 do pacote contra hash aprovado (match exato).")
    h.add_argument("--package", required=True)
    h.add_argument("--approved-sha256", required=True)
    h.add_argument("--approval-record", default=None)
    h.set_defaults(func=cmd_hash)

    ap = sub.add_parser("approval", help="Valida registro Gate Humano 1 vinculante (RC-B).")
    ap.add_argument("--package", required=True)
    ap.add_argument("--approval-record", required=True)
    ap.add_argument("--expected-ext-id", default=None)
    ap.add_argument("--expected-target", default=None)
    ap.add_argument("--now", default=None)
    ap.set_defaults(func=cmd_approval)

    pg = sub.add_parser("plan-gate", help="Valida transição plano-aprovado->execução (RC-C).")
    pg.add_argument("--record", required=True)
    pg.add_argument("--required-scope", default=None)
    pg.add_argument("--now", default=None)
    pg.add_argument("--max-age-seconds", type=int, default=None)
    pg.set_defaults(func=cmd_plan_gate)

    fp = sub.add_parser("fingerprint", help="Valida anti-duplicata por fingerprint pre/post (RC-B).")
    fp.add_argument("--pre", required=True)
    fp.add_argument("--post", required=True)
    fp.set_defaults(func=cmd_fingerprint)

    bd = sub.add_parser("bundle", help="Valida bundle mínimo de evidência (RC-D suporte).")
    bd.add_argument("--dir", required=True)
    bd.add_argument("--require-response", action="store_true")
    bd.set_defaults(func=cmd_bundle)

    rg = sub.add_parser("retry-guard", help="Valida anti-retry cego após submit (RC-A).")
    rg.add_argument("--state", required=True)
    rg.set_defaults(func=cmd_retry_guard)

    return p


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(argv) if argv is not None else sys.argv[1:]
    parser = build_parser()
    args = parser.parse_args(raw_argv)
    return int(args.func(args, raw_argv))


if __name__ == "__main__":
    raise SystemExit(main())
