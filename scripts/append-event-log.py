#!/usr/bin/env python3
"""Append seguro para Event Log Geral repo-local (event-log.v1, S5).

Domínio separado do EXT registry. Stdlib-only, Python 3.8+.

Uso:
  python3 append-event-log.py --event /tmp/event.json [--log <path>] [--dry-run] [--strict]
  cat event.json | python3 append-event-log.py --stdin

Garantias: validação antes do lock, lock exclusivo, idempotência por event_id,
append atômico (write+flush+fsync), rejeição de log corrompido.
"""
from __future__ import annotations

import argparse
import fcntl
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any

DEFAULT_LOG = Path.home() / ".opencode" / "logs" / "event-log.v1.jsonl"


def _load_validator_module():
    here = Path(__file__).resolve().parent / "validate-event-log.py"
    candidates = [here, Path.home() / ".opencode" / "scripts" / "validate-event-log.py"]
    for p in candidates:
        if p.exists():
            spec = importlib.util.spec_from_file_location("validate_event_log", p)
            mod = importlib.util.module_from_spec(spec)
            assert spec and spec.loader
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            return mod
    raise RuntimeError("validate-event-log.py não encontrado (esperado ao lado do script ou em ~/.opencode/scripts)")


def load_event(args: argparse.Namespace) -> dict[str, Any]:
    if args.stdin:
        raw = sys.stdin.read()
    else:
        raw = Path(args.event).read_text(encoding="utf-8")
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise ValueError("evento deve ser objeto JSON")
    return obj


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Append seguro no Event Log Geral (S5).")
    ap.add_argument("--event", help="Arquivo JSON com evento")
    ap.add_argument("--stdin", action="store_true", help="Lê evento do stdin")
    ap.add_argument("--log", default=str(DEFAULT_LOG), help=f"Caminho do JSONL (default: {DEFAULT_LOG})")
    ap.add_argument("--dry-run", action="store_true", help="Valida e checa idempotência sem escrever")
    ap.add_argument("--strict", action="store_true", help="Validação strict (rejeita campos adicionais)")
    args = ap.parse_args(argv)

    if not args.stdin and not args.event:
        _emit({"ok": False, "error": "usage: informe --event ou --stdin"})
        return 2

    try:
        event = load_event(args)
    except Exception as e:
        _emit({"ok": False, "error": f"invalid_json:{e}"})
        return 1

    try:
        vmod = _load_validator_module()
    except Exception as e:
        _emit({"ok": False, "error": f"validator_unavailable:{e}"})
        return 2

    validation_errors = vmod.validate_event(event, 1, strict=bool(args.strict))
    if validation_errors:
        _emit(
            {
                "ok": False,
                "error": "validation_failed",
                "validation": {
                    "ok": False,
                    "errors": [e.__dict__ for e in validation_errors],
                    "strict": bool(args.strict),
                },
            }
        )
        return 1

    event_id = event.get("event_id")
    log_path = Path(args.log)
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        if not log_path.exists():
            log_path.write_text("", encoding="utf-8")
    except Exception as e:
        _emit({"ok": False, "error": f"log_path_error:{e}"})
        return 2

    try:
        with log_path.open("r+", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                lines = f.read().splitlines()
                for i, line in enumerate(lines, start=1):
                    if not line.strip():
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception as e:
                        _emit({"ok": False, "error": "malformed_existing_log", "line": i, "detail": str(e)})
                        return 1
                    if not isinstance(obj, dict):
                        _emit({"ok": False, "error": "malformed_existing_log", "line": i, "detail": "line is not JSON object"})
                        return 1
                    if obj.get("event_id") == event_id:
                        _emit({"ok": False, "error": "duplicate_event_id", "event_id": event_id, "line": i})
                        return 1

                if args.dry_run:
                    _emit({"ok": True, "dry_run": True, "event_id": event_id, "log": str(log_path)})
                    return 0

                f.seek(0, os.SEEK_END)
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except Exception as e:
        _emit({"ok": False, "error": f"append_error:{e}"})
        return 1

    _emit({"ok": True, "appended": True, "event_id": event_id, "log": str(log_path)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
