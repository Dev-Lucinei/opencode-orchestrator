"""Testes para scripts/validate-sot-manifest.py."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "validate-sot-manifest.py"


def load_mod():
    import importlib.util

    spec = importlib.util.spec_from_file_location("validate_sot_manifest", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return load_mod()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_manifest(tmp_path: Path, sots: list[dict], inventory: list[dict] | None = None) -> Path:
    mpath = tmp_path / "references" / "sot-manifest.json"
    mpath.parent.mkdir(parents=True, exist_ok=True)
    data = {"schema_version": "1.0", "sots": sots, "last_verified_at": "2026-01-01"}
    if inventory is not None:
        data["inventory"] = inventory
    mpath.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return mpath


def make_sot_entry(tmp_path: Path, *, sot_id="sot1", content="conteudo", sha="CORRECT", rel_path="references/sot1.md"):
    sot_path = tmp_path / rel_path
    sot_path.parent.mkdir(parents=True, exist_ok=True)
    sot_path.write_text(content, encoding="utf-8")
    digest = sha256_bytes(content.encode("utf-8")) if sha == "CORRECT" else sha
    return {
        "id": sot_id,
        "path": rel_path,
        "version": "v1",
        "role": "SoT",
        "required_by": ["x.md §1"],
        "sha256": digest,
        "owner": "orch",
        "status": "active",
    }


def run_cli(manifest: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--manifest", str(manifest), *extra],
        capture_output=True,
        text=True,
        check=False,
    )


def test_sha256_function(mod, tmp_path):
    p = tmp_path / "f.txt"
    p.write_bytes(b"abc")
    assert mod.sha256(p) == hashlib.sha256(b"abc").hexdigest()


def test_resolve_sot_path_relative_to_repo_root(mod, tmp_path):
    mpath = tmp_path / "references" / "sot-manifest.json"
    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text("{}", encoding="utf-8")
    resolved = mod.resolve_sot_path("references/foo.md", mpath)
    assert resolved == (tmp_path / "references" / "foo.md").resolve()


def test_cli_valid_manifest(tmp_path):
    entry = make_sot_entry(tmp_path)
    mpath = make_manifest(tmp_path, [entry])
    r = run_cli(mpath)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK 1 SoTs" in r.stdout


def test_cli_missing_file(tmp_path):
    entry = make_sot_entry(tmp_path)
    # remove the referenced file
    (tmp_path / "references" / "sot1.md").unlink()
    mpath = make_manifest(tmp_path, [entry])
    r = run_cli(mpath)
    assert r.returncode == 1
    assert "INVALID" in r.stdout
    assert "MISSING" in r.stdout


def test_cli_sha256_mismatch(tmp_path):
    entry = make_sot_entry(tmp_path, sha="0" * 64)
    mpath = make_manifest(tmp_path, [entry])
    r = run_cli(mpath)
    assert r.returncode == 1
    assert "sha256 mismatch" in r.stdout


def test_cli_empty_sha256_is_invalid(tmp_path):
    entry = make_sot_entry(tmp_path, sha="")
    mpath = make_manifest(tmp_path, [entry])
    r = run_cli(mpath)
    assert r.returncode == 1
    assert "sha256 mismatch" in r.stdout


def test_cli_invalid_json(tmp_path):
    mpath = tmp_path / "bad.json"
    mpath.write_text("{not json", encoding="utf-8")
    r = run_cli(mpath)
    assert r.returncode != 0
    # json.loads raises; script exits with traceback/nonzero
    assert r.returncode == 1 or "JSON" in r.stderr or "json" in r.stderr


def test_cli_missing_required_fields(tmp_path):
    entry = make_sot_entry(tmp_path)
    del entry["owner"]
    mpath = make_manifest(tmp_path, [entry])
    r = run_cli(mpath)
    assert r.returncode == 1
    assert "missing" in r.stdout
    assert "owner" in r.stdout


def test_cli_update_recalculates_sha(tmp_path):
    entry = make_sot_entry(tmp_path, sha="0" * 64)
    mpath = make_manifest(tmp_path, [entry])
    r = run_cli(mpath, "--update")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "UPDATED" in r.stdout
    data = json.loads(mpath.read_text(encoding="utf-8"))
    actual = sha256_bytes(b"conteudo")
    assert data["sots"][0]["sha256"] == actual
    assert data["last_verified_at"]


def make_inventory_entry(tmp_path: Path, *, inv_id="tmpl1", content="tmpl", role="template", rel_path="references/tmpl1.md"):
    p = tmp_path / rel_path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return {
        "id": inv_id,
        "path": rel_path,
        "version": "v1",
        "role": role,
        "sha256": sha256_bytes(content.encode("utf-8")),
        "owner": "orch",
        "status": "active",
    }


def test_cli_invalid_role_rejected(tmp_path):
    entry = make_sot_entry(tmp_path)
    entry["role"] = "invalid-role"
    mpath = make_manifest(tmp_path, [entry])
    r = run_cli(mpath)
    assert r.returncode == 1
    assert "invalid role" in r.stdout


def test_cli_completeness_fails_for_unclassified_md(tmp_path):
    entry = make_sot_entry(tmp_path)
    mpath = make_manifest(tmp_path, [entry])
    # create an extra .md in references not classified
    (tmp_path / "references" / "extra.md").write_text("x", encoding="utf-8")
    r = run_cli(mpath)
    assert r.returncode == 1
    assert "completeness" in r.stdout
    assert "extra.md" in r.stdout


def test_cli_completeness_passes_with_inventory(tmp_path):
    entry = make_sot_entry(tmp_path)
    inv = make_inventory_entry(tmp_path, inv_id="extra", content="x", rel_path="references/extra.md")
    mpath = make_manifest(tmp_path, [entry], inventory=[inv])
    r = run_cli(mpath)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK 1 SoTs, 1 inventory" in r.stdout


def test_cli_inventory_manifest_required_role_rejected(tmp_path):
    entry = make_sot_entry(tmp_path)
    inv = make_inventory_entry(tmp_path, inv_id="bad", content="x", role="SoT", rel_path="references/bad.md")
    mpath = make_manifest(tmp_path, [entry], inventory=[inv])
    r = run_cli(mpath)
    assert r.returncode == 1
    assert "requires entry in sots[]" in r.stdout


def test_cli_skip_completeness_allows_unclassified(tmp_path):
    entry = make_sot_entry(tmp_path)
    mpath = make_manifest(tmp_path, [entry])
    (tmp_path / "references" / "extra.md").write_text("x", encoding="utf-8")
    r = run_cli(mpath, "--skip-completeness")
    assert r.returncode == 0, r.stdout + r.stderr
