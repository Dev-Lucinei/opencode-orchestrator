#!/usr/bin/env python3
"""Harness determinístico (Solução B mínima) para consulta/envio externo.

Wrapper canônico que envolve o fluxo: FSM + log hash-chained + gates executáveis.
Modelo propõe; este script bloqueia por exit code.

Subcomandos:
  init          Cria run_state.json + events.jsonl (estado INIT, evento GENESIS).
  transition    Aplica transição FSM válida e anexa evento hash-chained.
  check-pre-send Executa gates (preflight/approval/hash/retry-guard) e transiciona.
  verify-log    Verifica cadeia de hash do events.jsonl.
  status        Imprime estado atual.

Exit codes: 0=ok/pass, 2=blocked/transição inválida/falha fechada, 3=uso/erro interno.
Saída: JSON em stdout (1 objeto por invocação).
Nunca navega; nunca chama API externa.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GENESIS_PREV_HASH = "GENESIS"
EXIT_OK = 0
EXIT_BLOCKED = 2
EXIT_USAGE = 3

STATES = {
    "INIT",
    "PREFLIGHT_OK",
    "APPROVED",
    "READY_TO_SEND",
    "SENT",
    "CAPTURED",
    "BLOCKED",
    "FAILED",
}
TERMINAL_STATES = {"CAPTURED", "FAILED"}
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "INIT": {"PREFLIGHT_OK", "BLOCKED", "FAILED"},
    "PREFLIGHT_OK": {"APPROVED", "BLOCKED", "FAILED"},
    "APPROVED": {"READY_TO_SEND", "BLOCKED", "FAILED"},
    "READY_TO_SEND": {"SENT", "BLOCKED", "FAILED"},
    "SENT": {"CAPTURED", "BLOCKED", "FAILED"},
    "BLOCKED": {"PREFLIGHT_OK", "FAILED"},
    "CAPTURED": set(),
    "FAILED": set(),
}


def _emit(payload: dict[str, Any], exit_code: int) -> int:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    return exit_code


def _err(msg: str, *, gate: str = "harness") -> int:
    return _emit({"ok": False, "gate": gate, "status": "error", "reason": msg}, EXIT_USAGE)


def _parse_iso8601(value: str) -> datetime:
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _now(args: argparse.Namespace) -> datetime:
    raw = getattr(args, "now", None)
    if raw:
        return _parse_iso8601(raw)
    return datetime.now(timezone.utc)


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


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


def _state_path_from_args(args: argparse.Namespace) -> Path:
    return Path(args.run_state)


def _log_path_for_state(state_path: Path, state: dict[str, Any] | None = None) -> Path:
    if state and isinstance(state.get("events_log"), str) and state["events_log"].strip():
        p = Path(state["events_log"])
        if not p.is_absolute():
            return state_path.parent / p
        return p
    return state_path.parent / "events.jsonl"


def _load_state(state_path: Path) -> tuple[dict[str, Any] | None, str | None]:
    return _load_json_object(state_path)


def _save_state(state_path: Path, state: dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _compute_event_hash(event_without_hash: dict[str, Any]) -> str:
    return _sha256_hex(_canonical_json(event_without_hash))


def _read_events(log_path: Path) -> tuple[list[dict[str, Any]] | None, str | None]:
    if not log_path.exists() or not log_path.is_file():
        return None, "ausente"
    events: list[dict[str, Any]] = []
    try:
        lines = log_path.read_text(encoding="utf-8").splitlines()
    except Exception as e:
        return None, f"ilegivel:{e.__class__.__name__}"
    for idx, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception as e:
            return None, f"json_invalido_linha_{idx}:{e.__class__.__name__}"
        if not isinstance(obj, dict):
            return None, f"linha_{idx}_nao_objeto"
        events.append(obj)
    return events, None


def _append_event(log_path: Path, event: dict[str, Any]) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


def _make_event(*, seq: int, prev_hash: str, ts: str, run_id: str, ext_id: str,
                from_state: str | None, to_state: str, actor: str, note: str,
                gate_results: Any, artifacts: list[str], command: str) -> dict[str, Any]:
    base = {
        "seq": seq,
        "prev_hash": prev_hash,
        "ts": ts,
        "run_id": run_id,
        "ext_id": ext_id,
        "from_state": from_state,
        "to_state": to_state,
        "actor": actor,
        "note": note,
        "gate_results": gate_results,
        "artifacts": artifacts,
        "command": command,
    }
    event = dict(base)
    event["event_hash"] = _compute_event_hash(base)
    return event


def _validate_transition(from_state: str, to_state: str) -> tuple[bool, str]:
    if from_state not in STATES:
        return False, f"estado_origem_desconhecido:{from_state}"
    if to_state not in STATES:
        return False, f"estado_destino_desconhecido:{to_state}"
    allowed = ALLOWED_TRANSITIONS.get(from_state, set())
    if to_state not in allowed:
        return False, f"transicao_invalida:{from_state}->{to_state}"
    return True, "ok"


def _ensure_state_integrity(state: dict[str, Any]) -> str | None:
    required = ["schema_version", "run_id", "ext_id", "target_url", "state", "created_at", "updated_at", "last_seq", "last_event_hash", "events_log"]
    for k in required:
        if k not in state:
            return f"campo_ausente:{k}"
    if state.get("schema_version") != "1.0":
        return "schema_version_invalido"
    if not isinstance(state.get("run_id"), str) or not state["run_id"].strip():
        return "run_id_invalido"
    if not isinstance(state.get("ext_id"), str) or not state["ext_id"].strip():
        return "ext_id_invalido"
    if state.get("state") not in STATES:
        return "estado_invalido"
    if not isinstance(state.get("last_seq"), int) or state["last_seq"] < 0:
        return "last_seq_invalido"
    if not isinstance(state.get("last_event_hash"), str) or not state["last_event_hash"]:
        return "last_event_hash_invalido"
    return None


def _load_and_check_state(state_path: Path) -> tuple[dict[str, Any] | None, dict[str, Any] | None, int | None]:
    state, err = _load_state(state_path)
    if err:
        return None, ({"ok": False, "gate": "harness", "status": "blocked", "reason": f"run_state_invalido:{err}", "run_state_path": str(state_path)}), EXIT_BLOCKED
    assert state is not None
    integrity = _ensure_state_integrity(state)
    if integrity:
        return None, ({"ok": False, "gate": "harness", "status": "blocked", "reason": f"run_state_invalido:{integrity}", "run_state_path": str(state_path)}), EXIT_BLOCKED
    return state, None, None


def _enforcer_script() -> Path:
    # Resolve relativo a este script (scripts/../scripts/enforce-external-send-gates.py)
    return Path(__file__).resolve().parent / "enforce-external-send-gates.py"


def _run_enforcer(args_list: list[str], *, cwd: Path | None = None) -> dict[str, Any]:
    script = _enforcer_script()
    cmd = [sys.executable, str(script), *args_list]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False, cwd=str(cwd) if cwd else None)
    except Exception as e:
        return {
            "ok": False,
            "gate": "enforcer_invoke",
            "status": "blocked",
            "reason": f"falha_ao_executar_enforcer:{e.__class__.__name__}:{e}",
            "argv": cmd,
            "exit_code": EXIT_BLOCKED,
        }
    stdout = (proc.stdout or "").strip()
    payload: dict[str, Any] | None = None
    if stdout:
        # pega última linha JSON
        for line in reversed(stdout.splitlines()):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if isinstance(obj, dict):
                payload = obj
                break
    if payload is None:
        payload = {
            "ok": False,
            "gate": "enforcer_invoke",
            "status": "blocked",
            "reason": "enforcer_stdout_nao_json",
            "stdout": stdout[-4000:],
            "stderr": (proc.stderr or "")[-4000:],
        }
    payload.setdefault("ok", proc.returncode == 0)
    payload.setdefault("status", "pass" if proc.returncode == 0 else "blocked")
    payload["enforcer_exit_code"] = proc.returncode
    payload["enforcer_argv"] = cmd
    return payload


def _event_common_args(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "ts": _iso_utc(_now(args)),
        "actor": getattr(args, "actor", None) or "external-send-harness",
    }


# ----------------
# Commands
# ----------------

def cmd_init(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    state_path = out_dir / "run_state.json"
    log_path = out_dir / "events.jsonl"
    if state_path.exists() or log_path.exists():
        return _emit({
            "ok": False,
            "gate": "init",
            "status": "blocked",
            "reason": "run_ja_existe:run_state_ou_events_existente",
            "run_state_path": str(state_path),
            "events_log": str(log_path),
            "nextStep": "Usar outro --out-dir ou remover artefatos do run anterior explicitamente.",
        }, EXIT_BLOCKED)

    now = _iso_utc(_now(args))
    run_id = str(args.run_id).strip()
    ext_id = str(args.ext_id).strip()
    target_url = str(args.target_url).strip()
    if not run_id or not ext_id or not target_url:
        return _emit({"ok": False, "gate": "init", "status": "blocked", "reason": "campos_obrigatorios_vazios"}, EXIT_BLOCKED)

    event = _make_event(
        seq=1,
        prev_hash=GENESIS_PREV_HASH,
        ts=now,
        run_id=run_id,
        ext_id=ext_id,
        from_state=None,
        to_state="INIT",
        actor=getattr(args, "actor", None) or "external-send-harness",
        note="init",
        gate_results=[],
        artifacts=[],
        command="init",
    )
    state = {
        "schema_version": "1.0",
        "kind": "external_send_run_state",
        "run_id": run_id,
        "ext_id": ext_id,
        "target_url": target_url,
        "state": "INIT",
        "created_at": now,
        "updated_at": now,
        "last_seq": 1,
        "last_event_hash": event["event_hash"],
        "events_log": str(log_path.name),
    }
    _save_state(state_path, state)
    _append_event(log_path, event)
    return _emit({
        "ok": True,
        "gate": "init",
        "status": "pass",
        "reason": "run_inicializado",
        "run_state_path": str(state_path),
        "events_log": str(log_path),
        "state": "INIT",
        "run_id": run_id,
        "ext_id": ext_id,
        "event_hash": event["event_hash"],
    }, EXIT_OK)


def cmd_transition(args: argparse.Namespace) -> int:
    state_path = _state_path_from_args(args)
    state, payload, code = _load_and_check_state(state_path)
    if code is not None:
        return _emit(payload or {"ok": False, "gate": "transition", "status": "blocked", "reason": "estado_invalido"}, code)
    assert state is not None

    from_state = state["state"]
    to_state = str(args.to).strip()
    ok, reason = _validate_transition(from_state, to_state)
    log_path = _log_path_for_state(state_path, state)
    common = _event_common_args(args)

    gate_results: Any = []
    if getattr(args, "gate_result", None):
        gr_path = Path(args.gate_result)
        gr_obj, gr_err = _load_json_object(gr_path)
        if gr_err:
            # fail-closed: gate-result informado mas inválido
            return _emit({
                "ok": False,
                "gate": "transition",
                "status": "blocked",
                "reason": f"gate_result_invalido:{gr_err}",
                "run_state_path": str(state_path),
                "state": from_state,
            }, EXIT_BLOCKED)
        gate_results = gr_obj

    artifacts: list[str] = []
    if getattr(args, "artifact", None):
        artifacts = [str(args.artifact)]

    if not ok:
        # não muda estado; registra auditoria opcional? Melhor manter estado e retornar blocked.
        return _emit({
            "ok": False,
            "gate": "transition",
            "status": "blocked",
            "reason": reason,
            "run_state_path": str(state_path),
            "events_log": str(log_path),
            "from_state": from_state,
            "to_state": to_state,
            "state": from_state,
            "nextStep": "Escolher transição permitida pela FSM ou iniciar novo run.",
        }, EXIT_BLOCKED)

    seq = int(state["last_seq"]) + 1
    prev_hash = str(state["last_event_hash"])
    note = getattr(args, "note", None) or ""
    if getattr(args, "force_block_reason", None):
        note = (note + (" | " if note else "") + f"force_block_reason={args.force_block_reason}").strip()
    event = _make_event(
        seq=seq,
        prev_hash=prev_hash,
        ts=common["ts"],
        run_id=state["run_id"],
        ext_id=state["ext_id"],
        from_state=from_state,
        to_state=to_state,
        actor=common["actor"],
        note=note,
        gate_results=gate_results,
        artifacts=artifacts,
        command="transition",
    )
    _append_event(log_path, event)
    state["state"] = to_state
    state["updated_at"] = common["ts"]
    state["last_seq"] = seq
    state["last_event_hash"] = event["event_hash"]
    _save_state(state_path, state)
    return _emit({
        "ok": True,
        "gate": "transition",
        "status": "pass",
        "reason": "transicao_aplicada",
        "run_state_path": str(state_path),
        "events_log": str(log_path),
        "from_state": from_state,
        "to_state": to_state,
        "state": to_state,
        "seq": seq,
        "event_hash": event["event_hash"],
    }, EXIT_OK)


def cmd_status(args: argparse.Namespace) -> int:
    state_path = _state_path_from_args(args)
    state, payload, code = _load_and_check_state(state_path)
    if code is not None:
        return _emit(payload or {"ok": False, "gate": "status", "status": "blocked", "reason": "estado_invalido"}, code)
    assert state is not None
    log_path = _log_path_for_state(state_path, state)
    return _emit({
        "ok": True,
        "gate": "status",
        "status": "pass",
        "run_state_path": str(state_path),
        "events_log": str(log_path),
        "state": state["state"],
        "run_id": state["run_id"],
        "ext_id": state["ext_id"],
        "target_url": state["target_url"],
        "last_seq": state["last_seq"],
        "last_event_hash": state["last_event_hash"],
        "updated_at": state["updated_at"],
    }, EXIT_OK)


def cmd_verify_log(args: argparse.Namespace) -> int:
    log_path = Path(args.log)
    events, err = _read_events(log_path)
    if err:
        return _emit({
            "ok": False,
            "gate": "verify-log",
            "status": "blocked",
            "reason": f"log_invalido:{err}",
            "log_path": str(log_path),
        }, EXIT_BLOCKED)
    assert events is not None
    if not events:
        return _emit({
            "ok": False,
            "gate": "verify-log",
            "status": "blocked",
            "reason": "log_vazio",
            "log_path": str(log_path),
        }, EXIT_BLOCKED)

    prev_hash = GENESIS_PREV_HASH
    for i, ev in enumerate(events, start=1):
        seq = ev.get("seq")
        if seq != i:
            return _emit({
                "ok": False,
                "gate": "verify-log",
                "status": "blocked",
                "reason": f"seq_invalida:esperado_{i}_recebido_{seq}",
                "log_path": str(log_path),
                "failed_seq": i,
            }, EXIT_BLOCKED)
        if ev.get("prev_hash") != prev_hash:
            return _emit({
                "ok": False,
                "gate": "verify-log",
                "status": "blocked",
                "reason": "prev_hash_mismatch",
                "log_path": str(log_path),
                "failed_seq": i,
                "expected_prev_hash": prev_hash,
                "actual_prev_hash": ev.get("prev_hash"),
            }, EXIT_BLOCKED)
        declared_hash = ev.get("event_hash")
        if not isinstance(declared_hash, str) or not declared_hash:
            return _emit({
                "ok": False,
                "gate": "verify-log",
                "status": "blocked",
                "reason": "event_hash_ausente",
                "log_path": str(log_path),
                "failed_seq": i,
            }, EXIT_BLOCKED)
        base = {k: v for k, v in ev.items() if k != "event_hash"}
        computed = _compute_event_hash(base)
        if computed != declared_hash:
            return _emit({
                "ok": False,
                "gate": "verify-log",
                "status": "blocked",
                "reason": "event_hash_mismatch",
                "log_path": str(log_path),
                "failed_seq": i,
                "expected_event_hash": computed,
                "actual_event_hash": declared_hash,
            }, EXIT_BLOCKED)
        # campos mínimos
        for k in ("ts", "run_id", "ext_id", "from_state", "to_state", "actor", "note", "gate_results", "artifacts", "command"):
            if k not in ev:
                return _emit({
                    "ok": False,
                    "gate": "verify-log",
                    "status": "blocked",
                    "reason": f"campo_ausente:{k}",
                    "log_path": str(log_path),
                    "failed_seq": i,
                }, EXIT_BLOCKED)
        prev_hash = declared_hash

    return _emit({
        "ok": True,
        "gate": "verify-log",
        "status": "pass",
        "reason": "hash_chain_valida",
        "log_path": str(log_path),
        "events_count": len(events),
        "last_seq": events[-1]["seq"],
        "last_event_hash": events[-1]["event_hash"],
    }, EXIT_OK)


def cmd_check_pre_send(args: argparse.Namespace) -> int:
    state_path = _state_path_from_args(args)
    state, payload, code = _load_and_check_state(state_path)
    if code is not None:
        return _emit(payload or {"ok": False, "gate": "check-pre-send", "status": "blocked", "reason": "estado_invalido"}, code)
    assert state is not None

    log_path = _log_path_for_state(state_path, state)
    common = _event_common_args(args)
    from_state = state["state"]

    # Validar que podemos registrar resultado via transição FSM
    # Sucesso: from_state -> READY_TO_SEND deve ser permitido
    # Bloqueio: from_state -> BLOCKED deve ser permitido
    can_ready, reason_ready = _validate_transition(from_state, "READY_TO_SEND")
    can_block, reason_block = _validate_transition(from_state, "BLOCKED")
    if not can_ready and not can_block:
        return _emit({
            "ok": False,
            "gate": "check-pre-send",
            "status": "blocked",
            "reason": f"estado_nao_permite_check_pre_send:{from_state}",
            "run_state_path": str(state_path),
            "state": from_state,
            "nextStep": "Executar fluxo a partir de estado compatível (ex.: APPROVED) ou iniciar novo run.",
        }, EXIT_BLOCKED)

    telemetry_log = getattr(args, "telemetry_log", None)
    now_raw = getattr(args, "now", None)
    max_age = str(int(args.max_age_seconds))

    gate_results: list[dict[str, Any]] = []
    blocked_payload: dict[str, Any] | None = None

    def run_gate(name: str, argv: list[str]) -> dict[str, Any]:
        r = _run_enforcer(argv)
        r["_gate_name"] = name
        gate_results.append(r)
        return r

    def _with_telemetry(argv: list[str]) -> list[str]:
        # --telemetry-log é arg global do enforcer (antes do subcomando)
        if telemetry_log:
            return ["--telemetry-log", str(telemetry_log), *argv]
        return argv

    # 1) preflight
    preflight_argv = ["preflight", "--artifact", str(args.preflight), "--max-age-seconds", max_age]
    if now_raw:
        preflight_argv.extend(["--now", str(now_raw)])
    r_pre = run_gate("preflight", _with_telemetry(preflight_argv))
    if r_pre.get("enforcer_exit_code") != 0:
        blocked_payload = r_pre

    # 2) approval (só se não bloqueado ainda? ordem importa, mas podemos parar no primeiro bloqueio; fail-closed)
    if blocked_payload is None:
        approval_argv = ["approval", "--package", str(args.package), "--approval-record", str(args.approval_record)]
        if getattr(args, "expected_ext_id", None):
            approval_argv.extend(["--expected-ext-id", str(args.expected_ext_id)])
        if getattr(args, "expected_target", None):
            approval_argv.extend(["--expected-target", str(args.expected_target)])
        r_app = run_gate("approval", _with_telemetry(approval_argv))
        if r_app.get("enforcer_exit_code") != 0:
            blocked_payload = r_app

    # 3) hash (hash aprovado vem do approval-record)
    if blocked_payload is None:
        approval_obj, approval_err = _load_json_object(Path(args.approval_record))
        if approval_err or not approval_obj:
            blocked_payload = {
                "ok": False,
                "gate": "hash",
                "status": "blocked",
                "reason": f"approval_record_invalido_para_hash:{approval_err}",
                "enforcer_exit_code": EXIT_BLOCKED,
            }
            gate_results.append(blocked_payload)
        else:
            approved_sha = approval_obj.get("approved_sha256")
            if not isinstance(approved_sha, str) or not approved_sha.strip():
                blocked_payload = {
                    "ok": False,
                    "gate": "hash",
                    "status": "blocked",
                    "reason": "approved_sha256_ausente_no_approval_record",
                    "enforcer_exit_code": EXIT_BLOCKED,
                }
                gate_results.append(blocked_payload)
            else:
                hash_argv = ["hash", "--package", str(args.package), "--approved-sha256", approved_sha.strip(), "--approval-record", str(args.approval_record)]
                r_hash = run_gate("hash", _with_telemetry(hash_argv))
                if r_hash.get("enforcer_exit_code") != 0:
                    blocked_payload = r_hash

    # 4) retry-guard (se fornecido)
    if blocked_payload is None and getattr(args, "retry_state", None):
        retry_argv = ["retry-guard", "--state", str(args.retry_state)]
        r_retry = run_gate("retry-guard", _with_telemetry(retry_argv))
        if r_retry.get("enforcer_exit_code") != 0:
            blocked_payload = r_retry

    all_pass = blocked_payload is None
    to_state = "READY_TO_SEND" if all_pass else "BLOCKED"
    # Se não pode transicionar para o estado alvo (ex.: READY_TO_SEND já? não permitido), falha fechada.
    ok_t, reason_t = _validate_transition(from_state, to_state)
    if not ok_t:
        # Caso especial: já READY_TO_SEND e all_pass => idempotente? FSM não permite READY_TO_SEND->READY_TO_SEND.
        # Fail-closed conforme FSM.
        return _emit({
            "ok": False,
            "gate": "check-pre-send",
            "status": "blocked",
            "reason": f"transicao_resultado_invalida:{reason_t}",
            "run_state_path": str(state_path),
            "state": from_state,
            "gate_results": gate_results,
            "nextStep": "Verificar estado atual do run; iniciar novo run se necessário.",
        }, EXIT_BLOCKED)

    seq = int(state["last_seq"]) + 1
    prev_hash = str(state["last_event_hash"])
    note = "check-pre-send:pass" if all_pass else f"check-pre-send:blocked:{blocked_payload.get('gate','unknown')}:{blocked_payload.get('reason','blocked')}"
    artifacts = [str(args.preflight), str(args.package), str(args.approval_record)]
    if getattr(args, "retry_state", None):
        artifacts.append(str(args.retry_state))
    event = _make_event(
        seq=seq,
        prev_hash=prev_hash,
        ts=common["ts"],
        run_id=state["run_id"],
        ext_id=state["ext_id"],
        from_state=from_state,
        to_state=to_state,
        actor=common["actor"],
        note=note,
        gate_results=gate_results,
        artifacts=artifacts,
        command="check-pre-send",
    )
    _append_event(log_path, event)
    state["state"] = to_state
    state["updated_at"] = common["ts"]
    state["last_seq"] = seq
    state["last_event_hash"] = event["event_hash"]
    _save_state(state_path, state)

    result = {
        "ok": all_pass,
        "gate": "check-pre-send",
        "status": "pass" if all_pass else "blocked",
        "reason": "todos_os_gates_passaram" if all_pass else f"bloqueado:{blocked_payload.get('gate')}:{blocked_payload.get('reason')}",
        "run_state_path": str(state_path),
        "events_log": str(log_path),
        "from_state": from_state,
        "to_state": to_state,
        "state": to_state,
        "seq": seq,
        "event_hash": event["event_hash"],
        "gate_results": gate_results,
    }
    if not all_pass:
        result["blocking_gate"] = blocked_payload.get("gate") if blocked_payload else None
        result["nextStep"] = (blocked_payload or {}).get("nextStep") or "Resolver bloqueio indicado em gate_results e repetir com evidência nova."
    return _emit(result, EXIT_OK if all_pass else EXIT_BLOCKED)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="external_send_harness.py", description="Harness determinístico (Solução B mínima) para envio externo.")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Inicializa run (INIT) + log hash-chained")
    p_init.add_argument("--run-id", required=True)
    p_init.add_argument("--ext-id", required=True)
    p_init.add_argument("--target-url", required=True)
    p_init.add_argument("--out-dir", required=True)
    p_init.add_argument("--now", default=None, help="ISO8601 (determinístico)")
    p_init.add_argument("--actor", default="external-send-harness")
    p_init.set_defaults(func=cmd_init)

    p_tr = sub.add_parser("transition", help="Aplica transição FSM e registra evento")
    p_tr.add_argument("--run-state", required=True)
    p_tr.add_argument("--to", required=True, help="Estado destino")
    p_tr.add_argument("--gate-result", default=None, help="Caminho JSON com resultado de gate")
    p_tr.add_argument("--artifact", default=None, help="Caminho de artefato associado")
    p_tr.add_argument("--note", default="")
    p_tr.add_argument("--now", default=None)
    p_tr.add_argument("--actor", default="external-send-harness")
    p_tr.add_argument("--force-block-reason", default=None)
    p_tr.set_defaults(func=cmd_transition)

    p_chk = sub.add_parser("check-pre-send", help="Executa gates pre-send e transiciona READY_TO_SEND/BLOCKED")
    p_chk.add_argument("--run-state", required=True)
    p_chk.add_argument("--preflight", required=True)
    p_chk.add_argument("--package", required=True)
    p_chk.add_argument("--approval-record", required=True)
    p_chk.add_argument("--expected-ext-id", default=None)
    p_chk.add_argument("--expected-target", default=None)
    p_chk.add_argument("--retry-state", default=None)
    p_chk.add_argument("--max-age-seconds", type=int, default=1800)
    p_chk.add_argument("--now", default=None)
    p_chk.add_argument("--telemetry-log", default=None)
    p_chk.add_argument("--actor", default="external-send-harness")
    p_chk.set_defaults(func=cmd_check_pre_send)

    p_v = sub.add_parser("verify-log", help="Verifica cadeia de hash do events.jsonl")
    p_v.add_argument("--log", required=True)
    p_v.set_defaults(func=cmd_verify_log)

    p_s = sub.add_parser("status", help="Mostra estado do run")
    p_s.add_argument("--run-state", required=True)
    p_s.set_defaults(func=cmd_status)

    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        # argparse usa exit 2 para usage; normalizar para 3? missão diz "3 usage/internal error"
        code = int(e.code) if isinstance(e.code, int) else EXIT_USAGE
        if code == 0:
            return 0
        return EXIT_USAGE
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        return _err("interrompido")
    except Exception as e:
        return _err(f"erro_interno:{e.__class__.__name__}:{e}")


if __name__ == "__main__":
    raise SystemExit(main())
