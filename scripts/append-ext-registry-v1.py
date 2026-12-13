#!/usr/bin/env python3
"""Append seguro para registry EXT v1 (append-only + validação strict + lock).

Uso:
  python3 append-ext-registry-v1.py --event /tmp/event.json [--registry <path>] [--dry-run] [--validator <path>]
  cat event.json | python3 append-ext-registry-v1.py --stdin [--validator <path>]
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def load_event(args: argparse.Namespace) -> dict:
    raw = sys.stdin.read() if args.stdin else Path(args.event).read_text(encoding="utf-8")
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise ValueError("evento deve ser objeto JSON")
    return obj


def resolve_validator(explicit: str | None) -> tuple[Path | None, list[str]]:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    opencode_home = os.environ.get("OPENCODE_HOME")
    if opencode_home:
        candidates.append(Path(opencode_home) / "scripts" / "validate-ext-registry.py")
    candidates.append(Path(__file__).resolve().parent / "validate-ext-registry.py")
    candidates.append(Path.home() / ".opencode" / "scripts" / "validate-ext-registry.py")

    seen: set[str] = set()
    tried: list[str] = []
    for candidate in candidates:
        key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        tried.append(key)
        if candidate.exists():
            return candidate, tried
    return None, tried


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--event")
    ap.add_argument("--stdin", action="store_true")
    ap.add_argument("--registry", default=str(Path.home() / ".agents/docs/external-consultations/registry.jsonl"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--validator", default=None, help="Path explícito para validate-ext-registry.py (opcional)")
    args = ap.parse_args()
    if not args.stdin and not args.event:
        print("ERRO: informe --event ou --stdin", file=sys.stderr)
        return 2

    try:
        event = load_event(args)
    except Exception as e:
        print(json.dumps({"ok": False, "error": f"invalid_json:{e}"}, ensure_ascii=False))
        return 1

    registry = Path(args.registry)
    registry.parent.mkdir(parents=True, exist_ok=True)
    if not registry.exists():
        registry.write_text("", encoding="utf-8")

    validator, tried = resolve_validator(args.validator)
    if validator is None:
        print(json.dumps({"ok": False, "error": "validator_not_found", "tried_paths": tried}, ensure_ascii=False))
        return 1

    # Validate candidate event in isolation (strict) before taking lock for append decision.
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
        tf.write(json.dumps(event, ensure_ascii=False) + "\n")
        tmp = tf.name
    try:
        proc = subprocess.run(
            [sys.executable, str(validator), "--input", tmp, "--strict"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        try:
            vres = json.loads(proc.stdout)
        except Exception:
            vres = {"ok": False, "raw": (proc.stdout.strip() or proc.stderr.strip())}
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass
    if not vres.get("ok"):
        print(json.dumps({"ok": False, "error": "validation_failed", "validation": vres}, ensure_ascii=False))
        return 1

    event_id = event.get("event_id")
    rid = event.get("id")
    rev = event.get("revision")

    with registry.open("r+", encoding="utf-8") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        try:
            lines = f.read().splitlines()
            seen_event = False
            seen_rev = False
            last_rev = None
            for i, line in enumerate(lines, start=1):
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except Exception as e:
                    print(json.dumps({"ok": False, "error": "malformed_existing_registry", "line": i, "detail": str(e)}, ensure_ascii=False))
                    return 1
                if not isinstance(obj, dict):
                    print(json.dumps({"ok": False, "error": "malformed_existing_registry", "line": i, "detail": "line is not JSON object"}, ensure_ascii=False))
                    return 1
                if obj.get("event_id") == event_id:
                    seen_event = True
                if obj.get("id") == rid and obj.get("revision") == rev:
                    seen_rev = True
                if obj.get("id") == rid and isinstance(obj.get("revision"), int):
                    last_rev = obj["revision"] if last_rev is None else max(last_rev, obj["revision"])

            if seen_event:
                print(json.dumps({"ok": False, "error": "duplicate_event_id", "event_id": event_id}, ensure_ascii=False))
                return 1
            if seen_rev:
                print(json.dumps({"ok": False, "error": "duplicate_id_revision", "id": rid, "revision": rev}, ensure_ascii=False))
                return 1
            if isinstance(last_rev, int) and isinstance(rev, int) and rev <= last_rev:
                print(json.dumps({"ok": False, "error": "non_monotonic_revision", "id": rid, "last_revision": last_rev, "revision": rev}, ensure_ascii=False))
                return 1

            if args.dry_run:
                print(json.dumps({"ok": True, "dry_run": True, "event_id": event_id, "id": rid, "revision": rev}, ensure_ascii=False))
                return 0

            f.seek(0, os.SEEK_END)
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        finally:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)

    print(json.dumps({"ok": True, "appended": True, "registry": str(registry), "event_id": event_id, "id": rid, "revision": rev}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
