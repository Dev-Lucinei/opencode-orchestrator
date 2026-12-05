#!/usr/bin/env python3
"""Emissor fail-open de evento do FSM em F_SYN (event-log.v1, S5).

Monta um evento mínimo válido e delega a escrita ao append-event-log.py
(validação, lock, idempotência e atomicidade ficam lá). Observabilidade,
não controle: **sempre exit 0**. Em falha, imprime um aviso em stderr e não
bloqueia a resposta do agente.

Uso:
  python3 scripts/emit-fsyn-event.py --event-type fsyn --status done --scope-key <scope_key>
  python3 scripts/emit-fsyn-event.py --event-type fsyn --status partial --scope-key s1 \
      --evidence "pytest 12 passed" --log /tmp/opencode/event-log.v1.jsonl --dry-run

Nunca registrar segredos/tokens/PII; campos de texto são truncados.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "event-log.v1"
ACTOR = {"kind": "script", "id": "emit-fsyn-event"}
MAX_FIELD = 256  # entity.id / payload strings: dentro dos limites do schema


def _trunc(value: str, limit: int = MAX_FIELD) -> str:
    value = value.strip()
    if len(value) <= limit:
        return value
    return value[: limit - 1] + "…"


def _find_append_script() -> Path | None:
    here = Path(__file__).resolve().parent / "append-event-log.py"
    candidates = [here, Path.home() / ".opencode" / "scripts" / "append-event-log.py"]
    for path in candidates:
        if path.is_file():
            return path
    return None


def build_event(args: argparse.Namespace) -> dict[str, Any]:
    scope_key = _trunc(args.scope_key)
    payload: dict[str, Any] = {"status": _trunc(args.status), "scope_key": scope_key}
    if args.evidence:
        payload["evidence"] = _trunc(args.evidence)
    return {
        "schema_version": SCHEMA_VERSION,
        "event_id": f"fsyn-{uuid.uuid4().hex}",
        "ts": datetime.now(timezone.utc).isoformat(),
        "actor": dict(ACTOR),
        "event_type": args.event_type,
        "entity": {"kind": "fsm", "id": scope_key},
        "severity": "info",
        "payload": payload,
        "redaction": {"status": "none"},
    }


def _motivo(stdout: str) -> str:
    try:
        data = json.loads(stdout)
    except Exception:
        return (stdout.strip() or "falha desconhecida")[:200]
    if isinstance(data, dict):
        err = data.get("error", "falha desconhecida")
        extra = ""
        if data.get("line") is not None:
            extra = f" (linha {data['line']})"
        elif data.get("event_id"):
            extra = f" (event_id {data['event_id']})"
        return f"{err}{extra}"
    return "falha desconhecida"


def emit(args: argparse.Namespace) -> None:
    append_script = _find_append_script()
    if append_script is None:
        print("[AVISO] event log: append-event-log.py não encontrado", file=sys.stderr)
        return

    event = build_event(args)
    cmd = [sys.executable, str(append_script), "--stdin"]
    if args.log:
        cmd += ["--log", args.log]
    if args.dry_run:
        cmd += ["--dry-run"]

    try:
        proc = subprocess.run(
            cmd,
            input=json.dumps(event, ensure_ascii=False),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except Exception as exc:  # noqa: BLE001 - fail-open: qualquer falha vira aviso
        print(f"[AVISO] event log: {exc}", file=sys.stderr)
        return

    if proc.returncode != 0:
        print(f"[AVISO] event log: {_motivo(proc.stdout)}", file=sys.stderr)
        return

    mode = "dry-run" if args.dry_run else "appended"
    print(f"[OK] event log: {event['event_id']} {mode}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Emite evento do FSM em F_SYN no event log (fail-open: sempre exit 0)."
    )
    ap.add_argument("--event-type", default="fsyn", help="Tipo do evento (default: fsyn)")
    ap.add_argument("--status", default="done", help="Status sintetizado em F_SYN (default: done)")
    ap.add_argument("--scope-key", default="unspecified", help="Chave de escopo da entidade FSM")
    ap.add_argument("--evidence", default="", help="Evidência curta (opcional, truncada)")
    ap.add_argument("--dry-run", action="store_true", help="Valida e checa idempotência sem escrever")
    ap.add_argument("--log", default="", help="Caminho do JSONL (default do append-event-log.py)")
    args = ap.parse_args(argv)

    try:
        emit(args)
    except Exception as exc:  # noqa: BLE001 - fail-open garantido no topo
        print(f"[AVISO] event log: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
