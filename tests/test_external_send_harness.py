"""Testes do harness determinístico de envio externo (Solução B mínima).

Exercita o script real via subprocess (sem shell=True), com artefatos em tmp_path.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "external_send_harness.py"
ENFORCER = REPO_ROOT / "scripts" / "enforce-external-send-gates.py"


def _run(args: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        cwd=str(cwd) if cwd else None,
    )


def _parse_json(stdout: str) -> dict:
    line = stdout.strip().splitlines()[-1]
    return json.loads(line)


def _write_json(path: Path, obj: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _sha256_bytes(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()


def _make_pkg(path: Path, content: bytes = b"conteudo exato aprovado\n") -> tuple[Path, str]:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path, _sha256_bytes(content)


def _approval_record(*, approved_sha256: str, ext_id: str, target: str, decision: str = "approved") -> dict:
    return {
        "schema_version": "1.0",
        "decision": decision,
        "approved_by": "human.reviewer",
        "approved_at": "2026-12-11T22:00:00Z",
        "approved_sha256": approved_sha256,
        "ext_id": ext_id,
        "target": target,
    }


def _preflight(*, connected: bool, captured_at: str = "2026-12-11T21:59:30Z") -> dict:
    return {"connected": connected, "captured_at": captured_at, "pairingState": "connected" if connected else "disconnected"}


def _init_run(tmp_path: Path, name: str = "run1") -> tuple[Path, Path, dict]:
    out_dir = tmp_path / name
    r = _run([
        "init",
        "--run-id", "run-001",
        "--ext-id", "EXT-TEST-001",
        "--target-url", "https://chat.deepseek.com/a/chat/s/test",
        "--out-dir", str(out_dir),
        "--now", "2026-12-11T22:00:00Z",
        "--actor", "tester",
    ])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    return out_dir / "run_state.json", out_dir / "events.jsonl", p


def _transition(run_state: Path, to: str, *, now: str = "2026-12-11T22:00:01Z", note: str = "") -> subprocess.CompletedProcess[str]:
    args = ["transition", "--run-state", str(run_state), "--to", to, "--now", now, "--actor", "tester"]
    if note:
        args.extend(["--note", note])
    return _run(args)


def test_init_creates_state_and_log_and_verify_passes(tmp_path: Path) -> None:
    run_state, events_log, p = _init_run(tmp_path)
    assert run_state.exists()
    assert events_log.exists()
    assert p["ok"] is True
    assert p["state"] == "INIT"
    state = json.loads(run_state.read_text(encoding="utf-8"))
    assert state["state"] == "INIT"
    assert state["last_seq"] == 1
    assert state["last_event_hash"] == p["event_hash"]

    v = _run(["verify-log", "--log", str(events_log)])
    assert v.returncode == 0, v.stdout + v.stderr
    vp = _parse_json(v.stdout)
    assert vp["ok"] is True
    assert vp["events_count"] == 1
    assert vp["last_event_hash"] == p["event_hash"]


def test_transition_valid_updates_state_and_chain(tmp_path: Path) -> None:
    run_state, events_log, _ = _init_run(tmp_path)
    r = _transition(run_state, "PREFLIGHT_OK", now="2026-12-11T22:00:01Z")
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True
    assert p["from_state"] == "INIT"
    assert p["to_state"] == "PREFLIGHT_OK"
    state = json.loads(run_state.read_text(encoding="utf-8"))
    assert state["state"] == "PREFLIGHT_OK"
    assert state["last_seq"] == 2

    v = _run(["verify-log", "--log", str(events_log)])
    assert v.returncode == 0, v.stdout + v.stderr
    vp = _parse_json(v.stdout)
    assert vp["events_count"] == 2


def test_transition_invalid_exit2_and_state_unchanged(tmp_path: Path) -> None:
    run_state, events_log, _ = _init_run(tmp_path)
    before = json.loads(run_state.read_text(encoding="utf-8"))
    r = _transition(run_state, "READY_TO_SEND")  # INIT -> READY_TO_SEND inválido
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["status"] == "blocked"
    assert p["reason"].startswith("transicao_invalida:")
    after = json.loads(run_state.read_text(encoding="utf-8"))
    assert after == before

    # log não ganhou evento inválido
    v = _run(["verify-log", "--log", str(events_log)])
    vp = _parse_json(v.stdout)
    assert vp["events_count"] == 1


def _prepare_approved_run(tmp_path: Path, name: str = "run") -> tuple[Path, Path, Path]:
    run_state, events_log, _ = _init_run(tmp_path, name=name)
    assert _transition(run_state, "PREFLIGHT_OK", now="2026-12-11T22:00:01Z").returncode == 0
    assert _transition(run_state, "APPROVED", now="2026-12-11T22:00:02Z").returncode == 0
    return run_state, events_log, run_state.parent


def test_check_pre_send_blocks_when_preflight_missing_and_marks_blocked(tmp_path: Path) -> None:
    run_state, events_log, out_dir = _prepare_approved_run(tmp_path, "run_preflight_missing")
    pkg, pkg_sha = _make_pkg(out_dir / "package.exact.md", b"conteudo")
    approval = _write_json(out_dir / "approval.json", _approval_record(
        approved_sha256=pkg_sha,
        ext_id="EXT-TEST-001",
        target="https://chat.deepseek.com/a/chat/s/test",
    ))
    missing_preflight = out_dir / "preflight.missing.json"

    r = _run([
        "check-pre-send",
        "--run-state", str(run_state),
        "--preflight", str(missing_preflight),
        "--package", str(pkg),
        "--approval-record", str(approval),
        "--expected-ext-id", "EXT-TEST-001",
        "--expected-target", "https://chat.deepseek.com/a/chat/s/test",
        "--max-age-seconds", "1800",
        "--now", "2026-12-11T22:00:03Z",
    ])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["status"] == "blocked"
    assert p["state"] == "BLOCKED"
    assert p["to_state"] == "BLOCKED"
    assert p["blocking_gate"] == "preflight"
    assert isinstance(p.get("gate_results"), list) and len(p["gate_results"]) >= 1
    assert p["gate_results"][0]["gate"] == "preflight"
    assert p["gate_results"][0]["status"] == "blocked"

    state = json.loads(run_state.read_text(encoding="utf-8"))
    assert state["state"] == "BLOCKED"

    # log registra gate_results
    lines = [json.loads(l) for l in events_log.read_text(encoding="utf-8").splitlines() if l.strip()]
    last = lines[-1]
    assert last["to_state"] == "BLOCKED"
    assert last["command"] == "check-pre-send"
    assert isinstance(last["gate_results"], list)
    assert last["gate_results"][0]["gate"] == "preflight"


def test_check_pre_send_blocks_when_preflight_connected_false(tmp_path: Path) -> None:
    run_state, _events_log, out_dir = _prepare_approved_run(tmp_path, "run_preflight_false")
    pkg, pkg_sha = _make_pkg(out_dir / "package.exact.md", b"conteudo")
    approval = _write_json(out_dir / "approval.json", _approval_record(
        approved_sha256=pkg_sha, ext_id="EXT-TEST-001", target="https://chat.deepseek.com/a/chat/s/test"))
    preflight = _write_json(out_dir / "preflight.json", _preflight(connected=False))

    r = _run([
        "check-pre-send", "--run-state", str(run_state),
        "--preflight", str(preflight), "--package", str(pkg), "--approval-record", str(approval),
        "--expected-ext-id", "EXT-TEST-001", "--expected-target", "https://chat.deepseek.com/a/chat/s/test",
        "--max-age-seconds", "1800", "--now", "2026-12-11T22:00:03Z",
    ])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["state"] == "BLOCKED"
    assert p["gate_results"][0]["connected"] is False


def test_check_pre_send_blocks_on_hash_mismatch_and_records_hashes(tmp_path: Path) -> None:
    run_state, _events_log, out_dir = _prepare_approved_run(tmp_path, "run_hash_mismatch")
    pkg, real_sha = _make_pkg(out_dir / "package.exact.md", b"conteudo real do pacote\n")
    approval = _write_json(out_dir / "approval.json", _approval_record(
        approved_sha256="0" * 64,  # mismatch proposital
        ext_id="EXT-TEST-001",
        target="https://chat.deepseek.com/a/chat/s/test",
    ))
    preflight = _write_json(out_dir / "preflight.json", _preflight(connected=True))

    r = _run([
        "check-pre-send", "--run-state", str(run_state),
        "--preflight", str(preflight), "--package", str(pkg), "--approval-record", str(approval),
        "--expected-ext-id", "EXT-TEST-001", "--expected-target", "https://chat.deepseek.com/a/chat/s/test",
        "--max-age-seconds", "1800", "--now", "2026-12-11T22:00:03Z",
    ])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["state"] == "BLOCKED"
    # approval gate roda antes de hash e também valida hash vs pacote => bloqueia por mismatch
    assert p["blocking_gate"] in ("approval", "hash")
    mismatch_results = [g for g in p["gate_results"] if g.get("status") == "blocked" and "mismatch" in str(g.get("reason", "")).lower()]
    assert mismatch_results, p["gate_results"]
    mr = mismatch_results[-1]
    assert mr["approved_sha256"] == "0" * 64
    assert mr["computed_sha256"] == real_sha


def test_check_pre_send_passes_with_valid_preflight_approval_hash(tmp_path: Path) -> None:
    run_state, events_log, out_dir = _prepare_approved_run(tmp_path, "run_pass")
    pkg, pkg_sha = _make_pkg(out_dir / "package.exact.md", b"conteudo exato aprovado\n")
    approval = _write_json(out_dir / "approval.json", _approval_record(
        approved_sha256=pkg_sha,
        ext_id="EXT-TEST-001",
        target="https://chat.deepseek.com/a/chat/s/test",
    ))
    preflight = _write_json(out_dir / "preflight.json", _preflight(connected=True, captured_at="2026-12-11T21:59:30Z"))

    r = _run([
        "check-pre-send", "--run-state", str(run_state),
        "--preflight", str(preflight), "--package", str(pkg), "--approval-record", str(approval),
        "--expected-ext-id", "EXT-TEST-001", "--expected-target", "https://chat.deepseek.com/a/chat/s/test",
        "--max-age-seconds", "1800", "--now", "2026-12-11T22:00:03Z",
    ])
    assert r.returncode == 0, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is True
    assert p["status"] == "pass"
    assert p["state"] == "READY_TO_SEND"
    assert p["to_state"] == "READY_TO_SEND"
    assert all(g.get("enforcer_exit_code") == 0 for g in p["gate_results"])

    state = json.loads(run_state.read_text(encoding="utf-8"))
    assert state["state"] == "READY_TO_SEND"
    v = _run(["verify-log", "--log", str(events_log)])
    assert v.returncode == 0, v.stdout + v.stderr


def test_verify_log_detects_tampering(tmp_path: Path) -> None:
    _run_state, events_log, _ = _init_run(tmp_path, "run_tamper")
    # tamper: muda note mas mantém event_hash
    lines = events_log.read_text(encoding="utf-8").splitlines()
    obj = json.loads(lines[0])
    obj["note"] = "TAMPERED"
    lines[0] = json.dumps(obj, ensure_ascii=False, sort_keys=True)
    events_log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    v = _run(["verify-log", "--log", str(events_log)])
    assert v.returncode == 2, v.stdout + v.stderr
    p = _parse_json(v.stdout)
    assert p["ok"] is False
    assert p["status"] == "blocked"
    assert p["reason"] == "event_hash_mismatch"
    assert p["failed_seq"] == 1


def test_rerun_deterministic_same_sequence_same_decisions(tmp_path: Path) -> None:
    def run_sequence(base: Path) -> dict:
        out_dir = base / "run"
        init = _run([
            "init", "--run-id", "run-det", "--ext-id", "EXT-DET", "--target-url", "https://example.test",
            "--out-dir", str(out_dir), "--now", "2026-12-11T22:00:00Z", "--actor", "tester",
        ])
        t1 = _run(["transition", "--run-state", str(out_dir / "run_state.json"), "--to", "PREFLIGHT_OK", "--now", "2026-12-11T22:00:01Z", "--actor", "tester"])
        t2 = _run(["transition", "--run-state", str(out_dir / "run_state.json"), "--to", "APPROVED", "--now", "2026-12-11T22:00:02Z", "--actor", "tester"])
        pkg, pkg_sha = _make_pkg(out_dir / "package.exact.md", b"deterministic content\n")
        approval = _write_json(out_dir / "approval.json", _approval_record(approved_sha256=pkg_sha, ext_id="EXT-DET", target="https://example.test"))
        preflight = _write_json(out_dir / "preflight.json", _preflight(connected=True, captured_at="2026-12-11T21:59:30Z"))
        chk = _run([
            "check-pre-send", "--run-state", str(out_dir / "run_state.json"),
            "--preflight", str(preflight), "--package", str(pkg), "--approval-record", str(approval),
            "--expected-ext-id", "EXT-DET", "--expected-target", "https://example.test",
            "--max-age-seconds", "1800", "--now", "2026-12-11T22:00:03Z",
        ])
        verify = _run(["verify-log", "--log", str(out_dir / "events.jsonl")])
        state = json.loads((out_dir / "run_state.json").read_text(encoding="utf-8"))
        events = [json.loads(l) for l in (out_dir / "events.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        return {
            "exit_codes": [init.returncode, t1.returncode, t2.returncode, chk.returncode, verify.returncode],
            "states": [json.loads(init.stdout)["state"], json.loads(t1.stdout)["to_state"], json.loads(t2.stdout)["to_state"], json.loads(chk.stdout)["state"]],
            "final_state": state["state"],
            "seqs": [e["seq"] for e in events],
            "from_to": [(e["from_state"], e["to_state"]) for e in events],
            "event_hashes": [e["event_hash"] for e in events],
            "verify_last_hash": json.loads(verify.stdout)["last_event_hash"],
            "gate_statuses": [g["status"] for g in json.loads(chk.stdout)["gate_results"]],
        }

    a = run_sequence(tmp_path / "a")
    b = run_sequence(tmp_path / "b")
    # Campos determinísticos (missão: estados, seq, from/to, status, hashes recalculáveis quando now fixo)
    for k in ("exit_codes", "states", "final_state", "seqs", "from_to", "gate_statuses"):
        assert a[k] == b[k], (k, a[k], b[k])
    assert a["exit_codes"] == [0, 0, 0, 0, 0]
    assert a["final_state"] == "READY_TO_SEND"
    # verify-log passou em ambos (hashes recalculáveis)
    assert a["verify_last_hash"] and b["verify_last_hash"]


def test_replay_incident_real_d40821_mismatch_blocks(tmp_path: Path) -> None:
    """Replay do incidente real: approved=d40821... != pacote real 0c44b2... => bloqueia."""
    real_pkg = Path("/tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/package.exact.md")
    run_state, _events_log, out_dir = _prepare_approved_run(tmp_path, "run_incident")

    if real_pkg.exists():
        pkg = real_pkg
        import hashlib
        expected_computed = hashlib.sha256(real_pkg.read_bytes()).hexdigest()
    else:
        # fallback determinístico: pacote sintético (ainda valida mismatch bloqueado)
        pkg, expected_computed = _make_pkg(out_dir / "package.synthetic.md", b"pacote sintetico para replay\n")

    approved_d40821 = "d40821" + "a" * (64 - len("d40821"))  # formato hex64, representa o hash errado do incidente
    # Nota: o incidente real tinha um hash aprovado diferente do pacote; usamos o prefixo d40821 como marcador.
    # O importante é: mismatch => blocked + ambos hashes no resultado.
    approval = _write_json(out_dir / "approval.json", _approval_record(
        approved_sha256=approved_d40821,
        ext_id="EXT-TEST-001",
        target="https://chat.deepseek.com/a/chat/s/test",
    ))
    preflight = _write_json(out_dir / "preflight.json", _preflight(connected=True, captured_at="2026-12-11T21:59:30Z"))

    r = _run([
        "check-pre-send", "--run-state", str(run_state),
        "--preflight", str(preflight), "--package", str(pkg), "--approval-record", str(approval),
        "--expected-ext-id", "EXT-TEST-001", "--expected-target", "https://chat.deepseek.com/a/chat/s/test",
        "--max-age-seconds", "999999999", "--now", "2026-12-12T01:50:00Z",
    ])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["ok"] is False
    assert p["state"] == "BLOCKED"
    # approval gate (antes de hash) valida hash do pacote vs approved_sha256 e bloqueia mismatch
    mismatch_results = [g for g in p["gate_results"] if g.get("status") == "blocked" and "approved_sha256" in g]
    assert mismatch_results, p["gate_results"]
    mr = mismatch_results[-1]
    assert mr["approved_sha256"] == approved_d40821
    assert mr["computed_sha256"] == expected_computed
    assert mr.get("match") is False
    if real_pkg.exists():
        assert mr["computed_sha256"].startswith("0c44b262")


def test_check_pre_send_blocks_on_retry_guard_when_provided(tmp_path: Path) -> None:
    run_state, _events_log, out_dir = _prepare_approved_run(tmp_path, "run_retry")
    pkg, pkg_sha = _make_pkg(out_dir / "package.exact.md", b"conteudo\n")
    approval = _write_json(out_dir / "approval.json", _approval_record(
        approved_sha256=pkg_sha, ext_id="EXT-TEST-001", target="https://chat.deepseek.com/a/chat/s/test"))
    preflight = _write_json(out_dir / "preflight.json", _preflight(connected=True))
    retry_state = _write_json(out_dir / "retry-state.json", {
        "submit_performed": True, "human_reapproval": False, "attempt": 2, "same_payload": True,
    })

    r = _run([
        "check-pre-send", "--run-state", str(run_state),
        "--preflight", str(preflight), "--package", str(pkg), "--approval-record", str(approval),
        "--retry-state", str(retry_state),
        "--expected-ext-id", "EXT-TEST-001", "--expected-target", "https://chat.deepseek.com/a/chat/s/test",
        "--max-age-seconds", "1800", "--now", "2026-12-11T22:00:03Z",
    ])
    assert r.returncode == 2, r.stdout + r.stderr
    p = _parse_json(r.stdout)
    assert p["state"] == "BLOCKED"
    assert p["blocking_gate"] in ("retry-guard", "retry_guard")
