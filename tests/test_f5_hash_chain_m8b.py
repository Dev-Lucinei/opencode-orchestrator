"""Testes F5 — hash-chained gate-result log, verify/replay (S16) e cross-check M8-b."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPEND = ROOT / "scripts" / "append-gate-result-log.py"
VERIFY = ROOT / "scripts" / "verify-gate-result-log.py"
M8B = ROOT / "scripts" / "validate-baseline-f0-m8b.py"
CONTROL = ROOT / "scripts" / "validate-control-plane-f3.py"
CONTROL_CONTRACT = ROOT / "contracts" / "control-plane-f3.json"
BASELINE = ROOT / "workspace" / "baseline-f0.json"


def run(cmd: list[str], *, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)


def py(script: Path, *args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return run([sys.executable, str(script), *args], cwd=cwd)


def write_json(path: Path, obj: object) -> Path:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def make_gate_result(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "event_id": "evt-001",
        "ts": "2026-01-01T00:00:00Z",
        "run_id": "run-1",
        "episode_id": "ep-1",
        "scope_key": "scope.a",
        "gate_name": "F1-gate-result-v1",
        "mode": "report-only",
        "decision": "pass",
        "exit_code": 0,
        "reason_code": "ok",
    }
    base.update(overrides)
    return base


def test_append_verify_happy_path_replay_deterministico(tmp_path: Path) -> None:
    inp = write_json(tmp_path / "in.json", make_gate_result())
    log = tmp_path / "log.jsonl"

    r1 = py(APPEND, "--input", str(inp), "--log", str(log), "--now", "2026-01-01T00:00:00Z")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    out1 = json.loads(r1.stdout.strip().splitlines()[-1])
    assert out1["ok"] is True
    assert out1["prev_hash"] == "0" * 64
    assert len(out1["hash"]) == 64

    # segundo registro
    inp2 = write_json(tmp_path / "in2.json", make_gate_result(event_id="evt-002", reason_code="ok2"))
    r2 = py(APPEND, "--input", str(inp2), "--log", str(log), "--now", "2026-01-01T00:00:01Z")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    out2 = json.loads(r2.stdout.strip().splitlines()[-1])
    assert out2["prev_hash"] == out1["hash"]

    v = py(VERIFY, "--log", str(log))
    assert v.returncode == 0, v.stdout + v.stderr
    vout = json.loads(v.stdout.strip().splitlines()[-1])
    assert vout["ok"] is True
    assert vout["gate"] == "gate-result-log-verify"
    assert vout["count"] == 2
    assert vout["first_hash"] == out1["hash"]
    assert vout["last_hash"] == out2["hash"]
    assert len(vout["replay_hash"]) == 64

    # replay determinístico (rodar verify 2x, mesmo hash)
    v2 = py(VERIFY, "--log", str(log))
    assert v2.returncode == 0
    v2out = json.loads(v2.stdout.strip().splitlines()[-1])
    assert v2out["replay_hash"] == vout["replay_hash"]


def test_input_fixo_now_fixo_hash_identico_em_execucoes_repetidas(tmp_path: Path) -> None:
    inp = write_json(tmp_path / "in.json", make_gate_result())
    log_a = tmp_path / "a.jsonl"
    log_b = tmp_path / "b.jsonl"
    r1 = py(APPEND, "--input", str(inp), "--log", str(log_a), "--now", "2026-01-01T00:00:00Z")
    r2 = py(APPEND, "--input", str(inp), "--log", str(log_b), "--now", "2026-01-01T00:00:00Z")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    assert r2.returncode == 0, r2.stdout + r2.stderr
    h1 = json.loads(r1.stdout.strip().splitlines()[-1])["hash"]
    h2 = json.loads(r2.stdout.strip().splitlines()[-1])["hash"]
    assert h1 == h2

    v1 = py(VERIFY, "--log", str(log_a))
    v2 = py(VERIFY, "--log", str(log_b))
    assert v1.returncode == 0
    assert v2.returncode == 0
    rh1 = json.loads(v1.stdout.strip().splitlines()[-1])["replay_hash"]
    rh2 = json.loads(v2.stdout.strip().splitlines()[-1])["replay_hash"]
    assert rh1 == rh2


def test_adulteracao_campo_sem_recalcular_hash_acusa_exit_2(tmp_path: Path) -> None:
    inp = write_json(tmp_path / "in.json", make_gate_result())
    log = tmp_path / "log.jsonl"
    r = py(APPEND, "--input", str(inp), "--log", str(log), "--now", "2026-01-01T00:00:00Z")
    assert r.returncode == 0, r.stdout + r.stderr

    # adultera decision/exit_code sem recalcular hash
    line = log.read_text(encoding="utf-8").strip()
    obj = json.loads(line)
    obj["decision"] = "blocked"
    obj["exit_code"] = 2
    log.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")

    v = py(VERIFY, "--log", str(log))
    assert v.returncode == 2, v.stdout + v.stderr
    out = json.loads(v.stdout.strip().splitlines()[-1])
    assert out["ok"] is False
    assert out["reason_code"] in {"hash_mismatch", "contract_violation"}
    assert "Traceback" not in (v.stdout + v.stderr)


def test_adulteracao_prev_hash_quebra_cadeia_exit_2(tmp_path: Path) -> None:
    inp1 = write_json(tmp_path / "in1.json", make_gate_result(event_id="evt-001"))
    inp2 = write_json(tmp_path / "in2.json", make_gate_result(event_id="evt-002"))
    log = tmp_path / "log.jsonl"
    assert py(APPEND, "--input", str(inp1), "--log", str(log), "--now", "2026-01-01T00:00:00Z").returncode == 0
    assert py(APPEND, "--input", str(inp2), "--log", str(log), "--now", "2026-01-01T00:00:01Z").returncode == 0

    lines = log.read_text(encoding="utf-8").splitlines()
    obj2 = json.loads(lines[1])
    obj2["prev_hash"] = "f" * 64  # quebra cadeia (hash não bate também, mas cadeia é verificada)
    # recalcula hash para isolar chain mismatch? Não: se recalcular hash, a cadeia ainda quebra.
    # Mantemos hash original para simular adulteração de prev_hash; o verificador pode acusar hash_mismatch primeiro.
    # Para testar especificamente prev_hash_chain_mismatch, precisamos manter o hash consistente com o payload.
    # Então recalculamos o hash do registro adulterado (payload sem hash/prev_hash) e mantemos prev_hash errado.
    # Isso cria um registro com hash válido mas prev_hash incorreto.
    base = {k: v for k, v in obj2.items() if k not in ("hash", "prev_hash")}
    import hashlib
    obj2["hash"] = hashlib.sha256(json.dumps(base, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    lines[1] = json.dumps(obj2, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    v = py(VERIFY, "--log", str(log))
    assert v.returncode == 2, v.stdout + v.stderr
    out = json.loads(v.stdout.strip().splitlines()[-1])
    assert out["reason_code"] == "prev_hash_chain_mismatch"
    assert "Traceback" not in (v.stdout + v.stderr)


def test_linha_malformada_no_log_exit_3_sem_traceback(tmp_path: Path) -> None:
    log = tmp_path / "bad.jsonl"
    log.write_text("{not-json\n", encoding="utf-8")
    v = py(VERIFY, "--log", str(log))
    assert v.returncode == 3, v.stdout + v.stderr
    out = json.loads(v.stdout.strip().splitlines()[-1])
    assert out["ok"] is False
    assert out["reason_code"] == "malformed_line"
    assert out["exit_code"] == 3
    assert "Traceback" not in (v.stdout + v.stderr)


def test_log_vazio_no_verify_exit_3_nunca_pass(tmp_path: Path) -> None:
    log = tmp_path / "empty.jsonl"
    log.write_text("", encoding="utf-8")
    v = py(VERIFY, "--log", str(log))
    assert v.returncode == 3, v.stdout + v.stderr
    out = json.loads(v.stdout.strip().splitlines()[-1])
    assert out["ok"] is False
    assert out["reason_code"] == "empty_log"
    assert out["exit_code"] == 3
    assert "Traceback" not in (v.stdout + v.stderr)


def test_duplicate_event_id_no_append_exit_2(tmp_path: Path) -> None:
    inp = write_json(tmp_path / "in.json", make_gate_result())
    log = tmp_path / "log.jsonl"
    r1 = py(APPEND, "--input", str(inp), "--log", str(log), "--now", "2026-01-01T00:00:00Z")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    r2 = py(APPEND, "--input", str(inp), "--log", str(log), "--now", "2026-01-01T00:00:00Z")
    assert r2.returncode == 2, r2.stdout + r2.stderr
    out = json.loads(r2.stdout.strip().splitlines()[-1])
    assert out["ok"] is False
    assert out["reason_code"] == "duplicate_event_id"
    assert "Traceback" not in (r2.stdout + r2.stderr)
    # log continua com 1 linha
    assert len(log.read_text(encoding="utf-8").strip().splitlines()) == 1


def test_m8b_actual_dentro_tolerancia_exit_0(tmp_path: Path) -> None:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    # self-comparison: actual == baseline p95 (dentro da tolerância)
    actual = {
        "schema_version": "baseline-f0.v1",
        "measurements": [
            {"name": m["name"], "latency_ms": {"p95": m["latency_ms"]["p95"]}}
            for m in baseline["measurements"]
        ],
    }
    actual_path = write_json(tmp_path / "actual.json", actual)
    r = py(M8B, "--baseline", str(BASELINE), "--actual", str(actual_path), "--profile-match", "skip")
    assert r.returncode == 0, r.stdout + r.stderr
    out = json.loads(r.stdout.strip().splitlines()[0])
    assert out["ok"] is True
    assert out["verdict"] == "pass"
    assert out["exit_code"] == 0


def test_m8b_actual_acima_tolerancia_exit_2(tmp_path: Path) -> None:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    # estoura p95 em 30% (> 20%)
    actual = {
        "schema_version": "baseline-f0.v1",
        "measurements": [
            {"name": m["name"], "latency_ms": {"p95": m["latency_ms"]["p95"] * 1.30}}
            for m in baseline["measurements"]
        ],
    }
    actual_path = write_json(tmp_path / "actual.json", actual)
    r = py(M8B, "--baseline", str(BASELINE), "--actual", str(actual_path), "--profile-match", "skip")
    assert r.returncode == 2, r.stdout + r.stderr
    out = json.loads(r.stdout.strip().splitlines()[0])
    assert out["ok"] is False
    assert out["verdict"] == "blocked"
    assert out["reason_code"] == "regression"
    assert len(out["regressions"]) == len(baseline["measurements"])
    assert "Traceback" not in (r.stdout + r.stderr)


def test_m8b_baseline_malformado_exit_3(tmp_path: Path) -> None:
    bad = write_json(tmp_path / "bad.json", {"schema_version": "nope"})
    actual = write_json(tmp_path / "actual.json", {"measurements": []})
    r = py(M8B, "--baseline", str(bad), "--actual", str(actual))
    assert r.returncode == 3, r.stdout + r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["exit_code"] == 3
    assert "Traceback" not in (r.stdout + r.stderr)


def test_m8b_actual_malformado_exit_3(tmp_path: Path) -> None:
    bad_actual = write_json(tmp_path / "actual.json", {"measurements": []})  # vazio => exit 3
    r = py(M8B, "--baseline", str(BASELINE), "--actual", str(bad_actual))
    assert r.returncode == 3, r.stdout + r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["exit_code"] == 3
    assert out["reason_code"] == "actual_invalid"
    assert "Traceback" not in (r.stdout + r.stderr)


def test_control_plane_f1_class_c_approval_v2_disabled_e_menciona_issue_35() -> None:
    d = json.loads(CONTROL_CONTRACT.read_text(encoding="utf-8"))
    entry = None
    for e in d["entries"]:
        if e["gate"] == "F1-class-c-approval-v2":
            entry = e
            break
    assert entry is not None, "entrada F1-class-c-approval-v2 ausente"
    assert entry["mode"] == "disabled"
    assert entry["decisão"] == "desabilitar"
    assert "issue #35" in entry["evidência"]
    assert "manter disabled" in entry["evidência"].lower()


def test_control_plane_valida_exit_0() -> None:
    r = py(CONTROL)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK control-plane-f3" in (r.stdout + r.stderr)


def test_append_rejeita_log_sem_newline_final_exit_3_nao_corrompe(tmp_path: Path) -> None:
    # cria log válido (1 registro)
    inp1 = write_json(tmp_path / "in1.json", make_gate_result(event_id="evt-001"))
    log = tmp_path / "log.jsonl"
    r1 = py(APPEND, "--input", str(inp1), "--log", str(log), "--now", "2026-01-01T00:00:00Z")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    original = log.read_text(encoding="utf-8")
    assert original.endswith("\n")

    # corrompe: remove newline final (cauda parcial / linha colada)
    corrupted = original.rstrip("\n")
    assert corrupted != ""
    log.write_text(corrupted, encoding="utf-8")

    # tenta append de novo registro => deve falhar fail-closed (exit 3) e NÃO corromper
    inp2 = write_json(tmp_path / "in2.json", make_gate_result(event_id="evt-002"))
    r2 = py(APPEND, "--input", str(inp2), "--log", str(log), "--now", "2026-01-01T00:00:01Z")
    assert r2.returncode == 3, r2.stdout + r2.stderr
    out = json.loads(r2.stdout.strip().splitlines()[-1])
    assert out["ok"] is False
    assert out["reason_code"] == "malformed_existing_log"
    assert "missing_final_newline" in out["message"]
    assert out["exit_code"] == 3
    assert "Traceback" not in (r2.stdout + r2.stderr)

    # arquivo permanece exatamente como estava (sem registro colado)
    assert log.read_text(encoding="utf-8") == corrupted


def test_m8b_actual_parcial_1_de_3_nao_pass_exit_2(tmp_path: Path) -> None:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    assert len(baseline["measurements"]) >= 3
    # apenas 1 de 3 medições (dentro da tolerância) => cobertura incompleta => NÃO PASS
    one = baseline["measurements"][0]
    actual = {
        "schema_version": "baseline-f0.v1",
        "measurements": [
            {"name": one["name"], "latency_ms": {"p95": one["latency_ms"]["p95"]}},
        ],
    }
    actual_path = write_json(tmp_path / "actual.json", actual)
    r = py(M8B, "--baseline", str(BASELINE), "--actual", str(actual_path), "--profile-match", "skip")
    assert r.returncode == 2, r.stdout + r.stderr
    out = json.loads(r.stdout.strip().splitlines()[0])
    assert out["ok"] is False
    assert out["verdict"] == "blocked"
    assert out["exit_code"] == 2
    assert out["reason_code"] == "missing_baseline_measurements_in_actual"
    assert len(out["missing_in_actual"]) == len(baseline["measurements"]) - 1
    assert "Traceback" not in (r.stdout + r.stderr)


def test_m8b_profile_same_sem_fingerprint_no_actual_nao_pass_exit_2(tmp_path: Path) -> None:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    # actual completo (cobertura total) mas SEM environment_fingerprint
    actual = {
        "schema_version": "baseline-f0.v1",
        "measurements": [
            {"name": m["name"], "latency_ms": {"p95": m["latency_ms"]["p95"]}}
            for m in baseline["measurements"]
        ],
    }
    actual_path = write_json(tmp_path / "actual.json", actual)
    # default é --profile-match same
    r = py(M8B, "--baseline", str(BASELINE), "--actual", str(actual_path))
    assert r.returncode == 2, r.stdout + r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["ok"] is False
    assert out["reason_code"] == "profile_unverified"
    assert out["exit_code"] == 2
    assert "Traceback" not in (r.stdout + r.stderr)


def test_m8b_p95_negativo_nao_pass_exit_3(tmp_path: Path) -> None:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    actual = {
        "schema_version": "baseline-f0.v1",
        "measurements": [
            {"name": m["name"], "latency_ms": {"p95": m["latency_ms"]["p95"]}}
            for m in baseline["measurements"]
        ],
    }
    # torna o primeiro p95 negativo
    actual["measurements"][0]["latency_ms"]["p95"] = -1
    actual_path = write_json(tmp_path / "actual.json", actual)
    r = py(M8B, "--baseline", str(BASELINE), "--actual", str(actual_path), "--profile-match", "skip")
    assert r.returncode == 3, r.stdout + r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["ok"] is False
    assert out["exit_code"] == 3
    assert out["reason_code"] == "actual_invalid"
    assert "p95" in out["message"]
    assert "Traceback" not in (r.stdout + r.stderr)


def test_m8b_p95_zero_e_nao_finito_nao_pass_exit_3(tmp_path: Path) -> None:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    # zero
    actual_zero = {
        "schema_version": "baseline-f0.v1",
        "measurements": [
            {"name": m["name"], "latency_ms": {"p95": 0}}
            for m in baseline["measurements"]
        ],
    }
    p_zero = write_json(tmp_path / "actual_zero.json", actual_zero)
    r0 = py(M8B, "--baseline", str(BASELINE), "--actual", str(p_zero), "--profile-match", "skip")
    assert r0.returncode == 3, r0.stdout + r0.stderr
    out0 = json.loads(r0.stdout.strip().splitlines()[-1])
    assert out0["exit_code"] == 3
    assert out0["reason_code"] == "actual_invalid"

    # não-finito (NaN/inf) — JSON não tem NaN literal, mas podemos injetar via string? não.
    # Usamos inf via float no JSON? json.dumps produz Infinity que não é JSON padrão;
    # então testamos via arquivo com literal não-JSON padrão NÃO funciona.
    # Em vez disso, validamos NaN/inf simulando via valor string "NaN"? não, is_number rejeita.
    # Caso realista: inf/nan chegam como número no Python; testamos indiretamente criando
    # um JSON com valor muito grande? Não. Melhor testar via escrita manual de JSON com Infinity
    # não é padrão. Então testamos o caso que conseguimos: zero (acima) e negativo (outro teste).
    # Para cobrir "não-finito" de forma determinística, escrevemos um JSON com null e
    # também testamos via monkeypatch? Não temos monkeypatch.
    # Alternativa: construir actual com p95 = 1e309 (overflow para inf em float) — JSON aceita.
    actual_inf = {
        "schema_version": "baseline-f0.v1",
        "measurements": [
            {"name": m["name"], "latency_ms": {"p95": 1e309}}
            for m in baseline["measurements"]
        ],
    }
    p_inf = write_json(tmp_path / "actual_inf.json", actual_inf)
    rinf = py(M8B, "--baseline", str(BASELINE), "--actual", str(p_inf), "--profile-match", "skip")
    assert rinf.returncode == 3, rinf.stdout + rinf.stderr
    outinf = json.loads(rinf.stdout.strip().splitlines()[-1])
    assert outinf["exit_code"] == 3
    assert outinf["reason_code"] == "actual_invalid"
    assert "Traceback" not in (rinf.stdout + rinf.stderr)


def test_verify_acusa_event_id_duplicado_exit_2(tmp_path: Path) -> None:
    # cria primeiro registro válido via append
    inp1 = write_json(tmp_path / "in1.json", make_gate_result(event_id="evt-dup"))
    log = tmp_path / "log.jsonl"
    r1 = py(APPEND, "--input", str(inp1), "--log", str(log), "--now", "2026-01-01T00:00:00Z")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    first = json.loads(log.read_text(encoding="utf-8").strip().splitlines()[0])

    # craft segundo registro com MESMO event_id, mas encadeado corretamente (hash/prev_hash válidos)
    import hashlib

    def _canonical(obj):
        return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    second = {
        "event_id": "evt-dup",  # duplicado
        "ts": "2026-01-01T00:00:01Z",
        "run_id": "run-1",
        "episode_id": "ep-1",
        "scope_key": "scope.a",
        "gate_name": "F1-gate-result-v1",
        "mode": "report-only",
        "decision": "pass",
        "exit_code": 0,
        "reason_code": "ok2",
        "schema_version": "gate-result.v1",
        "prev_hash": first["hash"],
    }
    base = {k: v for k, v in second.items() if k not in ("hash", "prev_hash")}
    second["hash"] = hashlib.sha256(_canonical(base).encode("utf-8")).hexdigest()
    # sanity: hash válido e prev_hash encadeado
    assert second["hash"] != first["hash"]

    with log.open("a", encoding="utf-8") as fh:
        fh.write(_canonical(second) + "\n")

    v = py(VERIFY, "--log", str(log))
    assert v.returncode == 2, v.stdout + v.stderr
    out = json.loads(v.stdout.strip().splitlines()[-1])
    assert out["ok"] is False
    assert out["reason_code"] == "duplicate_event_id"
    assert out["exit_code"] == 2
    assert out["event_id"] == "evt-dup"
    assert "Traceback" not in (v.stdout + v.stderr)
