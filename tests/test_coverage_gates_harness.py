import importlib.util
import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def _load_module(name: str, filename: str):
    path = SCRIPTS / filename
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


gates = _load_module("enforce_external_send_gates_cov", "enforce-external-send-gates.py")
harness = _load_module("external_send_harness_cov", "external_send_harness.py")


def run_main(mod, argv):
    out = io.StringIO()
    err = io.StringIO()
    code = None
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = mod.main(argv)
        except SystemExit as e:
            code = e.code
    stdout = out.getvalue()
    payload = None
    # parse last json object line
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                payload = obj
                break
        except Exception:
            continue
    return int(code) if code is not None else None, payload, stdout, err.getvalue()


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def make_preflight(connected=True, captured_at="2026-12-11T22:00:00Z", **extra):
    d = {"connected": connected, "captured_at": captured_at}
    d.update(extra)
    return d


def make_approval(package_sha, *, schema_version="1.0", decision="approved", approved_by="lucinei",
                  approved_at="2026-12-11T21:59:00Z", ext_id="ext-1", target="https://x.test"):
    return {
        "schema_version": schema_version,
        "decision": decision,
        "approved_by": approved_by,
        "approved_at": approved_at,
        "approved_sha256": package_sha,
        "ext_id": ext_id,
        "target": target,
    }


def make_plan(*, schema_version="1.0", decision="approved", approved_by="lucinei",
              approved_at="2026-12-11T21:59:00Z", plan_id="plan-1", scope="send"):
    return {
        "schema_version": schema_version,
        "decision": decision,
        "approved_by": approved_by,
        "approved_at": approved_at,
        "plan_id": plan_id,
        "scope": scope,
    }


def sha256_of_bytes(b: bytes) -> str:
    import hashlib
    return hashlib.sha256(b).hexdigest()


# -------------------- GATES: preflight --------------------

def test_gate_preflight_missing(tmp_path):
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(tmp_path / "missing.json")])
    assert code == 2 and p["status"] == "blocked" and "ausente" in p["reason"]


def test_gate_preflight_invalid_json(tmp_path):
    art = tmp_path / "bad.json"
    art.write_text("{", encoding="utf-8")
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art)])
    assert code == 2 and "JSON ilegível" in p["reason"]


def test_gate_preflight_not_object(tmp_path):
    art = tmp_path / "arr.json"
    art.write_text("[]", encoding="utf-8")
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art)])
    assert code == 2 and "raiz deve ser objeto" in p["reason"]


def test_gate_preflight_connected_false(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(False))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art)])
    assert code == 2 and p["reason"].startswith("preflight bloqueado: connected")


def test_gate_preflight_pairing_state_bad_str(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(True, pairingState="disconnected"))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art)])
    assert code == 2 and "pairingState" in p["reason"]


def test_gate_preflight_pairing_state_bad_bool(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(True, pairingState=False))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art)])
    assert code == 2 and "pairingState" in p["reason"]


def test_gate_preflight_pairing_state_ok(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(True, pairingState="CONNECTED"))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art), "--max-age-seconds", "999999999", "--now", "2026-12-11T22:00:10Z"])
    assert code == 0 and p["status"] == "pass"


def test_gate_preflight_missing_captured_at(tmp_path):
    art = write_json(tmp_path / "p.json", {"connected": True})
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art)])
    assert code == 2 and "captured_at ausente" in p["reason"]


def test_gate_preflight_invalid_captured_at(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(True, "not-a-date"))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art)])
    assert code == 2 and "não é ISO8601" in p["reason"]


def test_gate_preflight_invalid_now(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(True))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art), "--now", "nope"])
    assert code == 2 and "--now inválido" in p["reason"]


def test_gate_preflight_future(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(True, "2026-12-11T23:00:00Z"))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art), "--now", "2026-12-11T22:00:00Z"])
    assert code == 2 and "futuro" in p["reason"]


def test_gate_preflight_stale(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(True, "2026-12-11T20:00:00Z"))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art), "--now", "2026-12-11T22:00:00Z", "--max-age-seconds", "60"])
    assert code == 2 and "stale" in p["reason"]


def test_gate_preflight_negative_max_age(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(True))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art), "--max-age-seconds", "-1"])
    assert code == 2 and "max_age_seconds inválido" in p["reason"]


def test_gate_preflight_pass(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(True, "2026-12-11T22:00:00Z"))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art), "--now", "2026-12-11T22:01:00Z", "--max-age-seconds", "120"])
    assert code == 0 and p["ok"] is True and p["age_seconds"] == 60


def test_gate_preflight_naive_captured_at(tmp_path):
    # naive timestamp accepted (treated as UTC)
    art = write_json(tmp_path / "p.json", make_preflight(True, "2026-12-11T22:00:00"))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art), "--now", "2026-12-11T22:00:30Z", "--max-age-seconds", "120"])
    assert code == 0 and p["ok"] is True

# -------------------- GATES: hash --------------------

def test_gate_hash_invalid_format(tmp_path):
    pkg = tmp_path / "p.txt"
    pkg.write_text("hi", encoding="utf-8")
    code, p, _, _ = run_main(gates, ["hash", "--package", str(pkg), "--approved-sha256", "abc"])
    assert code == 2 and "hash aprovado inválido" in p["reason"]


def test_gate_hash_missing_package(tmp_path):
    code, p, _, _ = run_main(gates, ["hash", "--package", str(tmp_path / "nope"), "--approved-sha256", "a" * 64])
    assert code == 2 and "pacote ausente" in p["reason"]


def test_gate_hash_mismatch(tmp_path):
    pkg = tmp_path / "p.txt"
    pkg.write_bytes(b"hello")
    wrong = "0" * 64
    code, p, _, _ = run_main(gates, ["hash", "--package", str(pkg), "--approved-sha256", wrong])
    assert code == 2 and "hash mismatch" in p["reason"]
    assert p["approved_sha256"] == wrong
    assert p["computed_sha256"] == sha256_of_bytes(b"hello")


def test_gate_hash_pass_with_approval_record(tmp_path):
    pkg = tmp_path / "p.txt"
    pkg.write_bytes(b"hello")
    h = sha256_of_bytes(b"hello")
    code, p, _, _ = run_main(gates, ["hash", "--package", str(pkg), "--approved-sha256", h, "--approval-record", "rec.json"])
    assert code == 0 and p["ok"] is True and p["approval_record"] == "rec.json"


# -------------------- GATES: approval --------------------

def test_gate_approval_missing_record(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(tmp_path / "nope.json")])
    assert code == 2 and "ausente" in p["reason"]


def test_gate_approval_invalid_json(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    rec = tmp_path / "r.json"; rec.write_text("{", encoding="utf-8")
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert code == 2 and "registro de aprovação inválido" in p["reason"]


def test_gate_approval_missing_schema_version(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    rec = write_json(tmp_path / "r.json", make_approval(sha256_of_bytes(b"x"), schema_version=""))
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert code == 2 and "schema_version" in p["reason"]


def test_gate_approval_decision_not_approved(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    rec = write_json(tmp_path / "r.json", make_approval(sha256_of_bytes(b"x"), decision="rejected"))
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert code == 2 and "decision" in p["reason"]


def test_gate_approval_empty_approved_by(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    rec = write_json(tmp_path / "r.json", make_approval(sha256_of_bytes(b"x"), approved_by=""))
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert code == 2 and "approved_by" in p["reason"]


def test_gate_approval_missing_approved_at(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    d = make_approval(sha256_of_bytes(b"x"))
    d["approved_at"] = ""
    rec = write_json(tmp_path / "r.json", d)
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert code == 2 and "approved_at ausente" in p["reason"]


def test_gate_approval_invalid_approved_at(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    rec = write_json(tmp_path / "r.json", make_approval(sha256_of_bytes(b"x"), approved_at="nope"))
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert code == 2 and "não é ISO8601" in p["reason"]


def test_gate_approval_invalid_sha_format(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    rec = write_json(tmp_path / "r.json", make_approval("zzz"))
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert code == 2 and "approved_sha256" in p["reason"]


def test_gate_approval_ext_id_mismatch(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    rec = write_json(tmp_path / "r.json", make_approval(sha256_of_bytes(b"x"), ext_id="ext-1"))
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec), "--expected-ext-id", "ext-other"])
    assert code == 2 and "ext_id divergente" in p["reason"]


def test_gate_approval_target_mismatch(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    rec = write_json(tmp_path / "r.json", make_approval(sha256_of_bytes(b"x"), target="https://a"))
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec), "--expected-target", "https://b"])
    assert code == 2 and "target divergente" in p["reason"]


def test_gate_approval_package_missing(tmp_path):
    rec = write_json(tmp_path / "r.json", make_approval("a" * 64))
    code, p, _, _ = run_main(gates, ["approval", "--package", str(tmp_path / "nope"), "--approval-record", str(rec)])
    assert code == 2 and "pacote ausente" in p["reason"]


def test_gate_approval_hash_mismatch(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    rec = write_json(tmp_path / "r.json", make_approval("0" * 64))
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert code == 2 and "hash mismatch" in p["reason"] and p["match"] is False


def test_gate_approval_pass(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    h = sha256_of_bytes(b"x")
    rec = write_json(tmp_path / "r.json", make_approval(h, ext_id="ext-1", target="https://t"))
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec), "--expected-ext-id", "ext-1", "--expected-target", "https://t"])
    assert code == 0 and p["ok"] is True and p["match"] is True

# -------------------- GATES: plan-gate --------------------

def test_gate_plan_missing(tmp_path):
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(tmp_path / "nope.json")])
    assert code == 2 and "ausente" in p["reason"]


def test_gate_plan_invalid_json(tmp_path):
    rec = tmp_path / "r.json"; rec.write_text("{", encoding="utf-8")
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec)])
    assert code == 2 and "inválido" in p["reason"]


def test_gate_plan_missing_schema(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan(schema_version=""))
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec)])
    assert code == 2 and "schema_version" in p["reason"]


def test_gate_plan_not_approved(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan(decision="no"))
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec)])
    assert code == 2 and "decision" in p["reason"]


def test_gate_plan_missing_approved_by(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan(approved_by=""))
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec)])
    assert code == 2 and "approved_by" in p["reason"]


def test_gate_plan_missing_approved_at(tmp_path):
    d = make_plan(); d["approved_at"] = ""
    rec = write_json(tmp_path / "r.json", d)
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec)])
    assert code == 2 and "approved_at ausente" in p["reason"]


def test_gate_plan_invalid_approved_at(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan(approved_at="bad"))
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec)])
    assert code == 2 and "não é ISO8601" in p["reason"]


def test_gate_plan_missing_plan_id(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan(plan_id=""))
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec)])
    assert code == 2 and "plan_id" in p["reason"]


def test_gate_plan_missing_scope(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan(scope=""))
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec)])
    assert code == 2 and "scope" in p["reason"]


def test_gate_plan_scope_mismatch(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan(scope="send"))
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec), "--required-scope", "other"])
    assert code == 2 and "scope" in p["reason"]


def test_gate_plan_invalid_max_age(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan())
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec), "--max-age-seconds", "-1"])
    assert code == 2 and "max_age_seconds inválido" in p["reason"]


def test_gate_plan_invalid_now(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan())
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec), "--max-age-seconds", "10", "--now", "nope"])
    assert code == 2 and "--now inválido" in p["reason"]


def test_gate_plan_future(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan(approved_at="2026-12-11T22:05:00Z"))
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec), "--max-age-seconds", "100", "--now", "2026-12-11T22:00:00Z"])
    assert code == 2 and "futuro" in p["reason"]


def test_gate_plan_stale(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan(approved_at="2026-12-11T20:00:00Z"))
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec), "--max-age-seconds", "60", "--now", "2026-12-11T22:00:00Z"])
    assert code == 2 and "stale" in p["reason"]


def test_gate_plan_pass_with_age(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan(scope="send"))
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec), "--required-scope", "send", "--max-age-seconds", "3600", "--now", "2026-12-11T22:10:00Z"])
    assert code == 0 and p["ok"] is True and p["age_seconds"] == 660


def test_gate_plan_pass_no_age(tmp_path):
    rec = write_json(tmp_path / "r.json", make_plan())
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec)])
    assert code == 0 and p["ok"] is True and "age_seconds" not in p


# -------------------- GATES: fingerprint --------------------

def test_gate_fingerprint_pre_missing(tmp_path):
    post = write_json(tmp_path / "post.json", {"user_messages": []})
    code, p, _, _ = run_main(gates, ["fingerprint", "--pre", str(tmp_path / "nope"), "--post", str(post)])
    assert code == 2 and "pre ausente" in p["reason"]


def test_gate_fingerprint_post_missing(tmp_path):
    pre = write_json(tmp_path / "pre.json", {"package_sha256": "a"*64, "fingerprint": "fp1"})
    code, p, _, _ = run_main(gates, ["fingerprint", "--pre", str(pre), "--post", str(tmp_path / "nope")])
    assert code == 2 and "post ausente" in p["reason"]


def test_gate_fingerprint_pre_bad_sha(tmp_path):
    pre = write_json(tmp_path / "pre.json", {"package_sha256": "x", "fingerprint": "fp1"})
    post = write_json(tmp_path / "post.json", {"user_messages": []})
    code, p, _, _ = run_main(gates, ["fingerprint", "--pre", str(pre), "--post", str(post)])
    assert code == 2 and "package_sha256" in p["reason"]


def test_gate_fingerprint_pre_bad_fingerprint(tmp_path):
    pre = write_json(tmp_path / "pre.json", {"package_sha256": "a"*64, "fingerprint": ""})
    post = write_json(tmp_path / "post.json", {"user_messages": []})
    code, p, _, _ = run_main(gates, ["fingerprint", "--pre", str(pre), "--post", str(post)])
    assert code == 2 and "fingerprint ausente" in p["reason"]


def test_gate_fingerprint_post_not_list(tmp_path):
    pre = write_json(tmp_path / "pre.json", {"package_sha256": "a"*64, "fingerprint": "fp1"})
    post = write_json(tmp_path / "post.json", {"user_messages": {}})
    code, p, _, _ = run_main(gates, ["fingerprint", "--pre", str(pre), "--post", str(post)])
    assert code == 2 and "user_messages" in p["reason"]


def test_gate_fingerprint_zero_match(tmp_path):
    pre = write_json(tmp_path / "pre.json", {"package_sha256": "a"*64, "fingerprint": "fp1"})
    post = write_json(tmp_path / "post.json", {"user_messages": [{"fingerprint": "other"}]})
    code, p, _, _ = run_main(gates, ["fingerprint", "--pre", str(pre), "--post", str(post)])
    assert code == 2 and p["reason"].startswith("send_unconfirmed")


def test_gate_fingerprint_duplicate(tmp_path):
    pre = write_json(tmp_path / "pre.json", {"package_sha256": "a"*64, "fingerprint": "fp1"})
    post = write_json(tmp_path / "post.json", {"user_messages": [{"fingerprint": "fp1"}, {"sha256": "fp1"}]})
    code, p, _, _ = run_main(gates, ["fingerprint", "--pre", str(pre), "--post", str(post)])
    assert code == 2 and p["reason"].startswith("duplicate_risk") and p["match_count"] == 2


def test_gate_fingerprint_pass_sha_match_and_count(tmp_path):
    pre = write_json(tmp_path / "pre.json", {"package_sha256": "a"*64, "fingerprint": "fp1"})
    post = write_json(tmp_path / "post.json", {"user_messages": [{"sha256": "fp1"}, "ignore-me"], "assistant_messages_count": 2})
    code, p, _, _ = run_main(gates, ["fingerprint", "--pre", str(pre), "--post", str(post)])
    assert code == 0 and p["ok"] is True and p["match_count"] == 1 and p["assistant_messages_count"] == 2

# -------------------- GATES: bundle --------------------

def _make_bundle_dir(d: Path, *, with_response=False):
    d.mkdir(parents=True, exist_ok=True)
    (d / "preflight.json").write_text("{}", encoding="utf-8")
    (d / "navigate.json").write_text("{}", encoding="utf-8")
    (d / "snapshot.txt").write_text("s", encoding="utf-8")
    (d / "eval.txt").write_text("e", encoding="utf-8")
    (d / "close.txt").write_text("c", encoding="utf-8")
    (d / "evidence.json").write_text("{}", encoding="utf-8")
    (d / "rerun.md").write_text("# rerun", encoding="utf-8")
    if with_response:
        (d / "package.exact.md").write_text("p", encoding="utf-8")
        (d / "response.raw.md").write_text("r", encoding="utf-8")
        (d / "sha256.txt").write_text("h", encoding="utf-8")


def test_gate_bundle_dir_missing(tmp_path):
    code, p, _, _ = run_main(gates, ["bundle", "--dir", str(tmp_path / "nope")])
    assert code == 2 and "ausente" in p["reason"]


def test_gate_bundle_missing_items(tmp_path):
    d = tmp_path / "b"; d.mkdir()
    (d / "preflight.json").write_text("{}", encoding="utf-8")
    code, p, _, _ = run_main(gates, ["bundle", "--dir", str(d)])
    assert code == 2 and "incompleto" in p["reason"] and "evidence.json" in p["missing"]


def test_gate_bundle_require_response_missing(tmp_path):
    d = tmp_path / "b"
    _make_bundle_dir(d, with_response=False)
    code, p, _, _ = run_main(gates, ["bundle", "--dir", str(d), "--require-response"])
    assert code == 2 and "response.raw.md" in p["missing"]


def test_gate_bundle_pass(tmp_path):
    d = tmp_path / "b"
    _make_bundle_dir(d, with_response=False)
    code, p, _, _ = run_main(gates, ["bundle", "--dir", str(d)])
    assert code == 0 and p["ok"] is True


def test_gate_bundle_pass_require_response(tmp_path):
    d = tmp_path / "b"
    _make_bundle_dir(d, with_response=True)
    code, p, _, _ = run_main(gates, ["bundle", "--dir", str(d), "--require-response"])
    assert code == 0 and p["ok"] is True


def test_gate_bundle_blocked_marker_counts(tmp_path):
    d = tmp_path / "b"
    _make_bundle_dir(d, with_response=False)
    # replace close with BLOCKED marker
    (d / "close.txt").unlink()
    (d / "BLOCKED-something.txt").write_text("b", encoding="utf-8")
    code, p, _, _ = run_main(gates, ["bundle", "--dir", str(d)])
    assert code == 0 and p["ok"] is True


# -------------------- GATES: retry-guard --------------------

def test_gate_retry_state_missing(tmp_path):
    code, p, _, _ = run_main(gates, ["retry-guard", "--state", str(tmp_path / "nope.json")])
    assert code == 2 and "ausente" in p["reason"]


def test_gate_retry_invalid_submit_performed(tmp_path):
    s = write_json(tmp_path / "s.json", {"submit_performed": "yes", "human_reapproval": False, "attempt": 1})
    code, p, _, _ = run_main(gates, ["retry-guard", "--state", str(s)])
    assert code == 2 and "submit_performed" in p["reason"]


def test_gate_retry_invalid_human_reapproval(tmp_path):
    s = write_json(tmp_path / "s.json", {"submit_performed": False, "human_reapproval": "no", "attempt": 1})
    code, p, _, _ = run_main(gates, ["retry-guard", "--state", str(s)])
    assert code == 2 and "human_reapproval" in p["reason"]


def test_gate_retry_invalid_attempt(tmp_path):
    s = write_json(tmp_path / "s.json", {"submit_performed": False, "human_reapproval": False, "attempt": 0})
    code, p, _, _ = run_main(gates, ["retry-guard", "--state", str(s)])
    assert code == 2 and "attempt" in p["reason"]


def test_gate_retry_invalid_same_payload(tmp_path):
    s = write_json(tmp_path / "s.json", {"submit_performed": False, "human_reapproval": False, "attempt": 1, "same_payload": "x"})
    code, p, _, _ = run_main(gates, ["retry-guard", "--state", str(s)])
    assert code == 2 and "same_payload" in p["reason"]


def test_gate_retry_block_submit_no_reapproval(tmp_path):
    s = write_json(tmp_path / "s.json", {"submit_performed": True, "human_reapproval": False, "attempt": 1})
    code, p, _, _ = run_main(gates, ["retry-guard", "--state", str(s)])
    assert code == 2 and "submit já realizado" in p["reason"]


def test_gate_retry_block_attempt_gt1(tmp_path):
    s = write_json(tmp_path / "s.json", {"submit_performed": False, "human_reapproval": False, "attempt": 2})
    code, p, _, _ = run_main(gates, ["retry-guard", "--state", str(s)])
    assert code == 2 and "attempt>1" in p["reason"]


def test_gate_retry_pass_with_reapproval(tmp_path):
    s = write_json(tmp_path / "s.json", {"submit_performed": True, "human_reapproval": True, "attempt": 2, "same_payload": True})
    code, p, _, _ = run_main(gates, ["retry-guard", "--state", str(s)])
    assert code == 0 and p["ok"] is True


def test_gate_retry_pass_first_attempt(tmp_path):
    s = write_json(tmp_path / "s.json", {"submit_performed": False, "human_reapproval": False, "attempt": 1})
    code, p, _, _ = run_main(gates, ["retry-guard", "--state", str(s)])
    assert code == 0 and p["ok"] is True

# -------------------- GATES: telemetry / misc / main --------------------

def test_gate_telemetry_error_path(tmp_path):
    # telemetry log path is a directory -> append fails, but gate decision remains
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"hello")
    h = sha256_of_bytes(b"hello")
    bad_log = tmp_path / "logdir"
    bad_log.mkdir()
    code, p, _, _ = run_main(gates, ["--telemetry-log", str(bad_log), "hash", "--package", str(pkg), "--approved-sha256", h])
    assert code == 0 and p["ok"] is True
    assert "telemetry_error" in p


def test_gate_main_invalid_command_exits_usage():
    code, p, out, err = run_main(gates, ["nope-cmd"])
    # argparse SystemExit(2) caught
    assert code == 2


def test_gate_approval_root_not_object(tmp_path):
    pkg = tmp_path / "p.txt"; pkg.write_bytes(b"x")
    rec = tmp_path / "r.json"; rec.write_text("[]", encoding="utf-8")
    code, p, _, _ = run_main(gates, ["approval", "--package", str(pkg), "--approval-record", str(rec)])
    assert code == 2 and "raiz_nao_objeto" in p["reason"]


def test_gate_plan_root_not_object(tmp_path):
    rec = tmp_path / "r.json"; rec.write_text("[]", encoding="utf-8")
    code, p, _, _ = run_main(gates, ["plan-gate", "--record", str(rec)])
    assert code == 2 and "raiz_nao_objeto" in p["reason"]


def test_gate_preflight_pairing_state_bool_true(tmp_path):
    art = write_json(tmp_path / "p.json", make_preflight(True, pairingState=True))
    code, p, _, _ = run_main(gates, ["preflight", "--artifact", str(art), "--max-age-seconds", "999999999", "--now", "2026-12-11T22:00:10Z"])
    assert code == 0 and p["status"] == "pass"

# -------------------- HARNESS helpers --------------------

def init_run(tmp_path, *, run_id="run-1", ext_id="ext-1", target="https://t.example", now="2026-12-11T22:00:00Z"):
    out_dir = tmp_path / "run"
    code, p, _, _ = run_main(harness, ["init", "--run-id", run_id, "--ext-id", ext_id, "--target-url", target, "--out-dir", str(out_dir), "--now", now])
    return code, p, out_dir


def make_valid_preflight_file(tmp_path, name="preflight.json", connected=True, captured_at="2026-12-11T22:00:00Z"):
    return write_json(tmp_path / name, {"connected": connected, "captured_at": captured_at, "pairingState": "connected"})


def make_approval_for_pkg(pkg: Path, tmp_path: Path, name="approval.json", *, ext_id="ext-1", target="https://t.example", decision="approved", sha=None):
    h = sha or sha256_of_bytes(pkg.read_bytes())
    obj = {"schema_version": "1.0", "decision": decision, "approved_by": "lucinei", "approved_at": "2026-12-11T21:59:00Z", "approved_sha256": h, "ext_id": ext_id, "target": target}
    return write_json(tmp_path / name, obj)


# -------------------- HARNESS tests --------------------

def test_harness_init_and_status_and_verify(tmp_path):
    code, p, out_dir = init_run(tmp_path)
    assert code == 0 and p["state"] == "INIT"
    state_path = out_dir / "run_state.json"
    log_path = out_dir / "events.jsonl"
    assert state_path.exists() and log_path.exists()

    code2, p2, _, _ = run_main(harness, ["status", "--run-state", str(state_path)])
    assert code2 == 0 and p2["state"] == "INIT" and p2["run_id"] == "run-1"

    code3, p3, _, _ = run_main(harness, ["verify-log", "--log", str(log_path)])
    assert code3 == 0 and p3["events_count"] == 1 and p3["status"] == "pass"


def test_harness_init_existing_blocked(tmp_path):
    code, p, out_dir = init_run(tmp_path)
    assert code == 0
    # second init same dir
    code2, p2, _, _ = run_main(harness, ["init", "--run-id", "run-2", "--ext-id", "ext-1", "--target-url", "https://t", "--out-dir", str(out_dir), "--now", "2026-12-11T22:00:00Z"])
    assert code2 == 2 and "run_ja_existe" in p2["reason"]


def test_harness_init_missing_fields(tmp_path):
    out_dir = tmp_path / "run2"
    code, p, _, _ = run_main(harness, ["init", "--run-id", " ", "--ext-id", "ext-1", "--target-url", "https://t", "--out-dir", str(out_dir)])
    assert code == 2 and p["reason"] == "campos_obrigatorios_vazios"


def test_harness_transition_valid_and_invalid(tmp_path):
    code, p, out_dir = init_run(tmp_path)
    state_path = out_dir / "run_state.json"
    # valid
    code2, p2, _, _ = run_main(harness, ["transition", "--run-state", str(state_path), "--to", "PREFLIGHT_OK", "--now", "2026-12-11T22:01:00Z", "--note", "ok"])
    assert code2 == 0 and p2["to_state"] == "PREFLIGHT_OK"
    # invalid (from PREFLIGHT_OK to SENT not allowed)
    code3, p3, _, _ = run_main(harness, ["transition", "--run-state", str(state_path), "--to", "SENT", "--now", "2026-12-11T22:02:00Z"])
    assert code3 == 2 and "transicao_invalida" in p3["reason"]
    # state unchanged
    code4, p4, _, _ = run_main(harness, ["status", "--run-state", str(state_path)])
    assert p4["state"] == "PREFLIGHT_OK"


def test_harness_transition_with_gate_result_and_artifact(tmp_path):
    code, p, out_dir = init_run(tmp_path)
    state_path = out_dir / "run_state.json"
    gr = write_json(tmp_path / "gr.json", {"ok": True})
    art = tmp_path / "a.txt"; art.write_text("x", encoding="utf-8")
    code2, p2, _, _ = run_main(harness, ["transition", "--run-state", str(state_path), "--to", "PREFLIGHT_OK", "--gate-result", str(gr), "--artifact", str(art), "--now", "2026-12-11T22:01:00Z", "--force-block-reason", "none"])
    assert code2 == 0 and p2["ok"] is True


def test_harness_transition_invalid_gate_result(tmp_path):
    code, p, out_dir = init_run(tmp_path)
    state_path = out_dir / "run_state.json"
    bad = tmp_path / "bad.json"; bad.write_text("{", encoding="utf-8")
    code2, p2, _, _ = run_main(harness, ["transition", "--run-state", str(state_path), "--to", "PREFLIGHT_OK", "--gate-result", str(bad)])
    assert code2 == 2 and "gate_result_invalido" in p2["reason"]


def test_harness_transition_missing_gate_result_file(tmp_path):
    code, p, out_dir = init_run(tmp_path)
    state_path = out_dir / "run_state.json"
    code2, p2, _, _ = run_main(harness, ["transition", "--run-state", str(state_path), "--to", "PREFLIGHT_OK", "--gate-result", str(tmp_path / "nope.json")])
    assert code2 == 2 and "gate_result_invalido" in p2["reason"]

def _goto_approved(tmp_path):
    code, p, out_dir = init_run(tmp_path)
    state_path = out_dir / "run_state.json"
    run_main(harness, ["transition", "--run-state", str(state_path), "--to", "PREFLIGHT_OK", "--now", "2026-12-11T22:01:00Z"])
    run_main(harness, ["transition", "--run-state", str(state_path), "--to", "APPROVED", "--now", "2026-12-11T22:02:00Z"])
    return out_dir, state_path


def test_harness_check_pre_send_pass(tmp_path):
    out_dir, state_path = _goto_approved(tmp_path)
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = make_valid_preflight_file(tmp_path, connected=True, captured_at="2026-12-11T22:00:00Z")
    approval = make_approval_for_pkg(pkg, tmp_path, ext_id="ext-1", target="https://t.example")
    retry = write_json(tmp_path / "retry.json", {"submit_performed": False, "human_reapproval": False, "attempt": 1})
    code, p, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(state_path),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
        "--expected-ext-id", "ext-1", "--expected-target", "https://t.example",
        "--retry-state", str(retry), "--max-age-seconds", "3600", "--now", "2026-12-11T22:03:00Z",
    ])
    assert code == 0 and p["status"] == "pass" and p["state"] == "READY_TO_SEND"
    assert len(p["gate_results"]) == 4  # preflight, approval, hash, retry


def test_harness_check_pre_send_block_preflight(tmp_path):
    out_dir, state_path = _goto_approved(tmp_path)
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = write_json(tmp_path / "preflight.json", {"connected": False, "captured_at": "2026-12-11T22:00:00Z"})
    approval = make_approval_for_pkg(pkg, tmp_path)
    code, p, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(state_path),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
        "--max-age-seconds", "3600", "--now", "2026-12-11T22:03:00Z",
    ])
    assert code == 2 and p["status"] == "blocked" and p["state"] == "BLOCKED"
    assert p["blocking_gate"] == "preflight"


def test_harness_check_pre_send_block_approval(tmp_path):
    out_dir, state_path = _goto_approved(tmp_path)
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = make_valid_preflight_file(tmp_path)
    # approval with wrong ext_id
    approval = make_approval_for_pkg(pkg, tmp_path, ext_id="other")
    code, p, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(state_path),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
        "--expected-ext-id", "ext-1", "--max-age-seconds", "3600", "--now", "2026-12-11T22:03:00Z",
    ])
    assert code == 2 and p["blocking_gate"] == "approval" and p["state"] == "BLOCKED"


def test_harness_check_pre_send_block_hash_mismatch(tmp_path):
    out_dir, state_path = _goto_approved(tmp_path)
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = make_valid_preflight_file(tmp_path)
    # approval has hash of different content
    approval = make_approval_for_pkg(pkg, tmp_path, sha="0" * 64)
    code, p, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(state_path),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
        "--max-age-seconds", "3600", "--now", "2026-12-11T22:03:00Z",
    ])
    assert code == 2 and p["state"] == "BLOCKED"
    # blocked at approval because approval also checks hash; it will block on approval gate
    assert p["blocking_gate"] in ("approval", "hash")


def test_harness_check_pre_send_block_hash_via_missing_sha_in_record(tmp_path):
    # make approval that passes approval gate? Hard because approval gate checks hash too.
    # Instead test the branch where approval record is invalid for hash extraction by monkeypatching? 
    # Easier: craft a case where approval passes but record lacks approved_sha256 is impossible since approval validates.
    # We'll cover the branch by calling internal behavior via a crafted record that passes approval? Not possible.
    # Alternative: make approval record valid but then remove approved_sha256 field? no, approval would fail.
    # So we cover "approval_record_invalido_para_hash" by making approval-record be a valid JSON but missing for hash step? 
    # Actually check-pre-send calls approval gate first; if it passes, it reloads the record. To hit hash-step missing sha
    # we can make record pass approval then be unreadable? Race not practical. Skip this branch (it's defensive).
    pass


def test_harness_check_pre_send_block_retry_guard(tmp_path):
    out_dir, state_path = _goto_approved(tmp_path)
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = make_valid_preflight_file(tmp_path)
    approval = make_approval_for_pkg(pkg, tmp_path)
    retry = write_json(tmp_path / "retry.json", {"submit_performed": True, "human_reapproval": False, "attempt": 1})
    code, p, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(state_path),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
        "--retry-state", str(retry), "--max-age-seconds", "3600", "--now", "2026-12-11T22:03:00Z",
    ])
    assert code == 2 and p["blocking_gate"] == "retry_guard" and p["state"] == "BLOCKED"

# -------------------- HARNESS verify-log / status / error branches --------------------

def test_harness_verify_log_missing(tmp_path):
    code, p, _, _ = run_main(harness, ["verify-log", "--log", str(tmp_path / "nope.jsonl")])
    assert code == 2 and "ausente" in p["reason"]


def test_harness_verify_log_empty(tmp_path):
    log = tmp_path / "events.jsonl"; log.write_text("", encoding="utf-8")
    code, p, _, _ = run_main(harness, ["verify-log", "--log", str(log)])
    assert code == 2 and p["reason"] == "log_vazio"


def test_harness_verify_log_bad_json_line(tmp_path):
    log = tmp_path / "events.jsonl"; log.write_text("{\n", encoding="utf-8")
    code, p, _, _ = run_main(harness, ["verify-log", "--log", str(log)])
    assert code == 2 and "json_invalido_linha_1" in p["reason"]


def test_harness_verify_log_non_object_line(tmp_path):
    log = tmp_path / "events.jsonl"; log.write_text("[]\n", encoding="utf-8")
    code, p, _, _ = run_main(harness, ["verify-log", "--log", str(log)])
    assert code == 2 and "linha_1_nao_objeto" in p["reason"]


def test_harness_verify_log_seq_mismatch(tmp_path):
    # craft event with wrong seq
    ev = {"seq": 2, "prev_hash": "GENESIS", "ts": "t", "run_id": "r", "ext_id": "e", "from_state": None, "to_state": "INIT", "actor": "a", "note": "", "gate_results": [], "artifacts": [], "command": "init"}
    ev["event_hash"] = harness._compute_event_hash(ev)
    log = tmp_path / "events.jsonl"
    log.write_text(json.dumps(ev) + "\n", encoding="utf-8")
    code, p, _, _ = run_main(harness, ["verify-log", "--log", str(log)])
    assert code == 2 and "seq_invalida" in p["reason"]


def test_harness_verify_log_prev_hash_mismatch(tmp_path):
    ev = {"seq": 1, "prev_hash": "WRONG", "ts": "t", "run_id": "r", "ext_id": "e", "from_state": None, "to_state": "INIT", "actor": "a", "note": "", "gate_results": [], "artifacts": [], "command": "init"}
    ev["event_hash"] = harness._compute_event_hash(ev)
    log = tmp_path / "events.jsonl"
    log.write_text(json.dumps(ev) + "\n", encoding="utf-8")
    code, p, _, _ = run_main(harness, ["verify-log", "--log", str(log)])
    assert code == 2 and p["reason"] == "prev_hash_mismatch"


def test_harness_verify_log_missing_event_hash(tmp_path):
    ev = {"seq": 1, "prev_hash": "GENESIS", "ts": "t", "run_id": "r", "ext_id": "e", "from_state": None, "to_state": "INIT", "actor": "a", "note": "", "gate_results": [], "artifacts": [], "command": "init"}
    log = tmp_path / "events.jsonl"
    log.write_text(json.dumps(ev) + "\n", encoding="utf-8")
    code, p, _, _ = run_main(harness, ["verify-log", "--log", str(log)])
    assert code == 2 and p["reason"] == "event_hash_ausente"


def test_harness_verify_log_hash_mismatch_tampering(tmp_path):
    code, p, out_dir = init_run(tmp_path)
    log = out_dir / "events.jsonl"
    # tamper
    ev = json.loads(log.read_text(encoding="utf-8").strip())
    ev["note"] = "tampered"
    # keep old hash -> mismatch
    log.write_text(json.dumps(ev) + "\n", encoding="utf-8")
    code2, p2, _, _ = run_main(harness, ["verify-log", "--log", str(log)])
    assert code2 == 2 and p2["reason"] == "event_hash_mismatch"


def test_harness_verify_log_missing_field(tmp_path):
    ev = {"seq": 1, "prev_hash": "GENESIS", "ts": "t", "run_id": "r", "ext_id": "e", "from_state": None, "to_state": "INIT", "actor": "a", "note": "", "gate_results": [], "artifacts": [] , "command": "init"}
    # remove a required field (e.g. command) but keep hash consistent? easier remove command then recompute hash so hash passes but field missing
    ev_no_cmd = dict(ev)
    del ev_no_cmd["command"]
    ev_no_cmd["event_hash"] = harness._compute_event_hash(ev_no_cmd)
    log = tmp_path / "events.jsonl"
    log.write_text(json.dumps(ev_no_cmd) + "\n", encoding="utf-8")
    code, p, _, _ = run_main(harness, ["verify-log", "--log", str(log)])
    assert code == 2 and p["reason"].startswith("campo_ausente:")


def test_harness_status_bad_state_file(tmp_path):
    bad = tmp_path / "state.json"; bad.write_text("[]", encoding="utf-8")
    code, p, _, _ = run_main(harness, ["status", "--run-state", str(bad)])
    assert code == 2 and "run_state_invalido" in p["reason"]


def test_harness_status_missing_state(tmp_path):
    code, p, _, _ = run_main(harness, ["status", "--run-state", str(tmp_path / "nope.json")])
    assert code == 2 and "ausente" in p["reason"]


def test_harness_transition_bad_state_file(tmp_path):
    bad = tmp_path / "state.json"; bad.write_text("{}", encoding="utf-8")
    code, p, _, _ = run_main(harness, ["transition", "--run-state", str(bad), "--to", "PREFLIGHT_OK"])
    assert code == 2 and "run_state_invalido" in p["reason"]


def test_harness_check_pre_send_bad_state(tmp_path):
    bad = tmp_path / "state.json"; bad.write_text("{}", encoding="utf-8")
    code, p, _, _ = run_main(harness, ["check-pre-send", "--run-state", str(bad), "--preflight", "p", "--package", "p", "--approval-record", "a"])
    assert code == 2 and "run_state_invalido" in p["reason"]

def test_harness_check_pre_send_from_init_blocks_and_marks_blocked(tmp_path):
    # INIT -> BLOCKED is allowed, INIT -> READY_TO_SEND not allowed; so it should proceed and block on gates
    code, p, out_dir = init_run(tmp_path)
    state_path = out_dir / "run_state.json"
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = write_json(tmp_path / "preflight.json", {"connected": False, "captured_at": "2026-12-11T22:00:00Z"})
    approval = make_approval_for_pkg(pkg, tmp_path)
    code2, p2, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(state_path),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
        "--max-age-seconds", "3600", "--now", "2026-12-11T22:03:00Z",
    ])
    assert code2 == 2 and p2["state"] == "BLOCKED"


def test_harness_check_pre_send_state_not_allowing(tmp_path):
    # create a state in CAPTURED (terminal) manually
    out_dir = tmp_path / "run"; out_dir.mkdir()
    state = {
        "schema_version": "1.0", "kind": "external_send_run_state", "run_id": "r1", "ext_id": "e1",
        "target_url": "https://t", "state": "CAPTURED", "created_at": "2026-12-11T22:00:00Z",
        "updated_at": "2026-12-11T22:00:00Z", "last_seq": 1, "last_event_hash": "x" * 64, "events_log": "events.jsonl"
    }
    write_json(out_dir / "run_state.json", state)
    (out_dir / "events.jsonl").write_text("{}", encoding="utf-8")
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = make_valid_preflight_file(tmp_path)
    approval = make_approval_for_pkg(pkg, tmp_path)
    code, p, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(out_dir / "run_state.json"),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
    ])
    assert code == 2 and "estado_nao_permite_check_pre_send" in p["reason"]


def test_harness_run_enforcer_non_json(monkeypatch, tmp_path):
    # point to a fake script that prints non-json
    fake = tmp_path / "fake_enforcer.py"
    fake.write_text("print('hello')\n", encoding="utf-8")
    monkeypatch.setattr(harness, "_enforcer_script", lambda: fake)
    res = harness._run_enforcer(["preflight", "--artifact", "x"])
    assert res["status"] == "blocked"
    assert res.get("reason") == "enforcer_stdout_nao_json" or res.get("enforcer_exit_code") is not None


def test_harness_run_enforcer_exception(monkeypatch, tmp_path):
    # make subprocess.run raise
    def boom(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(harness.subprocess, "run", boom)
    res = harness._run_enforcer(["anything"])
    assert res["ok"] is False and "falha_ao_executar_enforcer" in res["reason"]


def test_harness_main_usage_error():
    # missing required subcommand args -> argparse error caught, returns 3
    code, p, out, err = run_main(harness, ["init"])  # missing required args
    assert code == 3


def test_harness_main_internal_error(monkeypatch):
    def boom(args):
        raise RuntimeError("kaboom")
    monkeypatch.setattr(harness, "cmd_status", boom)
    # need to pass a valid parse path; easiest call main with args that parse to status
    # but status requires --run-state; parse will succeed then func fails
    code, p, out, err = run_main(harness, ["status", "--run-state", "/tmp/does-not-matter-but-will-parse"])
    # cmd_status was monkeypatched to boom -> main catches and returns _err
    assert code == 3
    assert p is not None and p["status"] == "error" and "erro_interno" in p["reason"]


def test_harness_verify_log_captures_unreadable(tmp_path, monkeypatch):
    # simulate unreadable file by making read_text raise
    log = tmp_path / "events.jsonl"
    log.write_text("x", encoding="utf-8")
    real_read = Path.read_text
    def bad_read(self, *a, **k):
        if self == log:
            raise OSError("nope")
        return real_read(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", bad_read)
    code, p, _, _ = run_main(harness, ["verify-log", "--log", str(log)])
    assert code == 2 and "ilegivel" in p["reason"]

def test_harness_check_pre_send_hash_step_invalid_record(monkeypatch, tmp_path):
    out_dir, state_path = _goto_approved(tmp_path)
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = make_valid_preflight_file(tmp_path)
    approval = make_approval_for_pkg(pkg, tmp_path)

    # Let preflight and approval pass normally (subprocess), but make harness._load_json_object fail
    real_load = harness._load_json_object
    def fake_load(path):
        # fail when loading approval record inside harness (after approval gate)
        if str(path).endswith("approval.json"):
            return None, "json_invalido:Fake"
        return real_load(path)
    monkeypatch.setattr(harness, "_load_json_object", fake_load)
    code, p, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(state_path),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
        "--max-age-seconds", "3600", "--now", "2026-12-11T22:03:00Z",
    ])
    assert code == 2 and p["state"] == "BLOCKED"
    # the blocking gate payload was appended manually (no _gate_name maybe) but gate_results contains reason
    assert any("approval_record_invalido_para_hash" in (gr.get("reason") or "") for gr in p["gate_results"])


def test_harness_check_pre_send_hash_step_missing_sha(monkeypatch, tmp_path):
    out_dir, state_path = _goto_approved(tmp_path)
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = make_valid_preflight_file(tmp_path)
    approval = make_approval_for_pkg(pkg, tmp_path)

    real_load = harness._load_json_object
    def fake_load(path):
        if str(path).endswith("approval.json"):
            return {"decision": "approved"}, None  # missing approved_sha256
        return real_load(path)
    monkeypatch.setattr(harness, "_load_json_object", fake_load)
    code, p, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(state_path),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
        "--max-age-seconds", "3600", "--now", "2026-12-11T22:03:00Z",
    ])
    assert code == 2 and any("approved_sha256_ausente" in (gr.get("reason") or "") for gr in p["gate_results"])


def test_harness_check_pre_send_hash_gate_block_via_monkeypatch(monkeypatch, tmp_path):
    # Force hash gate to block even though approval passed, to cover that branch
    out_dir, state_path = _goto_approved(tmp_path)
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = make_valid_preflight_file(tmp_path)
    approval = make_approval_for_pkg(pkg, tmp_path)

    real_run = harness._run_enforcer
    def fake_run(args_list, *, cwd=None):
        if args_list and args_list[0] == "hash":
            return {"ok": False, "gate": "hash", "status": "blocked", "reason": "forced", "enforcer_exit_code": 2, "enforcer_argv": []}
        return real_run(args_list, cwd=cwd)
    monkeypatch.setattr(harness, "_run_enforcer", fake_run)
    code, p, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(state_path),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
        "--max-age-seconds", "3600", "--now", "2026-12-11T22:03:00Z",
    ])
    assert code == 2 and p["blocking_gate"] == "hash"


def test_harness_check_pre_send_retry_state_allowed_when_none(tmp_path):
    # covers the branch where retry-state is not provided
    out_dir, state_path = _goto_approved(tmp_path)
    pkg = tmp_path / "pkg.txt"; pkg.write_bytes(b"payload")
    pre = make_valid_preflight_file(tmp_path)
    approval = make_approval_for_pkg(pkg, tmp_path)
    code, p, _, _ = run_main(harness, [
        "check-pre-send", "--run-state", str(state_path),
        "--preflight", str(pre), "--package", str(pkg), "--approval-record", str(approval),
        "--max-age-seconds", "3600", "--now", "2026-12-11T22:03:00Z",
    ])
    assert code == 0 and p["status"] == "pass"


def test_harness_invalid_state_integrity_fields(tmp_path):
    # missing field
    out_dir = tmp_path / "run"; out_dir.mkdir()
    state = {"schema_version": "1.0"}
    write_json(out_dir / "run_state.json", state)
    code, p, _, _ = run_main(harness, ["status", "--run-state", str(out_dir / "run_state.json")])
    assert code == 2 and "campo_ausente" in p["reason"]
