"""Testes da CLI enforce-external-send-gates.py (Degrau B, enforcement local).

Exercita o script real via subprocess (sem shell=True), com artefatos em tmp_path.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "enforce-external-send-gates.py"


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _parse_json(stdout: str) -> dict:
    # Script emite um único objeto JSON por linha.
    line = stdout.strip().splitlines()[-1]
    return json.loads(line)


def _write_json(path: Path, obj: dict) -> Path:
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return path


# -------------------------
# preflight
# -------------------------


def test_preflight_missing_artifact_blocked(tmp_path: Path) -> None:
    missing = tmp_path / "nope.json"
    r = _run(["preflight", "--artifact", str(missing), "--max-age-seconds", "1800"])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["gate"] == "preflight"
    assert p["status"] == "blocked"
    assert p["artifact_path"] == str(missing)
    assert "ausente" in p["reason"].lower()
    assert isinstance(p.get("nextStep"), str) and p["nextStep"]


def test_preflight_invalid_json_blocked(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not-json", encoding="utf-8")
    r = _run(["preflight", "--artifact", str(bad), "--now", "2026-12-11T22:00:00Z"])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["status"] == "blocked"
    assert p["gate"] == "preflight"
    assert "json" in p["reason"].lower()


def test_preflight_connected_false_blocked(tmp_path: Path) -> None:
    art = _write_json(
        tmp_path / "preflight.json",
        {"connected": False, "captured_at": "2026-12-11T21:59:00Z"},
    )
    r = _run([
        "preflight", "--artifact", str(art),
        "--max-age-seconds", "1800", "--now", "2026-12-11T22:00:00Z",
    ])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["status"] == "blocked"
    assert p["connected"] is False
    assert "connected" in p["reason"].lower()


def test_preflight_connected_true_but_stale_blocked(tmp_path: Path) -> None:
    art = _write_json(
        tmp_path / "preflight.json",
        {"connected": True, "captured_at": "2026-12-11T20:00:00Z"},
    )
    # age = 2h = 7200s > 1800s
    r = _run([
        "preflight", "--artifact", str(art),
        "--max-age-seconds", "1800", "--now", "2026-12-11T22:00:00Z",
    ])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["status"] == "blocked"
    assert p["connected"] is True
    assert p["age_seconds"] == 7200
    assert p["max_age_seconds"] == 1800
    assert "stale" in p["reason"].lower() or "velho" in p["reason"].lower()


def test_preflight_connected_true_recent_pass(tmp_path: Path) -> None:
    art = _write_json(
        tmp_path / "preflight.json",
        {"connected": True, "captured_at": "2026-12-11T21:50:00Z", "pairingState": "connected"},
    )
    # age = 600s <= 1800s
    r = _run([
        "preflight", "--artifact", str(art),
        "--max-age-seconds", "1800", "--now", "2026-12-11T22:00:00Z",
    ])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True
    assert p["gate"] == "preflight"
    assert p["status"] == "pass"
    assert p["connected"] is True
    assert p["captured_at"] == "2026-12-11T21:50:00Z"
    assert p["age_seconds"] == 600
    assert p["max_age_seconds"] == 1800
    assert "nextStep" not in p


def test_preflight_pairing_state_present_but_not_connected_blocked(tmp_path: Path) -> None:
    art = _write_json(
        tmp_path / "preflight.json",
        {"connected": True, "captured_at": "2026-12-11T21:59:00Z", "pairingState": "disconnected"},
    )
    r = _run([
        "preflight", "--artifact", str(art),
        "--max-age-seconds", "1800", "--now", "2026-12-11T22:00:00Z",
    ])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["status"] == "blocked"
    assert "pairingstate" in p["reason"].lower()


# -------------------------
# hash
# -------------------------


def _sha256_bytes(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()


def test_hash_match_pass(tmp_path: Path) -> None:
    pkg = tmp_path / "pkg.md"
    content = b"conteudo exato aprovado\n"
    pkg.write_bytes(content)
    approved = _sha256_bytes(content)
    r = _run(["hash", "--package", str(pkg), "--approved-sha256", approved])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True
    assert p["gate"] == "hash"
    assert p["status"] == "pass"
    assert p["match"] is True
    assert p["approved_sha256"] == approved
    assert p["computed_sha256"] == approved
    assert p["package_path"] == str(pkg)
    assert "nextStep" not in p


def test_hash_mismatch_blocked_contains_both_hashes_and_reason(tmp_path: Path) -> None:
    pkg = tmp_path / "pkg.md"
    content = b"conteudo real"
    pkg.write_bytes(content)
    computed = _sha256_bytes(content)
    approved = "0" * 64
    r = _run(["hash", "--package", str(pkg), "--approved-sha256", approved])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["gate"] == "hash"
    assert p["status"] == "blocked"
    assert p["match"] is False
    assert p["approved_sha256"] == approved
    assert p["computed_sha256"] == computed
    # output contém approved+computed+motivo
    assert approved in r.stdout
    assert computed in r.stdout
    assert isinstance(p["reason"], str) and p["reason"]
    assert "mismatch" in p["reason"].lower()


def test_hash_package_missing_blocked(tmp_path: Path) -> None:
    missing = tmp_path / "missing.md"
    approved = "a" * 64
    r = _run(["hash", "--package", str(missing), "--approved-sha256", approved])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["status"] == "blocked"
    assert p["package_path"] == str(missing)
    assert p["approved_sha256"] == approved
    assert p["computed_sha256"] is None
    assert "ausente" in p["reason"].lower() or "arquivo" in p["reason"].lower()


def test_hash_invalid_approved_format_blocked(tmp_path: Path) -> None:
    pkg = tmp_path / "pkg.md"
    pkg.write_bytes(b"data")
    r = _run(["hash", "--package", str(pkg), "--approved-sha256", "NOT-A-HASH"])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["status"] == "blocked"
    assert p["approved_sha256"] == "NOT-A-HASH"
    assert p["computed_sha256"] is None
    assert "inválido" in p["reason"].lower() or "invalido" in p["reason"].lower()


def test_hash_includes_approval_record_when_provided(tmp_path: Path) -> None:
    pkg = tmp_path / "pkg.md"
    pkg.write_bytes(b"ok")
    approved = _sha256_bytes(b"ok")
    rec = tmp_path / "approval.json"
    r = _run([
        "hash", "--package", str(pkg),
        "--approved-sha256", approved,
        "--approval-record", str(rec),
    ])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True
    assert p["approval_record"] == str(rec)


# -------------------------
# approval (RC-B Gate Humano 1 vinculante)
# -------------------------

def _write_pkg(path: Path, content: bytes = b"conteudo exato aprovado\n") -> tuple[Path, str]:
    path.write_bytes(content)
    return path, _sha256_bytes(content)


def _approval_record(*, schema_version="1.0", decision="approved", approved_by="human.reviewer",
                     approved_at="2026-12-11T22:00:00Z", approved_sha256=None,
                     ext_id="EXT-20261211-deepseek-browser-automation-0001-rerun-local",
                     target="https://chat.deepseek.com/a/chat/s/test"):
    rec = {
        "schema_version": schema_version,
        "decision": decision,
        "approved_by": approved_by,
        "approved_at": approved_at,
        "approved_sha256": approved_sha256,
        "ext_id": ext_id,
        "target": target,
    }
    return rec


def test_approval_match_pass(tmp_path: Path) -> None:
    pkg, sha = _write_pkg(tmp_path / "pkg.md")
    rec = _write_json(tmp_path / "approval.json", _approval_record(approved_sha256=sha))
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True and p["gate"] == "approval" and p["status"] == "pass"
    assert p["match"] is True
    assert p["approved_sha256"] == sha and p["computed_sha256"] == sha
    assert p["approved_by"] == "human.reviewer"
    assert p["ext_id"].startswith("EXT-")


def test_approval_mismatch_blocked_shows_both_hashes(tmp_path: Path) -> None:
    pkg, computed = _write_pkg(tmp_path / "pkg.md", b"conteudo real")
    approved = "0" * 64
    rec = _write_json(tmp_path / "approval.json", _approval_record(approved_sha256=approved))
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and p["gate"] == "approval" and p["status"] == "blocked"
    assert p["match"] is False
    assert p["approved_sha256"] == approved
    assert p["computed_sha256"] == computed
    assert approved in r.stdout and computed in r.stdout
    assert "mismatch" in p["reason"].lower()


def test_approval_record_missing_blocked(tmp_path: Path) -> None:
    pkg, sha = _write_pkg(tmp_path / "pkg.md")
    missing = tmp_path / "missing.json"
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "approval", "--package", str(pkg), "--approval-record", str(missing)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and p["status"] == "blocked"
    assert "ausente" in p["reason"].lower()


def test_approval_decision_not_approved_blocked(tmp_path: Path) -> None:
    pkg, sha = _write_pkg(tmp_path / "pkg.md")
    rec = _write_json(tmp_path / "approval.json", _approval_record(approved_sha256=sha, decision="rejected"))
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and p["status"] == "blocked"
    assert "decision" in p["reason"].lower()


def test_approval_approved_by_empty_blocked(tmp_path: Path) -> None:
    pkg, sha = _write_pkg(tmp_path / "pkg.md")
    rec = _write_json(tmp_path / "approval.json", _approval_record(approved_sha256=sha, approved_by=""))
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "approved_by" in p["reason"]


def test_approval_ext_id_divergent_blocked(tmp_path: Path) -> None:
    pkg, sha = _write_pkg(tmp_path / "pkg.md")
    rec = _write_json(tmp_path / "approval.json", _approval_record(approved_sha256=sha, ext_id="EXT-OTHER"))
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "approval", "--package", str(pkg), "--approval-record", str(rec),
              "--expected-ext-id", "EXT-EXPECTED"])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and p["status"] == "blocked"
    assert "ext_id" in p["reason"].lower()


# -------------------------
# plan-gate (RC-C)
# -------------------------

def _plan_record(*, schema_version="1.0", decision="approved", approved_by="human.reviewer",
                 approved_at="2026-12-11T22:00:00Z", plan_id="PLAN-001", scope="external-send"):
    return {
        "schema_version": schema_version,
        "decision": decision,
        "approved_by": approved_by,
        "approved_at": approved_at,
        "plan_id": plan_id,
        "scope": scope,
    }


def test_plan_gate_approved_valid_pass(tmp_path: Path) -> None:
    rec = _write_json(tmp_path / "plan.json", _plan_record())
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(rec)])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True and p["gate"] == "plan_gate" and p["status"] == "pass"
    assert p["plan_id"] == "PLAN-001" and p["approved_by"] == "human.reviewer" and p["scope"] == "external-send"


def test_plan_gate_missing_blocked(tmp_path: Path) -> None:
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(tmp_path / "nope.json")])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and p["status"] == "blocked"
    assert "ausente" in p["reason"].lower()


def test_plan_gate_not_approved_blocked(tmp_path: Path) -> None:
    rec = _write_json(tmp_path / "plan.json", _plan_record(decision="pending"))
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(rec)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "decision" in p["reason"].lower()


def test_plan_gate_missing_field_blocked(tmp_path: Path) -> None:
    rec = _write_json(tmp_path / "plan.json", _plan_record(plan_id=""))
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(rec)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "plan_id" in p["reason"]


def test_plan_gate_scope_divergent_blocked(tmp_path: Path) -> None:
    rec = _write_json(tmp_path / "plan.json", _plan_record(scope="other"))
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(rec), "--required-scope", "external-send"])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "scope" in p["reason"].lower()


def test_plan_gate_schema_version_empty_blocked(tmp_path: Path) -> None:
    rec = _write_json(tmp_path / "plan.json", _plan_record(schema_version=""))
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(rec)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "schema_version" in p["reason"]


def test_plan_gate_approved_by_missing_blocked(tmp_path: Path) -> None:
    record = {k: v for k, v in _plan_record().items() if k != "approved_by"}
    rec = _write_json(tmp_path / "plan.json", record)
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(rec)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "approved_by" in p["reason"]


def test_plan_gate_approved_at_invalid_blocked(tmp_path: Path) -> None:
    rec = _write_json(tmp_path / "plan.json", _plan_record(approved_at="not-a-date"))
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(rec)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "approved_at" in p["reason"]


def test_plan_gate_max_age_expired_blocked(tmp_path: Path) -> None:
    rec = _write_json(tmp_path / "plan.json", _plan_record())
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(rec),
              "--max-age-seconds", "1800", "--now", "2026-12-11T23:00:00Z"])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "stale" in p["reason"].lower()


def test_plan_gate_max_age_invalid_blocked(tmp_path: Path) -> None:
    rec = _write_json(tmp_path / "plan.json", _plan_record())
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(rec),
              "--max-age-seconds", "-1"])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "max_age_seconds" in p["reason"]


def test_plan_gate_invalid_json_blocked(tmp_path: Path) -> None:
    bad = tmp_path / "plan.json"
    bad.write_text("{not-json", encoding="utf-8")
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(bad)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "inválido" in p["reason"].lower()


def test_plan_gate_scope_missing_blocked(tmp_path: Path) -> None:
    record = {k: v for k, v in _plan_record().items() if k != "scope"}
    rec = _write_json(tmp_path / "plan.json", record)
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "plan-gate", "--record", str(rec)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "scope" in p["reason"].lower()


# -------------------------
# fingerprint (RC-B suporte anti-duplicata)
# -------------------------

def test_fingerprint_one_match_pass(tmp_path: Path) -> None:
    pre = _write_json(tmp_path / "pre.json", {"package_sha256": "a" * 64, "fingerprint": "fp-123"})
    post = _write_json(tmp_path / "post.json", {"user_messages": [{"fingerprint": "fp-123"}], "assistant_messages_count": 1})
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "fingerprint", "--pre", str(pre), "--post", str(post)])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True and p["gate"] == "fingerprint" and p["status"] == "pass"
    assert p["match_count"] == 1


def test_fingerprint_zero_match_blocked_send_unconfirmed(tmp_path: Path) -> None:
    pre = _write_json(tmp_path / "pre.json", {"package_sha256": "a" * 64, "fingerprint": "fp-123"})
    post = _write_json(tmp_path / "post.json", {"user_messages": [{"fingerprint": "other"}]})
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "fingerprint", "--pre", str(pre), "--post", str(post)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and p["status"] == "blocked"
    assert p["reason"].startswith("send_unconfirmed")
    assert p["match_count"] == 0


def test_fingerprint_duplicate_blocked(tmp_path: Path) -> None:
    pre = _write_json(tmp_path / "pre.json", {"package_sha256": "a" * 64, "fingerprint": "fp-123"})
    post = _write_json(tmp_path / "post.json", {"user_messages": [{"fingerprint": "fp-123"}, {"sha256": "fp-123"}]})
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "fingerprint", "--pre", str(pre), "--post", str(post)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and p["status"] == "blocked"
    assert p["reason"].startswith("duplicate_risk")
    assert p["match_count"] == 2


# -------------------------
# bundle (evidência mínima)
# -------------------------

def _make_bundle_dir(d: Path, *, with_response: bool = False) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    (d / "preflight-send.raw.json").write_text("{}", encoding="utf-8")
    (d / "navigate-target.json").write_text("{}", encoding="utf-8")
    (d / "snapshot-pre.json").write_text("{}", encoding="utf-8")
    (d / "eval-pre.json").write_text("{}", encoding="utf-8")
    (d / "close.json").write_text("{}", encoding="utf-8")
    (d / "evidence.json").write_text("{}", encoding="utf-8")
    (d / "rerun.md").write_text("# rerun\n", encoding="utf-8")
    if with_response:
        (d / "package.exact.md").write_text("pkg", encoding="utf-8")
        (d / "response.raw.md").write_text("resp", encoding="utf-8")
        (d / "sha256.txt").write_text("abc\n", encoding="utf-8")
    return d


def test_bundle_complete_pass(tmp_path: Path) -> None:
    d = _make_bundle_dir(tmp_path / "b")
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "bundle", "--dir", str(d)])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True and p["gate"] == "bundle" and p["status"] == "pass"
    assert p["missing"] == []


def test_bundle_missing_evidence_json_blocked(tmp_path: Path) -> None:
    d = _make_bundle_dir(tmp_path / "b")
    (d / "evidence.json").unlink()
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "bundle", "--dir", str(d)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and p["status"] == "blocked"
    assert "evidence.json" in p["missing"]


def test_bundle_require_response_missing_response_blocked(tmp_path: Path) -> None:
    d = _make_bundle_dir(tmp_path / "b", with_response=False)
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "bundle", "--dir", str(d), "--require-response"])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "response.raw.md" in p["missing"]


# -------------------------
# retry-guard (RC-A)
# -------------------------

def test_retry_guard_submit_performed_without_reapproval_blocked(tmp_path: Path) -> None:
    st = _write_json(tmp_path / "state.json", {"submit_performed": True, "human_reapproval": False, "attempt": 1})
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "retry-guard", "--state", str(st)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and p["gate"] == "retry_guard"
    assert "reaprovação" in p["reason"].lower() or "reaprovacao" in p["reason"].lower()


def test_retry_guard_attempt_gt1_without_reapproval_blocked(tmp_path: Path) -> None:
    st = _write_json(tmp_path / "state.json", {"submit_performed": False, "human_reapproval": False, "attempt": 2})
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "retry-guard", "--state", str(st)])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and "attempt" in p["reason"].lower()


def test_retry_guard_pre_submit_attempt1_pass(tmp_path: Path) -> None:
    st = _write_json(tmp_path / "state.json", {"submit_performed": False, "human_reapproval": False, "attempt": 1})
    r = _run(["--telemetry-log", str(tmp_path / "t.jsonl"), "retry-guard", "--state", str(st)])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True and p["status"] == "pass"


# -------------------------
# telemetria (RC-D)
# -------------------------

def test_telemetry_jsonl_created_and_contains_fields(tmp_path: Path) -> None:
    pkg, sha = _write_pkg(tmp_path / "pkg.md")
    tlog = tmp_path / "events.jsonl"
    r = _run(["--telemetry-log", str(tlog), "hash", "--package", str(pkg), "--approved-sha256", sha])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["telemetry_log"] == str(tlog)
    assert tlog.exists()
    lines = tlog.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    ev = json.loads(lines[0])
    for k in ("ts", "gate", "status", "reason", "exit_code", "argv", "cwd", "pid"):
        assert k in ev
    assert ev["gate"] == "hash"
    assert ev["status"] == "pass"
    assert ev["exit_code"] == 0
    assert isinstance(ev["argv"], list)


def test_telemetry_appends_on_blocked(tmp_path: Path) -> None:
    tlog = tmp_path / "events.jsonl"
    missing = tmp_path / "nope.json"
    r = _run(["--telemetry-log", str(tlog), "preflight", "--artifact", str(missing)])
    assert r.returncode == 2
    p = _parse_json(r.stdout)
    assert p["telemetry_log"] == str(tlog)
    ev = json.loads(tlog.read_text(encoding="utf-8").strip().splitlines()[-1])
    assert ev["gate"] == "preflight" and ev["status"] == "blocked" and ev["exit_code"] == 2


# -------------------------
# determinismo / rerun (critério 4)
# -------------------------

def _normalize_payload(p: dict) -> dict:
    # Remove campos voláteis de ambiente; decisão/gate devem ser estáveis.
    q = dict(p)
    q.pop("telemetry_log", None)
    q.pop("telemetry_error", None)
    return q


def test_deterministic_rerun_same_input_same_decision_hash(tmp_path: Path) -> None:
    pkg = tmp_path / "pkg.md"
    pkg.write_bytes(b"conteudo real")
    computed = _sha256_bytes(b"conteudo real")
    approved = "0" * 64
    args = ["--telemetry-log", str(tmp_path / "t.jsonl"), "hash", "--package", str(pkg), "--approved-sha256", approved]
    r1 = _run(args)
    r2 = _run(args)
    assert r1.returncode == 2 and r2.returncode == 2
    p1 = _normalize_payload(_parse_json(r1.stdout))
    p2 = _normalize_payload(_parse_json(r2.stdout))
    assert p1 == p2
    assert p1["approved_sha256"] == approved
    assert p1["computed_sha256"] == computed
    assert p1["match"] is False


def test_deterministic_rerun_same_input_same_decision_preflight(tmp_path: Path) -> None:
    art = _write_json(tmp_path / "preflight.json", {"connected": True, "captured_at": "2026-12-11T21:50:00Z"})
    args = ["--telemetry-log", str(tmp_path / "t.jsonl"), "preflight", "--artifact", str(art),
            "--max-age-seconds", "1800", "--now", "2026-12-11T22:00:00Z"]
    r1 = _run(args)
    r2 = _run(args)
    assert r1.returncode == 0 and r2.returncode == 0
    p1 = _normalize_payload(_parse_json(r1.stdout))
    p2 = _normalize_payload(_parse_json(r2.stdout))
    assert p1 == p2
    assert p1["age_seconds"] == 600


# -------------------------
# replay incidente real (quando artefatos existem)
# -------------------------

REAL_PREFLIGHT = Path("/tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/preflight-send.raw.json")
REAL_PACKAGE = Path("/tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/package.exact.md")
REAL_APPROVED_HASH = "0c44b262913d5bb599d39162995c827bf0e981e0504aa29a0e7cf65980593a9e"
REAL_WRONG_HASH = "d40821" + "0" * 58  # prefixo do incidente; hash inválido/errado representativo


def test_replay_real_preflight_connected_pass() -> None:
    if not REAL_PREFLIGHT.exists():
        import pytest
        pytest.skip("artefato real de preflight ausente no ambiente")
    r = _run(["preflight", "--artifact", str(REAL_PREFLIGHT),
              "--max-age-seconds", "999999999", "--now", "2026-12-12T01:50:00Z"])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True and p["status"] == "pass" and p["connected"] is True


def test_replay_real_hash_mismatch_blocks() -> None:
    if not REAL_PACKAGE.exists():
        import pytest
        pytest.skip("pacote real ausente no ambiente")
    # usa hash errado (d40821...) para simular incidente de mismatch
    wrong = "d40821" + "a" * 58
    r = _run(["hash", "--package", str(REAL_PACKAGE), "--approved-sha256", wrong])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False and p["status"] == "blocked"
    assert p["approved_sha256"] == wrong
    assert p["computed_sha256"] == REAL_APPROVED_HASH
    assert p["match"] is False


def test_replay_real_hash_match_pass() -> None:
    if not REAL_PACKAGE.exists():
        import pytest
        pytest.skip("pacote real ausente no ambiente")
    r = _run(["hash", "--package", str(REAL_PACKAGE), "--approved-sha256", REAL_APPROVED_HASH])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True and p["status"] == "pass" and p["match"] is True
    assert p["computed_sha256"] == REAL_APPROVED_HASH
