"""Testes F4 — Counter Store S14/V2-R6: append-only canônico, replay hash, exaustão.

Critérios de aceite S14:
  (a) replay reproduz mesmo estado/hash (prova cruzada com o validador F1
      `validate-counter-store-v1.py --expected-hash`);
  (b) exaustão produz ação declarada (`declared_actions`);
  (c) exit 3 não incrementa sucesso (não conta, não reseta).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
STORE_CLI = ROOT / "scripts" / "counter-store-f4.py"
F1_VALIDATOR = ROOT / "scripts" / "validate-counter-store-v1.py"


def run_store(*args: str, payload: Any = None) -> subprocess.CompletedProcess[str]:
    inp = json.dumps(payload) if payload is not None else None
    return subprocess.run(
        [sys.executable, str(STORE_CLI), *args],
        input=inp,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def run_f1(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(F1_VALIDATOR), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def make_event(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema_version": "counter-store.v1",
        "event_id": "ev-001",
        "ts": "2026-12-13T10:00:00+00:00",
        "episode_id": "ep-f4",
        "scope_key": "f4",
        "counter_name": "skill_ativacao",
        "op": "increment",
        "outcome": "success",
        "exit_code": 0,
        "value_delta": 1,
    }
    base.update(over)
    return base


def replay_hash(store: Path, now: str | None = None) -> str:
    args = ["replay", "--store", str(store)]
    if now is not None:
        args += ["--now", now]
    r = run_store(*args)
    assert r.returncode == 0, r.stdout + r.stderr
    for line in r.stdout.splitlines():
        if line.startswith("REPLAY_HASH "):
            return line.split()[1]
    raise AssertionError(f"sem REPLAY_HASH: {r.stdout!r}")


def record(store: Path, payload: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    return run_store("record", "--store", str(store), "--input", "-", payload=payload)


# --------------------------------------------------------------------------- #
# record — canônico, malformado (3), violação semântica (2)
# --------------------------------------------------------------------------- #


def test_record_grava_linha_canonica(tmp_path: Path):
    store = tmp_path / "store.jsonl"
    ev = make_event()
    r = record(store, ev)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = store.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert lines[0] == json.dumps(ev, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    # round-trip idêntico ao evento de entrada
    assert json.loads(lines[0]) == ev


def test_record_malformado_exit_3(tmp_path: Path):
    store = tmp_path / "store.jsonl"
    r = record(store, {"op": "increment"})  # campos obrigatórios ausentes
    assert r.returncode == 3, r.stdout + r.stderr
    assert not store.exists()  # nada é gravado


def test_record_campo_desconhecido_exit_3(tmp_path: Path):
    store = tmp_path / "store.jsonl"
    r = record(store, make_event(counter_extra=1))
    assert r.returncode == 3, r.stdout + r.stderr
    assert not store.exists()


def test_record_enum_invalido_exit_3(tmp_path: Path):
    store = tmp_path / "store.jsonl"
    r = record(store, make_event(outcome="maybe"))
    assert r.returncode == 3, r.stdout + r.stderr
    assert not store.exists()


def test_record_exit3_como_sucesso_e_violacao_exit_2(tmp_path: Path):
    """S14: exit 3 nunca conta como sucesso — recusado no record (exit 2)."""
    store = tmp_path / "store.jsonl"
    r = record(store, make_event(op="increment", outcome="success", exit_code=3))
    assert r.returncode == 2, r.stdout + r.stderr
    assert not store.exists()


def test_record_observe_com_delta_e_violacao_exit_2(tmp_path: Path):
    store = tmp_path / "store.jsonl"
    r = record(store, make_event(op="observe", value_delta=1))
    assert r.returncode == 2, r.stdout + r.stderr
    assert not store.exists()


def test_record_sem_input_exit_3():
    r = run_store("record", "--store", "/tmp/opencode/f4-sim/nao-usado.jsonl")
    assert r.returncode == 3


# --------------------------------------------------------------------------- #
# Critério (a) — replay com hash idêntico (prova cruzada com validador F1)
# --------------------------------------------------------------------------- #


def build_sample_store(tmp_path: Path) -> Path:
    store = tmp_path / "store.jsonl"
    events = [
        make_event(),
        make_event(
            event_id="ev-002",
            counter_name="redelegacao_resumo_invalido",
            ts="2026-12-13T10:00:01+00:00",
        ),
        make_event(
            event_id="ev-003",
            counter_name="retry_flaky_ambiente",
            outcome="error",
            exit_code=3,
            value_delta=0,
            ts="2026-12-13T10:00:02+00:00",
        ),
    ]
    for ev in events:
        r = record(store, ev)
        assert r.returncode == 0, r.stdout + r.stderr
    return store


def test_replay_hash_identico_ao_validador_f1(tmp_path: Path):
    """(S14 a) motor e validador F1 reproduzem o mesmo state hash."""
    store = build_sample_store(tmp_path)
    h = replay_hash(store)
    r = run_f1("--store", str(store), "--expected-hash", h)
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"REPLAY_HASH {h}" in r.stdout
    assert "OK counter-store-v1" in r.stdout


def test_replay_hash_identico_com_now_fixo(tmp_path: Path):
    store = build_sample_store(tmp_path)
    now = "2026-12-13T12:00:00+00:00"
    h = replay_hash(store, now=now)
    r = run_f1("--store", str(store), "--expected-hash", h, "--now", now)
    assert r.returncode == 0, r.stdout + r.stderr


def test_replay_deterministico_mesmo_hash_duas_vezes(tmp_path: Path):
    store = build_sample_store(tmp_path)
    assert replay_hash(store) == replay_hash(store)


def test_replay_hash_errado_exit_2(tmp_path: Path):
    store = build_sample_store(tmp_path)
    r = run_store("replay", "--store", str(store), "--expected-hash", "0" * 64)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "hash_mismatch" in r.stdout


def test_replay_store_malformado_exit_3(tmp_path: Path):
    store = tmp_path / "bad.jsonl"
    store.write_text("{not json\n", encoding="utf-8")
    r = run_store("replay", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr


def test_replay_store_inexistente_exit_3(tmp_path: Path):
    r = run_store("replay", "--store", str(tmp_path / "nao-existe.jsonl"))
    assert r.returncode == 3


# --------------------------------------------------------------------------- #
# Critério (c) — exit 3 não incrementa sucesso e não reseta
# --------------------------------------------------------------------------- #


def test_exit3_nao_incrementa_nem_reseta(tmp_path: Path):
    store = tmp_path / "store.jsonl"
    r1 = record(store, make_event(counter_name="retry_flaky_ambiente", value_delta=1))
    assert r1.returncode == 0, r1.stdout + r1.stderr
    r2 = record(
        store,
        make_event(
            event_id="ev-erro",
            counter_name="retry_flaky_ambiente",
            outcome="error",
            exit_code=3,
            value_delta=0,
        ),
    )
    assert r2.returncode == 0, r2.stdout + r2.stderr  # evento de erro é válido (não é sucesso)

    # replay via motor: count permanece 1; errors registra o exit 3; sem reset
    r = run_store("replay", "--store", str(store), "--print-state")
    assert r.returncode == 0, r.stdout + r.stderr
    state_line = next(ln for ln in r.stdout.splitlines() if ln.startswith("{"))
    state = json.loads(state_line)["state"]
    assert len(state) == 1
    assert state[0]["count"] == 1  # exit 3 não incrementou
    assert state[0]["errors"] == 1  # registrado como erro, sem reset do count
    assert state[0]["last_event_id"] == "ev-erro"

    # validador F1 concorda: store válido (exit 0) e sem incremento indevido
    r_f1 = run_f1("--store", str(store))
    assert r_f1.returncode == 0, r_f1.stdout + r_f1.stderr


# --------------------------------------------------------------------------- #
# Critério (b) — exaustão aplica declared_actions
# --------------------------------------------------------------------------- #


def test_exhaustion_aplica_acao_declarada_exit_2(tmp_path: Path):
    """redelegacao_resumo_invalido (max=1) ao chegar em 1 => ação declarada."""
    store = tmp_path / "store.jsonl"
    r = record(store, make_event(counter_name="redelegacao_resumo_invalido"))
    assert r.returncode == 0, r.stdout + r.stderr
    r = run_store("exhaustion", "--store", str(store))
    assert r.returncode == 2, r.stdout + r.stderr
    assert "EXHAUSTED counter=redelegacao_resumo_invalido" in r.stdout
    assert "action=escalate_user_with_contract_evidence" in r.stdout
    assert "BLOCKED counter-store-f4" in r.stdout


def test_exhaustion_abaixo_do_max_exit_0(tmp_path: Path):
    """skill_ativacao (max_per_episode=1) com 0 incrementos => não exausta."""
    store = tmp_path / "store.jsonl"
    r = record(store, make_event(op="observe", outcome="success", value_delta=0))
    assert r.returncode == 0, r.stdout + r.stderr
    r = run_store("exhaustion", "--store", str(store))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "exhaustion none" in r.stdout


def test_exhaustion_retry_flaky_no_maximo_exit_2(tmp_path: Path):
    store = tmp_path / "store.jsonl"
    for i in range(4):  # max_total=4
        r = record(store, make_event(event_id=f"ev-retry-{i}", counter_name="retry_flaky_ambiente"))
        assert r.returncode == 0, r.stdout + r.stderr
    r = run_store("exhaustion", "--store", str(store))
    assert r.returncode == 2, r.stdout + r.stderr
    assert "action=blocked_or_partial_with_diagnosis" in r.stdout


def test_exhaustion_store_malformado_exit_3(tmp_path: Path):
    store = tmp_path / "bad.jsonl"
    store.write_text("[]\n", encoding="utf-8")  # lista, não objeto
    r = run_store("exhaustion", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr


def test_exhaustion_store_inexistente_exit_3(tmp_path: Path):
    r = run_store("exhaustion", "--store", str(tmp_path / "nao-existe.jsonl"))
    assert r.returncode == 3
