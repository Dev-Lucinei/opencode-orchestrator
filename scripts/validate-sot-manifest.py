#!/usr/bin/env python3
"""Valida ou atualiza sot-manifest.json: existência, sha256, campos mínimos, papel e completude.

A-003/A-004 (D1 aprovado 2026-12-03): valida taxonomia de papéis, obrigatoriedade no manifesto
para SoT/normative-reference e completude de references/*.md (sots[] ou inventory[]).
"""
import argparse
import hashlib
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

REQUIRED_SOT = {"id", "path", "version", "role", "required_by", "sha256", "owner", "status"}
REQUIRED_INVENTORY = {"id", "path", "version", "role", "owner", "status", "sha256"}
ALLOWED_ROLES = {"SoT", "normative-reference", "guide", "template", "proposal-quarantined", "deprecated"}
MANIFEST_REQUIRED_ROLES = {"SoT", "normative-reference"}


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


def repo_root_from_manifest(mpath: Path) -> Path:
    if mpath.parent.name == "references":
        return mpath.parent.parent
    return mpath.parent


def validate_entry(entry: dict, required: set, mpath: Path, errors: list, label: str, update: bool) -> Path | None:
    sid = entry.get("id", "<no-id>")
    missing = required - set(entry)
    if missing:
        errors.append(f"{label}:{sid}: missing {sorted(missing)}")
        return None
    role = entry.get("role")
    if role not in ALLOWED_ROLES:
        errors.append(f"{label}:{sid}: invalid role {role!r}; allowed {sorted(ALLOWED_ROLES)}")
    p = resolve_sot_path(entry["path"], mpath)
    if not p.exists():
        errors.append(f"{label}:{sid}: MISSING {p}")
        return None
    actual = sha256(p)
    if update:
        entry["sha256"] = actual
    elif not entry.get("sha256") or entry["sha256"] != actual:
        errors.append(f"{label}:{sid}: sha256 mismatch expected={entry.get('sha256')} actual={actual}")
    return p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--update", action="store_true", help="Recalcula sha256 e last_verified_at")
    ap.add_argument("--skip-completeness", action="store_true", help="Pula checagem de completude de references/*.md (uso excepcional)")
    args = ap.parse_args()
    mpath = Path(args.manifest).expanduser().resolve()
    data = json.loads(mpath.read_text(encoding="utf-8"))
    errors = []
    seen_paths: set[str] = set()

    sots = data.get("sots", [])
    inventory = data.get("inventory", [])

    for s in sots:
        p = validate_entry(s, REQUIRED_SOT, mpath, errors, "sot", args.update)
        if p is not None:
            seen_paths.add(str(p.resolve()))

    for s in inventory:
        p = validate_entry(s, REQUIRED_INVENTORY, mpath, errors, "inventory", args.update)
        if p is not None:
            seen_paths.add(str(p.resolve()))
        role = s.get("role")
        if role in MANIFEST_REQUIRED_ROLES:
            errors.append(f"inventory:{s.get('id','<no-id>')}: role {role!r} requires entry in sots[], not inventory[]")

    # D1 completeness: every references/*.md must be classified in sots or inventory
    if not args.skip_completeness:
        root = repo_root_from_manifest(mpath)
        refs_dir = root / "references"
        if refs_dir.exists():
            for md in sorted(refs_dir.glob("*.md")):
                rmd = str(md.resolve())
                if rmd not in seen_paths:
                    errors.append(f"completeness: {md.relative_to(root)} not classified in sots[] or inventory[]")

    if args.update and not errors:
        data["last_verified_at"] = date.today().isoformat()
        data.setdefault("schema_version", "1.0")
        data["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        mpath.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"UPDATED {len(sots)} SoTs, {len(inventory)} inventory")
        return 0
    if errors:
        print("INVALID")
        for e in errors:
            print(f"- {e}")
        return 1
    print(f"OK {len(sots)} SoTs, {len(inventory)} inventory")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
