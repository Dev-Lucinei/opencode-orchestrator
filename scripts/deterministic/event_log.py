"""Event-log Fase 4 — persistência JSONL via validadores do repo.

Formato: event-log.v1 (schemas/event-log-event.v1.schema.json).
Campos obrigatórios no root: schema_version, event_id, ts, actor,
event_type, entity, payload, redaction. Não há run_id/trace_id/
episode_id/goal_key no root do schema — eles vão em payload, e
trace_id também vai em correlation_id (campo opcional do schema).

Escrita delegada a scripts/append-event-log.py (validação, lock
exclusivo, idempotência por event_id, append atômico), via o mesmo
CLI que scripts/emit-fsyn-event.py usa. Validação prévia via
scripts/validate-event-log.py (importlib, validate_event strict).

Fail-open, como emit-fsyn-event.py: falha no log não bloqueia a
transição da FSM; o erro fica registrado na entrada do log em
memória. Observabilidade, não controle.

Segurança: nunca escrever segredos/PII em payload; textos truncados
em 256 caracteres. Caminho do log: quem chama passa log_path
explicitamente; o default é /tmp/opencode/event-log.v1.jsonl em
sandbox — nunca o default do repo (~/.opencode/logs/...) sem
decisão explícita do mantenedor.
"""
from __future__ import annotations
import importlib.util, json, subprocess, sys, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = "event-log.v1"
DEFAULT_LOG_PATH = Path("/tmp/opencode/event-log.v1.jsonl")
MAX_FIELD = 256

def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]

APPEND_SCRIPT = _repo_root() / "scripts" / "append-event-log.py"
VALIDATE_SCRIPT = _repo_root() / "scripts" / "validate-event-log.py"

def _trunc(value: str, limit: int = MAX_FIELD) -> str:
    value = str(value)
    return value if len(value) <= limit else value[: limit - 1] + "…"

def new_run_id() -> str:
    return uuid.uuid4().hex[:16]

def new_trace_id() -> str:
    return uuid.uuid4().hex[:16]


def resume_seq_from_log(log_path: str | Path, run_id: str) -> int:
    """Retorna o maior seq já persistido para ``run_id`` em ``log_path``.

    - log inexistente => 0 (nenhum evento prévio).
    - log ilegível/malformado => levanta ValueError (fail-closed).
    - linhas vazias são ignoradas (consistente com append-event-log.py).

    Usado pelo fsm_cli para retomar sequência ao reutilizar --run-id sobre um
    log existente (issue #49). Nunca silenciosamente reseta para 0 quando o
    log existe mas não pode ser lido.
    """
    p = Path(log_path)
    if not p.exists():
        return 0
    try:
        text = p.read_text(encoding="utf-8")
    except Exception as e:
        raise ValueError(f"log_ilegivel:{e}") from e
    prefix = f"fsm-{run_id}-"
    max_seq = 0
    for i, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception as e:
            raise ValueError(f"log_malformado:linha {i}:{e}") from e
        if not isinstance(obj, dict):
            raise ValueError(f"log_malformado:linha {i}:nao_objeto")
        ev_id = obj.get("event_id")
        if isinstance(ev_id, str) and ev_id.startswith(prefix):
            suffix = ev_id[len(prefix):]
            if suffix.isdigit():
                n = int(suffix)
                if n > max_seq:
                    max_seq = n
    return max_seq

def build_event(*, run_id: str, trace_id: str, episode_id: str, goal_key: str = "",
                scope_key: str = "", event: str, frm: str, to: str,
                precedence: str | None = None, error: str | None = None,
                episode_events: int | None = None, event_type: str = "fsm.transition",
                severity: str = "info", event_id: str | None = None,
                ts: str | None = None) -> dict:
    payload: dict = {"run_id": _trunc(run_id), "trace_id": _trunc(trace_id),
                     "episode_id": _trunc(episode_id), "event": _trunc(event),
                     "from": _trunc(frm), "to": _trunc(to)}
    if goal_key:
        payload["goal_key"] = _trunc(goal_key)
    if scope_key:
        payload["scope_key"] = _trunc(scope_key)
    if precedence:
        payload["precedence"] = _trunc(precedence)
    if error:
        payload["error"] = _trunc(error)
    if episode_events is not None:
        payload["episode_events"] = episode_events
    return {"schema_version": SCHEMA_VERSION,
            "event_id": event_id or f"fsm-{run_id}-{uuid.uuid4().hex[:8]}",
            "ts": ts or datetime.now(timezone.utc).isoformat(),
            "actor": {"kind": "script", "id": "scripts/deterministic/orchestrator_fsm"},
            "event_type": event_type,
            "entity": {"kind": "fsm", "id": _trunc(scope_key or episode_id or run_id)},
            "severity": severity,
            "payload": payload,
            "redaction": {"status": "none"},
            "correlation_id": _trunc(trace_id)}

def validate_event_local(event: dict) -> list:
    """Valida com o validador do repo (importlib). Retorna lista de erros (vazia = ok)."""
    if not VALIDATE_SCRIPT.is_file():
        raise FileNotFoundError(f"validate-event-log.py ausente: {VALIDATE_SCRIPT}")
    spec = importlib.util.spec_from_file_location("repo_validate_event_log", VALIDATE_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    # dataclasses no módulo exigem registro em sys.modules antes do exec
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.validate_event(event, 1, strict=True)

def append_event(event: dict, log_path: str | Path | None = None, dry_run: bool = False) -> dict:
    """Escreve um evento via append-event-log.py. Retorna o JSON de resultado do script."""
    if not APPEND_SCRIPT.is_file():
        return {"ok": False, "error": f"append-event-log.py ausente: {APPEND_SCRIPT}"}
    log = Path(log_path) if log_path else DEFAULT_LOG_PATH
    cmd = [sys.executable, str(APPEND_SCRIPT), "--stdin", "--log", str(log)]
    if dry_run:
        cmd.append("--dry-run")
    try:
        proc = subprocess.run(cmd, input=json.dumps(event, ensure_ascii=False),
                              capture_output=True, text=True, timeout=30)
    except Exception as e:
        return {"ok": False, "error": f"append_error:{e}"}
    try:
        return json.loads(proc.stdout.strip() or "{}")
    except json.JSONDecodeError:
        return {"ok": False, "error": "append_output_invalido", "stdout": proc.stdout, "returncode": proc.returncode}

@dataclass
class EventLogWriter:
    """Escritor com ids de correlação e contador sequencial para event_id idempotente."""
    run_id: str = field(default_factory=new_run_id)
    trace_id: str = field(default_factory=new_trace_id)
    episode_id: str = ""
    goal_key: str = ""
    scope_key: str = ""
    log_path: str | Path | None = None
    seq: int = 0
    last_result: dict | None = None

    def _event_id(self) -> str:
        self.seq += 1
        return f"fsm-{self.run_id}-{self.seq:04d}"

    def write(self, *, event: str, frm: str, to: str, precedence: str | None = None,
              error: str | None = None, episode_events: int | None = None,
              event_type: str = "fsm.transition", severity: str = "info",
              dry_run: bool = False) -> dict:
        ev = build_event(run_id=self.run_id, trace_id=self.trace_id,
                         episode_id=self.episode_id, goal_key=self.goal_key,
                         scope_key=self.scope_key, event=event, frm=frm, to=to,
                         precedence=precedence, error=error,
                         episode_events=episode_events, event_type=event_type,
                         severity=severity, event_id=self._event_id())
        errs = validate_event_local(ev)
        if errs:
            self.last_result = {"ok": False, "error": "validation_failed",
                                "validation": [e.__dict__ for e in errs]}
            return self.last_result
        self.last_result = append_event(ev, log_path=self.log_path, dry_run=dry_run)
        return self.last_result

def fsm_log_to_events(fsm_log: list, *, run_id: str, trace_id: str, episode_id: str,
                      goal_key: str = "", scope_key: str = "") -> list[dict]:
    """Converte o log em memória da FSM (FSM.log) em eventos event-log.v1."""
    events = []
    for i, entry in enumerate(fsm_log, start=1):
        events.append(build_event(run_id=run_id, trace_id=trace_id, episode_id=episode_id,
                                  goal_key=goal_key, scope_key=scope_key,
                                  event=entry.get("event", ""), frm=entry.get("from", ""),
                                  to=entry.get("to", ""), precedence=entry.get("precedence"),
                                  error=entry.get("error"),
                                  event_type="fsm.guard_blocked" if entry.get("error") else "fsm.transition",
                                  severity="warn" if entry.get("error") else "info",
                                  event_id=f"fsm-{run_id}-{i:04d}"))
    return events
