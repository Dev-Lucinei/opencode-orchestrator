#!/usr/bin/env python3
"""Valida ou atualiza sot-manifest.json: existência, sha256, campos mínimos."""
import argparse
import hashlib
import json
import os
from datetime import date
from pathlib import Path

REQUIRED = {"id", "path", "version", "role", "required_by", "sha256", "owner", "status"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve_sot_path(raw: str, mpath: Path) -> Path:
    """Resolve caminho de SoT com expandvars/expanduser e raiz do repo."""
    expanded = os.path.expandvars(raw)
    p = Path(expanded).expanduser()
    if p.is_absolute():
        return p
    # Manifesto em references/ => raiz do repo é mpath.parent.parent
    if mpath.parent.name == "references":
        repo_root = mpath.parent.parent
    else:
        repo_root = mpath.parent
    return (repo_root / p).resolve()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--update", action="store_true", help="Recalcula sha256 e last_verified_at")
    args = ap.parse_args()
    mpath = Path(args.manifest).expanduser().resolve()
    data = json.loads(mpath.read_text(encoding="utf-8"))
    errors = []
    for s in data.get("sots", []):
        missing = REQUIRED - set(s)
        if missing:
            errors.append(f"{s.get('id','<no-id>')}: missing {sorted(missing)}")
            continue
        p = resolve_sot_path(s["path"], mpath)
        if not p.exists():
            errors.append(f"{s['id']}: MISSING {p}")
            continue
        actual = sha256(p)
        if args.update:
            s["sha256"] = actual
        elif not s["sha256"] or s["sha256"] != actual:
            errors.append(f"{s['id']}: sha256 mismatch expected={s['sha256']} actual={actual}")
    if args.update and not errors:
        data["last_verified_at"] = date.today().isoformat()
        data.setdefault("schema_version", "1.0")
        from datetime import datetime, timezone
        data["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        mpath.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"UPDATED {len(data.get('sots', []))} SoTs")
        return 0
    if errors:
        print("INVALID")
        for e in errors:
            print(f"- {e}")
        return 1
    print(f"OK {len(data.get('sots', []))} SoTs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
