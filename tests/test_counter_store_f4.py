"""Testes F4 — Counter Store S14/V2-R6: append-only canônico, replay hash, exaustão.

Critérios de aceite S14:
  (a) replay reproduz mesmo estado/hash (prova cruzada com o validador F1
      `validate-counter-store-v1.py --expected-hash`);
  (b) exaustão produz ação declarada (`declared_actions`);
  (c) exit 3 não incrementa sucesso (não conta, não reseta).
"""
from __future__ import annotations

import fcntl
import importlib.util
import json
import os
import pathlib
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


def first_json(stdout: str) -> dict[str, Any]:
    for line in stdout.splitlines():
        if line.startswith("{"):
            return json.loads(line)
    raise AssertionError(f"sem JSON na saída: {stdout!r}")


def write_store(tmp_path: Path, events: list[dict[str, Any]], name: str = "store.jsonl") -> Path:
    """Grava eventos como linhas canônicas (para cenários que o record recusaria)."""
    store = tmp_path / name
    store.write_text(
        "".join(json.dumps(e, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for e in events),
        encoding="utf-8",
    )
    return store


def write_contract(tmp_path: Path, declared: dict[str, Any]) -> Path:
    """Contrato counter-store com `declared_actions` substituído (cenários P0-4/P0-6)."""
    contract = json.loads((ROOT / "contracts" / "counter-store-v1.json").read_text(encoding="utf-8"))
    contract["declared_actions"] = declared
    path = tmp_path / "contract-custom.json"
    path.write_text(json.dumps(contract, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return path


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
    """Store de exemplo aceito por motor E validador F1 (nenhum counter no teto).

    P0-7: o validador F1 passa a flagrar exaustão em `count >= max`; para provar
    paridade de HASH o exemplo precisa ser válido nos dois caminhos.
    """
    store = tmp_path / "store.jsonl"
    events = [
        make_event(counter_name="retry_flaky_ambiente"),  # count 1 < max_total 4
        make_event(
            event_id="ev-002",
            counter_name="skill_ativacao",
            op="observe",
            value_delta=0,
            ts="2026-12-13T10:00:01+00:00",
        ),  # count 0 < max_per_episode 1
        make_event(
            event_id="ev-003",
            counter_name="retry_flaky_ambiente",
            outcome="error",
            exit_code=3,
            value_delta=0,
            ts="2026-12-13T10:00:02+00:00",
        ),  # errors 1, sem incremento
    ]
    for ev in events:
        r = record(store, ev)
        assert r.returncode == 0, r.stdout + r.stderr
    return store


def test_replay_hash_identico_ao_validador_f1(tmp_path: Path):
    """(S14 a) motor e validador F1 reproduzem o mesmo state hash.

    Prova **determinismo/paridade de implementação** (mesmos inputs => mesmo
    hash nos dois caminhos). NÃO prova integridade do log: hash-chain do
    JSONL é escopo da F5 ([LACUNA hash-chain até F5]).
    """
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


# --------------------------------------------------------------------------- #
# P0-4 — replay/exhaustion validam os eventos contra o contrato (fail-closed)
# --------------------------------------------------------------------------- #


def test_replay_delta_booleano_exit_3(tmp_path: Path):
    """value_delta booleano é malformado (bool não é inteiro) — nunca contar como 1."""
    store = write_store(tmp_path, [make_event(value_delta=True)])
    r = run_store("replay", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr


def test_replay_delta_negativo_exit_3(tmp_path: Path):
    store = write_store(tmp_path, [make_event(value_delta=-1)])
    r = run_store("replay", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr


def test_replay_delta_nao_inteiro_exit_3(tmp_path: Path):
    store = write_store(tmp_path, [make_event(value_delta=1.5)])
    r = run_store("replay", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr


def test_replay_counter_nao_declarado_exit_3(tmp_path: Path):
    """Counter fora de declared_actions => exit 3 (nunca ignorado silenciosamente)."""
    store = write_store(tmp_path, [make_event(counter_name="counter_inventado")])
    r = run_store("replay", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr


def test_replay_campo_desconhecido_exit_3(tmp_path: Path):
    store = write_store(tmp_path, [make_event(counter_extra=1)])
    r = run_store("replay", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr


def test_replay_violacao_semantica_exit_2(tmp_path: Path):
    """Linha com exit 3 + outcome success é violação S14 (record nunca a grava) => exit 2."""
    store = write_store(tmp_path, [make_event(exit_code=3, outcome="success", value_delta=0)])
    r = run_store("replay", "--store", str(store))
    assert r.returncode == 2, r.stdout + r.stderr


def test_exhaustion_counter_nao_declarado_exit_3(tmp_path: Path):
    """Counter desconhecido no exhaustion NÃO é fail-open: exit 3."""
    store = write_store(tmp_path, [make_event(counter_name="counter_inventado")])
    r = run_store("exhaustion", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr


def test_exhaustion_delta_booleano_exit_3(tmp_path: Path):
    store = write_store(tmp_path, [make_event(value_delta=True)])
    r = run_store("exhaustion", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr


def test_exhaustion_max_invalido_exit_3(tmp_path: Path):
    """max não-inteiro no contrato => exit 3 (nunca traceback/exit 1, nunca zero silencioso)."""
    contract = write_contract(tmp_path, {"meu_counter": {"max": "abc", "on_exhaustion": "x"}})
    store = write_store(tmp_path, [make_event(counter_name="meu_counter")])
    r = run_store("exhaustion", "--store", str(store), "--contract", str(contract))
    assert r.returncode == 3, r.stdout + r.stderr


def test_exhaustion_max_ausente_exit_3(tmp_path: Path):
    """Counter declarado sem max não pode ser avaliado => exit 3 (fail-closed)."""
    contract = write_contract(tmp_path, {"meu_counter": {"on_exhaustion": "x"}})
    store = write_store(tmp_path, [make_event(counter_name="meu_counter")])
    r = run_store("exhaustion", "--store", str(store), "--contract", str(contract))
    assert r.returncode == 3, r.stdout + r.stderr


# --------------------------------------------------------------------------- #
# P0-5 — idempotência por event_id (record + replay)
# --------------------------------------------------------------------------- #


def test_record_duplicado_conteudo_identico_nao_anexa(tmp_path: Path):
    """Record repetido com mesmo event_id/conteúdo: sucesso com duplicate:true, sem regravar."""
    store = tmp_path / "store.jsonl"
    ev = make_event()
    r1 = record(store, ev)
    assert r1.returncode == 0, r1.stdout + r1.stderr
    r2 = record(store, ev)
    assert r2.returncode == 0, r2.stdout + r2.stderr
    out = first_json(r2.stdout)
    assert out["duplicate"] is True
    assert out["appended"] is False
    assert len(store.read_text(encoding="utf-8").splitlines()) == 1


def test_record_duplicado_conteudo_divergente_exit_3(tmp_path: Path):
    """Mesmo event_id com conteúdo diferente: conflito de idempotência, nada é anexado."""
    store = tmp_path / "store.jsonl"
    r1 = record(store, make_event())
    assert r1.returncode == 0, r1.stdout + r1.stderr
    r2 = record(store, make_event(value_delta=0))
    assert r2.returncode == 3, r2.stdout + r2.stderr
    assert len(store.read_text(encoding="utf-8").splitlines()) == 1


def test_replay_deduplica_event_id_identico_sem_contar_duas_vezes(tmp_path: Path):
    ev = make_event()
    store = write_store(tmp_path, [ev, ev])
    r = run_store("replay", "--store", str(store), "--print-state")
    assert r.returncode == 0, r.stdout + r.stderr
    state = json.loads(next(ln for ln in r.stdout.splitlines() if ln.startswith("{")))["state"]
    assert len(state) == 1
    assert state[0]["count"] == 1  # duplicata não conta duas vezes


def test_replay_event_id_conteudo_divergente_exit_3(tmp_path: Path):
    store = write_store(tmp_path, [make_event(), make_event(value_delta=0)])
    r = run_store("replay", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr


# --------------------------------------------------------------------------- #
# P0-6 — teto e delta validados ANTES do append (record)
# --------------------------------------------------------------------------- #


def test_record_teto_excedido_exit_2_nada_gravado(tmp_path: Path):
    """skill_ativacao (max_per_episode=1): 2º incremento excede o teto => exit 2, sem append."""
    store = tmp_path / "store.jsonl"
    r1 = record(store, make_event())
    assert r1.returncode == 0, r1.stdout + r1.stderr
    r2 = record(store, make_event(event_id="ev-002"))
    assert r2.returncode == 2, r2.stdout + r2.stderr
    assert len(store.read_text(encoding="utf-8").splitlines()) == 1  # nada gravado


@pytest.mark.parametrize(
    "bad",
    [True, -1, 1.5, "1"],
    ids=["bool", "negativo", "nao-inteiro", "string"],
)
def test_record_delta_invalido_rejeitado_exit_3(tmp_path: Path, bad: Any):
    """value_delta booleano/negativo/não-inteiro/string => exit 3, nada gravado (P0-6)."""
    store = tmp_path / "store.jsonl"
    r = record(store, make_event(value_delta=bad))
    assert r.returncode == 3, r.stdout + r.stderr
    assert not store.exists()


# --------------------------------------------------------------------------- #
# P0-7 — paridade counter-store-f4.py x validate-counter-store-v1.py
# --------------------------------------------------------------------------- #


def test_paridade_delta_booleano_ambos_rejeitam(tmp_path: Path):
    store = write_store(tmp_path, [make_event(value_delta=True)])
    r4 = run_store("replay", "--store", str(store))
    r1 = run_f1("--store", str(store))
    assert r4.returncode == 3, r4.stdout + r4.stderr
    assert r1.returncode == 3, r1.stdout + r1.stderr


def test_paridade_counter_nao_declarado_ambos_rejeitam(tmp_path: Path):
    store = write_store(tmp_path, [make_event(counter_name="counter_inventado")])
    r4 = run_store("replay", "--store", str(store))
    r1 = run_f1("--store", str(store))
    assert r4.returncode == 3, r4.stdout + r4.stderr
    assert r1.returncode == 3, r1.stdout + r1.stderr


def test_paridade_violacao_semantica_ambos_rejeitam_exit_2(tmp_path: Path):
    store = write_store(tmp_path, [make_event(exit_code=3, outcome="success", value_delta=0)])
    r4 = run_store("replay", "--store", str(store))
    r1 = run_f1("--store", str(store))
    assert r4.returncode == 2, r4.stdout + r4.stderr
    assert r1.returncode == 2, r1.stdout + r1.stderr


def test_paridade_exhaustion_igual_max_ambos_bloqueiam(tmp_path: Path):
    """redelegacao_resumo_invalido max=1 com count=1 => F4 exhaustion E F1 bloqueiam (>= max)."""
    store = write_store(tmp_path, [make_event(counter_name="redelegacao_resumo_invalido")])
    r4 = run_store("exhaustion", "--store", str(store))
    r1 = run_f1("--store", str(store))
    assert r4.returncode == 2, r4.stdout + r4.stderr
    assert r1.returncode == 2, r1.stdout + r1.stderr


def test_paridade_exhaustion_max_cycles_ambos_bloqueiam(tmp_path: Path):
    """reconciliacao_gestores (max_cycles=1) com count=1: F1 precisa ler max_cycles como o F4."""
    store = write_store(tmp_path, [make_event(counter_name="reconciliacao_gestores")])
    r4 = run_store("exhaustion", "--store", str(store))
    r1 = run_f1("--store", str(store))
    assert r4.returncode == 2, r4.stdout + r4.stderr
    assert r1.returncode == 2, r1.stdout + r1.stderr


def test_paridade_max_invalido_ambos_rejeitam_exit_3(tmp_path: Path):
    contract = write_contract(tmp_path, {"meu_counter": {"max": "abc", "on_exhaustion": "x"}})
    store = write_store(tmp_path, [make_event(counter_name="meu_counter")])
    r4 = run_store("exhaustion", "--store", str(store), "--contract", str(contract))
    r1 = run_f1("--store", str(store), "--contract", str(contract))
    assert r4.returncode == 3, r4.stdout + r4.stderr
    assert r1.returncode == 3, r1.stdout + r1.stderr


def test_paridade_replay_dedup_mesmo_hash_nos_dois(tmp_path: Path):
    """Duplicata idêntica: os dois caminhos deduplicam e reproduzem o mesmo hash.

    Usa retry_flaky_ambiente (count 1 < max_total 4) para isolar a deduplicação
    da exaustão `>= max`.
    """
    ev = make_event(counter_name="retry_flaky_ambiente")
    store = write_store(tmp_path, [ev, ev])
    r4 = run_store("replay", "--store", str(store))
    assert r4.returncode == 0, r4.stdout + r4.stderr
    h4 = next(ln.split()[1] for ln in r4.stdout.splitlines() if ln.startswith("REPLAY_HASH "))
    r1 = run_f1("--store", str(store), "--expected-hash", h4)
    assert r1.returncode == 0, r1.stdout + r1.stderr
    assert f"REPLAY_HASH {h4}" in r1.stdout


def test_paridade_cauda_corrompida_ambos_rejeitam(tmp_path: Path):
    """P1-3 paridade: linha parcial sem newline final => F4 E F1 rejeitam (exit 3)."""
    store = write_store(tmp_path, [make_event()])
    with store.open("a", encoding="utf-8") as fh:
        fh.write('{"schema_version":"counter-store.v')
    r4 = run_store("replay", "--store", str(store))
    r1 = run_f1("--store", str(store))
    assert r4.returncode == 3, r4.stdout + r4.stderr
    assert r1.returncode == 3, r1.stdout + r1.stderr


# --------------------------------------------------------------------------- #
# P1-1 — lock exclusivo do record, fsync e cauda corrompida (durabilidade)
# --------------------------------------------------------------------------- #


def _load_store_module():
    """Carrega `counter-store-f4.py` in-process (fsync/mkdir/append sob monkeypatch)."""
    spec = importlib.util.spec_from_file_location("counter_store_f4_under_test", STORE_CLI)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_event_file(tmp_path: Path, name: str = "ev.json", **over: Any) -> Path:
    path = tmp_path / name
    path.write_text(
        json.dumps(make_event(**over), ensure_ascii=False, sort_keys=True, separators=(",", ":")),
        encoding="utf-8",
    )
    return path


def canonical_line(obj: dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def store_with_partial_tail(tmp_path: Path, name: str = "store.jsonl") -> Path:
    """Store com 1 linha canônica + cauda parcial SEM newline final (linha corrompida)."""
    store = write_store(tmp_path, [make_event()], name=name)
    with store.open("a", encoding="utf-8") as fh:
        fh.write('{"schema_version":"counter-store.v')
    return store


def test_record_lock_em_uso_exit_3_sem_gravar(tmp_path: Path):
    """P1-1: lock irmão do store mantido por outra gravação => exit 3 (JSON) e NADA é gravado."""
    store = tmp_path / "store.jsonl"
    lock_path = tmp_path / "store.jsonl.lock"
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)  # lock mantido pelo processo de teste
        r = record(store, make_event())
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "lock_indisponivel"
    assert not store.exists()  # sem gravação alguma
    assert "Traceback" not in r.stdout + r.stderr


def test_concorrencia_de_records_serializada_pelo_lock(tmp_path: Path):
    """P1-1: quatro records simultâneos no mesmo store — lock serializa a gravação.

    O store já tem 20k eventos `observe` (contagem 0): sem lock, os quatro
    processos leem em paralelo, todos veem count=0 e todos anexariam (4 linhas /
    quatro exit 0). Com lock: exatamente um exit 0; os demais exit 2 (teto, após
    serialização) ou exit 3 (lock ocupado — nada gravado). Nunca >1 linha, nunca exit 1.
    """
    store = tmp_path / "store.jsonl"
    filler = [
        canonical_line(make_event(event_id=f"fill-{i}", op="observe", value_delta=0)) + "\n" for i in range(20000)
    ]
    store.write_text("".join(filler), encoding="utf-8")
    events = [write_event_file(tmp_path, f"ev{i}.json", event_id=f"ev-par-{i}") for i in range(4)]
    procs = [
        subprocess.Popen(
            [sys.executable, str(STORE_CLI), "record", "--store", str(store), "--input", str(ev)],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for ev in events
    ]
    results = []
    for proc in procs:
        out, err = proc.communicate(timeout=120)
        results.append((proc.returncode, out, err))
    codes = [rc for rc, _, _ in results]
    assert codes.count(0) == 1, results  # apenas UMA gravação vence o lock
    assert all(rc in (0, 2, 3) for rc in codes), results
    assert 1 not in codes, results  # nunca traceback/exit 1
    lines = store.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 20001  # 20k filler + exatamente 1 append serializado
    assert lines[-1] in [canonical_line(make_event(event_id=f"ev-par-{i}")) for i in range(4)]
    assert not any("Traceback" in err for _, _, err in results)


def test_record_fsync_apos_append_e_diretorio_na_criacao(tmp_path: Path, monkeypatch, capsys):
    """P1-1: fsync do arquivo após cada append + fsync do diretório na criação do store."""
    mod = _load_store_module()
    chamadas: list[int] = []
    real_fsync = os.fsync

    def spy(fd: int) -> int:
        chamadas.append(fd)
        return real_fsync(fd)

    monkeypatch.setattr(mod.os, "fsync", spy)
    store = tmp_path / "store.jsonl"

    rc1 = mod.main(["record", "--store", str(store), "--input", str(write_event_file(tmp_path))])
    cap1 = capsys.readouterr()
    assert rc1 == 0, cap1.out + cap1.err
    assert len(chamadas) >= 2, "criação do store exige fsync do arquivo + fsync do diretório"

    n_apos_criacao = len(chamadas)
    rc2 = mod.main(
        [
            "record",
            "--store",
            str(store),
            # counter distinto: skill_ativacao já está em 1 (max_per_episode=1)
            "--input",
            str(write_event_file(tmp_path, "ev2.json", event_id="ev-002", counter_name="retry_flaky_ambiente")),
        ]
    )
    cap2 = capsys.readouterr()
    assert rc2 == 0, cap2.out + cap2.err
    assert len(chamadas) > n_apos_criacao, "append exige fsync do arquivo"


def test_record_falha_fsync_exit_3_json_sem_traceback(tmp_path: Path, monkeypatch, capsys):
    """P1-1/P1-2: falha de escrita (fsync) => JSON em stdout + exit 3, sem traceback, sem truncar."""
    mod = _load_store_module()

    def boom(fd: int) -> int:
        raise OSError(5, "EIO simulado no fsync")

    monkeypatch.setattr(mod.os, "fsync", boom)
    store = tmp_path / "store.jsonl"
    ev = make_event()
    rc = mod.main(["record", "--store", str(store), "--input", str(write_event_file(tmp_path))])
    cap = capsys.readouterr()
    assert rc == 3, cap.out + cap.err
    out = first_json(cap.out)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "falha_escrita"
    assert "Traceback" not in cap.out + cap.err
    # nada é truncado/consertado: se a linha chegou ao arquivo, ela está completa e canônica
    if store.exists():
        assert store.read_text(encoding="utf-8").splitlines() == [canonical_line(ev)]


def test_record_cauda_corrompida_nao_anexa_exit_3(tmp_path: Path):
    """P1-1: record NÃO anexa sobre linha parcial; indica a linha; nunca truncar."""
    store = store_with_partial_tail(tmp_path)
    before = store.read_bytes()
    r = record(store, make_event(event_id="ev-002"))
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "store_corrompido"
    assert "linha 2" in out["error"]  # linha problemática indicada
    assert store.read_bytes() == before  # recuperação é decisão do operador
    assert "Traceback" not in r.stdout + r.stderr


def test_replay_cauda_corrompida_exit_3_indica_linha(tmp_path: Path):
    store = store_with_partial_tail(tmp_path, "replay.jsonl")
    r = run_store("replay", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "store_corrompido"
    assert "linha 2" in out["error"]


def test_exhaustion_cauda_corrompida_exit_3_indica_linha(tmp_path: Path):
    store = store_with_partial_tail(tmp_path, "exh.jsonl")
    r = run_store("exhaustion", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "store_corrompido"
    assert "linha 2" in out["error"]


def test_replay_linha_truncada_com_newline_exit_3_indica_linha(tmp_path: Path):
    """Linha truncada mas terminada em newline (JSON inválido) => exit 3 indicando a linha."""
    store = write_store(tmp_path, [make_event()], "trunc.jsonl")
    with store.open("a", encoding="utf-8") as fh:
        fh.write('{"schema_version":"counter-store.v1","event_id":"ev-trunc"\n')
    r = run_store("replay", "--store", str(store))
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "store_corrompido"
    assert "linha 2" in out["error"]


# --------------------------------------------------------------------------- #
# P1-2 — contrato de erros do store: JSON em stdout + exit 3, nunca traceback
# --------------------------------------------------------------------------- #


def test_record_json_de_entrada_malformado_exit_3_com_json(tmp_path: Path):
    r = subprocess.run(
        [sys.executable, str(STORE_CLI), "record", "--store", str(tmp_path / "s.jsonl"), "--input", "-"],
        input="{bad json",
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "entrada_malformada"
    assert "Traceback" not in r.stdout + r.stderr


def test_record_store_permission_error_exit_3_json(tmp_path: Path, monkeypatch, capsys):
    """P1-2 (achado F_VAL): store ilegível (PermissionError na leitura) => JSON + exit 3."""
    mod = _load_store_module()
    store = tmp_path / "store.jsonl"
    store.write_text(canonical_line(make_event()) + "\n", encoding="utf-8")
    ev = write_event_file(tmp_path)
    real_read_text = pathlib.Path.read_text

    def fake_read_text(self, *args, **kwargs):
        if Path(self) == store:
            raise PermissionError(13, "Permission denied (simulado no store)")
        return real_read_text(self, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "read_text", fake_read_text)
    rc = mod.main(["record", "--store", str(store), "--input", str(ev)])
    cap = capsys.readouterr()
    assert rc == 3, cap.out + cap.err
    out = first_json(cap.out)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "store_ilegivel"
    assert "Traceback" not in cap.out + cap.err


@pytest.mark.skipif(not Path("/proc/1/mem").exists(), reason="/proc/1/mem indisponível (caso F_VAL 2026-12-14)")
def test_record_store_proc_mem_exit_3_json_sem_traceback(tmp_path: Path):
    """Caso real do F_VAL: --store /proc/1/mem (PermissionError) => JSON + exit 3, sem traceback."""
    r = run_store("record", "--store", "/proc/1/mem", "--input", "-", payload=make_event())
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 3
    assert out["reason_code"] in ("store_ilegivel", "lock_indisponivel")
    assert "Traceback" not in r.stdout + r.stderr


def test_record_mkdir_falha_exit_3_json_sem_traceback(tmp_path: Path):
    """P1-2 (achado F_VAL): falha de mkdir do diretório pai => JSON + exit 3, sem traceback."""
    blocker = tmp_path / "arquivo-bloqueador"
    blocker.write_text("x", encoding="utf-8")
    store = blocker / "store.jsonl"  # pai é arquivo => mkdir falha (NotADirectoryError)
    r = record(store, make_event())
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "falha_escrita"
    assert "Traceback" not in r.stdout + r.stderr
    assert not store.exists()


def test_record_proc_inexistente_mkdir_exit_3_json():
    """Mesmo caminho do F_VAL: diretório pai inexistente em /proc => JSON + exit 3."""
    if not Path("/proc").is_dir():
        pytest.skip("/proc indisponível")
    r = run_store("record", "--store", "/proc/nao-existe-x/s.jsonl", "--input", "-", payload=make_event())
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "falha_escrita"
    assert "Traceback" not in r.stdout + r.stderr


def test_record_append_falha_exit_3_json_sem_traceback(tmp_path: Path, monkeypatch, capsys):
    """P1-2: falha de escrita no append (OSError) => JSON + exit 3; nada é anexado."""
    mod = _load_store_module()
    store = tmp_path / "store.jsonl"
    prev = make_event(op="observe", value_delta=0)  # contagem 0 => o incremento chega ao append
    store.write_text(canonical_line(prev) + "\n", encoding="utf-8")
    real_open = pathlib.Path.open

    def fake_open(self, mode="r", *args, **kwargs):
        if "a" in str(mode):
            raise OSError(13, "Permission denied simulado no append")
        return real_open(self, mode, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "open", fake_open)
    rc = mod.main(["record", "--store", str(store), "--input", str(write_event_file(tmp_path, "ev2.json", event_id="ev-002"))])
    cap = capsys.readouterr()
    assert rc == 3, cap.out + cap.err
    out = first_json(cap.out)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "falha_escrita"
    assert "Traceback" not in cap.out + cap.err
    assert store.read_text(encoding="utf-8").splitlines() == [canonical_line(prev)]  # nada anexado


def test_record_contrato_nao_objeto_exit_3_json(tmp_path: Path):
    """Contrato counter-store estruturalmente inválido (lista, não objeto) => JSON + exit 3."""
    contract = tmp_path / "contract-list.json"
    contract.write_text("[]", encoding="utf-8")
    r = run_store(
        "record",
        "--store",
        str(tmp_path / "s.jsonl"),
        "--input",
        "-",
        "--contract",
        str(contract),
        payload=make_event(),
    )
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "contrato_malformado"
    assert "Traceback" not in r.stdout + r.stderr


def test_replay_store_diretorio_exit_3_json(tmp_path: Path):
    """Store ilegível (IsADirectoryError) em replay => JSON + exit 3, sem traceback."""
    d = tmp_path / "dir-store"
    d.mkdir()
    r = run_store("replay", "--store", str(d))
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "store_ilegivel"
    assert "Traceback" not in r.stdout + r.stderr


def test_exhaustion_store_diretorio_exit_3_json(tmp_path: Path):
    d = tmp_path / "dir-store"
    d.mkdir()
    r = run_store("exhaustion", "--store", str(d))
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "store_ilegivel"
    assert "Traceback" not in r.stdout + r.stderr


def test_replay_hash_mismatch_emite_json_exit_2(tmp_path: Path):
    """Bloqueio (hash divergente) também emite JSON em stdout com exit 2 (M4)."""
    store = build_sample_store(tmp_path)
    r = run_store("replay", "--store", str(store), "--expected-hash", "0" * 64)
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 2
    assert out["reason_code"] == "hash_mismatch"
    assert "hash_mismatch" in r.stdout
