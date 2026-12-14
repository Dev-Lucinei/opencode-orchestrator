"""Testes F4 — Motor FSM: transition-gates (S15/M2/V2-R4) + guardas checkable (S4/§4.3).

Cobrem o go/no-go da F4:
  1. 13 testes de eventos (1 positivo por evento) + negativos cruzados
     synthesize/accept (V2-R4/S15);
  3. transition-gates conforme S15 (fora da matriz => 2, pré-condição falsa => 2,
     verdadeira => 0, malformado => 3) e `validate-transition-set` exit 0;
  4. guardas checkable executáveis (6) vs checkable:false por protocolo/registro
     (NÃO prometidas como gate executável);
  6. runbook mínimo F4 versionado (V2-R8).
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
MOTOR = ROOT / "scripts" / "fsm-gate-motor-f4.py"
VALIDATOR_TSET = ROOT / "scripts" / "validate-transition-set.py"
CONTRACT_TG = ROOT / "contracts" / "transition-gate-v1.json"
RUNBOOK = ROOT / "docs" / "RUNBOOK-F4-FSM-MOTOR-STORE.md"


def run_motor(*args: str, payload: Any = None) -> subprocess.CompletedProcess[str]:
    inp = json.dumps(payload) if payload is not None else None
    return subprocess.run(
        [sys.executable, str(MOTOR), *args],
        input=inp,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def gate(payload: Any) -> subprocess.CompletedProcess[str]:
    return run_motor("--mode", "gate", "--input", "-", payload=payload)


def run_guard(payload: Any, *extra: str) -> subprocess.CompletedProcess[str]:
    return run_motor("--mode", "guard", "--input", "-", *extra, payload=payload)


def _gh8_store(tmp_path: Path, activations: int, episode: str = "ep-f4") -> Path:
    """Counter-store de teste com `episode` conhecido e `activations` incrementos de skill_ativacao."""
    store = tmp_path / f"gh8-{activations}.jsonl"
    events: list[dict[str, Any]] = [
        {
            "schema_version": "counter-store.v1",
            "event_id": "ev-seed",
            "ts": "2026-12-14T10:00:00+00:00",
            "episode_id": episode,
            "scope_key": "f4",
            "counter_name": "skill_ativacao",
            "op": "observe",
            "outcome": "success",
            "exit_code": 0,
            "value_delta": 0,
        }
    ]
    for i in range(activations):
        events.append(
            {
                "schema_version": "counter-store.v1",
                "event_id": f"ev-act-{i}",
                "ts": f"2026-12-14T10:00:0{i + 1}+00:00",
                "episode_id": episode,
                "scope_key": "f4",
                "counter_name": "skill_ativacao",
                "op": "increment",
                "outcome": "success",
                "exit_code": 0,
                "value_delta": 1,
            }
        )
    store.write_text(
        "".join(json.dumps(e, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for e in events),
        encoding="utf-8",
    )
    return store


def first_json(stdout: str) -> dict[str, Any]:
    for line in stdout.splitlines():
        if line.startswith("{"):
            return json.loads(line)
    raise AssertionError(f"sem JSON na saída: {stdout!r}")


# --------------------------------------------------------------------------- #
# Critério 1 — 13 eventos positivos (pré-condição verdadeira => exit 0)
# --------------------------------------------------------------------------- #

EVENT_CASES: list[tuple[str, str, dict[str, Any]]] = [
    ("classify", "F_IN", {"envelope": {"classe_autonomia": "B", "objetivo": "testar F4"}, "gate_class_c_blocked": False}),
    (
        "block_class_c",
        "F_IN",
        {"envelope": {"classe_autonomia": "C"}, "human_gate_required": True, "approval_explicit": False},
    ),
    ("clarify", "F_IN", {"ambiguity_critical": True, "socratic_rounds": 0}),
    ("plan", "F_CTX", {"context_pack": {"p": 1}, "p0_p2_preserved": True, "blocking_lacuna": False}),
    ("block_lacuna", "F_CTX", {"blocking_lacuna": True}),
    (
        "route",
        "F_PLAN",
        {"task_graph": {"t": 1}, "delegation_target_selected": True, "context_budget": {"class": "C5"}},
    ),
    (
        "execute_local",
        "F_PLAN",
        {"execution_local_permitted": True, "gate_class_c_blocked": False, "delegation_not_required": True},
    ),
    ("dispatch", "F_ROUTE", {"dispatch_plan": {"d": 1}, "agent_selected": True, "expected_evidence": "cmd: pytest"}),
    ("validate", "F_EXEC", {"exec_result": {"r": 1}}),
    (
        "redelegate_r11",
        "F_VAL",
        {"summary_invalid_r1_r10": True, "redelegacao_resumo_invalido": 0, "episode_budget_available": True},
    ),
    (
        "replan",
        "F_VAL",
        {"validation_decision": {"decisao": "replanejar"}, "replan_possible": True, "episode_budget_available": True},
    ),
    ("synthesize", "F_VAL", {"validation_decision": {"decisao": "aceitar"}}),
    (
        "accept",
        "F_VAL",
        {"validation_decision": {"decisao": "aceitar"}, "evidence_sufficient": True, "human_gate_required": False},
    ),
]


@pytest.mark.parametrize(
    "event,state,payload",
    EVENT_CASES,
    ids=[c[0] for c in EVENT_CASES],
)
def test_evento_positivo_exit_0(event: str, state: str, payload: dict[str, Any]):
    """13 testes de eventos: pré-condição verdadeira => exit 0 (M2/S15)."""
    r = gate({"event": event, "state": state, **payload})
    assert r.returncode == 0, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["decision"] == "allowed"
    assert out["exit_code"] == 0
    assert out["precondition_result"] is True
    assert out["reason_code"] == "precondition_true"
    matrix = json.loads(CONTRACT_TG.read_text(encoding="utf-8"))
    expect = next(t for t in matrix["transitions"] if t["event"] == event)
    assert out["to"] == expect["to"]
    assert out["from"] == state
    assert "OK fsm-gate-motor" in r.stdout


# --------------------------------------------------------------------------- #
# Critério 1 — negativos cruzados synthesize/accept (distinção semântica)
# --------------------------------------------------------------------------- #


def test_sintetize_decisao_fora_da_lista_exit_2():
    r = gate({"event": "synthesize", "state": "F_VAL", "validation_decision": {"decisao": "pendente"}})
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "precondition_false"
    assert out["decision"] == "blocked"


def test_sintetize_por_motivo_orcamento_exit_0():
    """`motivo_fechamento=fechado_por_orcamento` satisfaz synthesize mesmo sem decisão válida."""
    r = gate(
        {
            "event": "synthesize",
            "state": "F_VAL",
            "validation_decision": {"decisao": "pendente"},
            "motivo_fechamento": "fechado_por_orcamento",
        }
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert first_json(r.stdout)["precondition_result"] is True


def test_aceitar_evidencia_insuficiente_exit_2():
    r = gate(
        {
            "event": "accept",
            "state": "F_VAL",
            "validation_decision": {"decisao": "aceitar"},
            "evidence_sufficient": False,
            "human_gate_required": False,
        }
    )
    assert r.returncode == 2, r.stdout + r.stderr
    assert first_json(r.stdout)["reason_code"] == "precondition_false"


def test_aceitar_gate_humano_pendente_exit_2():
    r = gate(
        {
            "event": "accept",
            "state": "F_VAL",
            "validation_decision": {"decisao": "aceitar"},
            "evidence_sufficient": True,
            "human_gate_required": True,
        }
    )
    assert r.returncode == 2, r.stdout + r.stderr
    assert first_json(r.stdout)["reason_code"] == "precondition_false"


def test_distincao_semantica_escalar_sintetize_0_aceitar_2():
    """Caso válido para synthesize mas não para accept (decisao=escalar)."""
    payload = {
        "event": "synthesize",
        "state": "F_VAL",
        "validation_decision": {"decisao": "escalar"},
        "evidence_sufficient": True,
        "human_gate_required": False,
    }
    r_s = gate(payload)
    r_a = gate({**payload, "event": "accept"})
    assert r_s.returncode == 0, r_s.stdout + r_s.stderr
    assert r_a.returncode == 2, r_a.stdout + r_a.stderr
    assert first_json(r_s.stdout)["precondition_result"] is True
    assert first_json(r_a.stdout)["precondition_result"] is False


# --------------------------------------------------------------------------- #
# Critério 3 — regras S15: fora da matriz / estado / malformado
# --------------------------------------------------------------------------- #


def test_evento_fora_da_matriz_exit_2():
    r = gate({"event": "fly_to_moon", "state": "F_IN"})
    assert r.returncode == 2, r.stdout + r.stderr
    assert first_json(r.stdout)["reason_code"] == "outside_matrix"


def test_estado_nao_origina_transicao_exit_2():
    """Transição não listada a partir do estado atual => exit 2 (S15)."""
    r = gate({"event": "dispatch", "state": "F_IN"})
    assert r.returncode == 2, r.stdout + r.stderr
    assert first_json(r.stdout)["reason_code"] == "state_not_in_matrix"


def test_precondicao_falsa_exit_2():
    r = gate(
        {
            "event": "classify",
            "state": "F_IN",
            "envelope": {"classe_autonomia": "Z", "objetivo": "x"},
            "gate_class_c_blocked": False,
        }
    )
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "precondition_false"
    assert out["precondition_result"] is False


def test_malformado_json_exit_3():
    r = subprocess.run(
        [sys.executable, str(MOTOR), "--mode", "gate", "--input", "-"],
        input="{bad json",
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert r.returncode == 3, r.stdout + r.stderr


@pytest.mark.parametrize("payload", [{}, {"event": "classify"}, {"event": 7, "state": "F_IN"}, {"event": "classify", "state": ""}], ids=["sem-evento-sem-state", "sem-state", "event-inteiro", "state-vazio"])
def test_malformado_campos_exit_3(payload: dict[str, Any]):
    r = gate(payload)
    assert r.returncode == 3, r.stdout + r.stderr


def test_gate_sem_input_exit_3():
    r = run_motor("--mode", "gate")
    assert r.returncode == 3


# --------------------------------------------------------------------------- #
# Critério 3 — motor consome a matriz; transition-set F1 continua exit 0
# --------------------------------------------------------------------------- #


def test_validate_transition_set_continua_exit_0():
    r = subprocess.run(
        [sys.executable, str(VALIDATOR_TSET)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "events=13" in r.stdout and "pairs=12" in r.stdout


def test_map_publica_tabela_evento_precondicao():
    """V2-R4: tabela evento -> pré-condição publicada (13 eventos, 12 pares)."""
    r = run_motor("--mode", "map")
    assert r.returncode == 0, r.stdout + r.stderr
    rows = json.loads(r.stdout.splitlines()[0])
    assert len(rows) == 13
    for row in rows:
        assert row["event"] and row["from"] and row["to"]
        assert isinstance(row["precondition_observable"], str) and row["precondition_observable"].strip()
        assert row["exit_on_block"] == 2
    pairs = {(row["from"], row["to"]) for row in rows}
    assert len(pairs) == 12
    synth = next(r_ for r_ in rows if r_["event"] == "synthesize")
    accept = next(r_ for r_ in rows if r_["event"] == "accept")
    assert synth["precondition_observable"] != accept["precondition_observable"]
    assert "evidence_sufficient" in accept["precondition_observable"]


def test_registro_log_append_only(tmp_path: Path):
    log = tmp_path / "reg.jsonl"
    payload = {"event": "classify", "state": "F_IN", "envelope": {"classe_autonomia": "B", "objetivo": "log"}, "gate_class_c_blocked": False}
    r = run_motor("--mode", "gate", "--input", "-", "--log", str(log), "--now", "2026-12-13T12:00:00+00:00", payload=payload)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["ts"] == "2026-12-13T12:00:00+00:00"
    assert entry["event"] == "classify"
    assert entry["exit_code"] == 0
    # serialização canônica: chaves ordenadas
    assert lines[0] == json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


# --------------------------------------------------------------------------- #
# Critério 4 — guardas checkable:true executáveis (6)
# --------------------------------------------------------------------------- #

GUARD_ALLOW: list[tuple[str, dict[str, Any]]] = [
    # P0-3: apenas G-H8 permanece executável — deriva activation_count/same_episode
    # do counter-store (--store explícito). G-H3/G-H4/G-H7/G-H9/G-H10 foram
    # rebaixadas para protocol_only (entradas decisivas autorreportadas, sem fonte
    # externa conferível — [LACUNA fonte externa]).
    ("G-H8", {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0}),
]

GUARD_BLOCK: list[tuple[str, dict[str, Any]]] = [
    ("G-H8", {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 1}),
]

# P0-3: guardas com entrada decisiva autorreportada e sem fonte externa conferível.
# Contrato fsm.v1.json marca checkable:true; o motor as rebaixa para protocol_only.
DOWNGRADED_GUARDS = ["G-H3", "G-H4", "G-H7", "G-H9", "G-H10"]


@pytest.mark.parametrize("guard,payload", GUARD_ALLOW, ids=[g for g, _ in GUARD_ALLOW])
def test_guarda_checkable_permite_exit_0(guard: str, payload: dict[str, Any], tmp_path: Path):
    args = ["--mode", "guard", "--input", "-"]
    if guard == "G-H8":
        args += ["--store", str(_gh8_store(tmp_path, int(payload.get("activation_count", 0))))]
    r = run_motor(*args, payload=payload)
    assert r.returncode == 0, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["checkable"] is True
    assert out["executed"] is True
    assert out["handling"] == "executable_gate"
    assert out["exit_code"] == 0


@pytest.mark.parametrize("guard,payload", GUARD_BLOCK, ids=[g for g, _ in GUARD_BLOCK])
def test_guarda_checkable_bloqueia_exit_2(guard: str, payload: dict[str, Any], tmp_path: Path):
    args = ["--mode", "guard", "--input", "-"]
    if guard == "G-H8":
        args += ["--store", str(_gh8_store(tmp_path, int(payload.get("activation_count", 0))))]
    r = run_motor(*args, payload=payload)
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["checkable"] is True
    assert out["executed"] is True
    assert out["reason_code"] == "guard_block"
    assert out["exit_code"] == 2


# --------------------------------------------------------------------------- #
# Critério 4 — checkable:false (G-H1/G-H2/G-H5/G-H6): protocolo/registro,
# SEM prometer gate executável
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("guard", ["G-H1", "G-H2", "G-H5", "G-H6"])
def test_guarda_nao_checkable_eh_protocolo_nao_gate(guard: str):
    """Solicitação de gate executável para checkable:false => exit 2, não executado.

    Reflete [LACUNA guardas não-executáveis]: o motor registra por protocolo e
    NÃO afirma enforcement executável para estas guardas.
    """
    r = run_motor("--mode", "guard", "--input", "-", payload={"guard": guard, "nota": "registro"})
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["checkable"] is False
    assert out["executed"] is False
    assert out["handling"] == "protocol_only"
    assert out["reason_code"] == "guard_not_checkable_protocol_only"
    assert out["exit_code"] == 2
    # não há decisão de gate para estas guardas
    assert "decision" not in out or out["decision"] == "protocol_only_not_executable"
    assert "LACUNA guardas não-executáveis" in out["registro"]


def test_guarda_desconhecida_exit_3():
    r = run_motor("--mode", "guard", "--input", "-", payload={"guard": "G-Z99"})
    assert r.returncode == 3, r.stdout + r.stderr
    assert first_json(r.stdout)["reason_code"] == "unknown_guard"


def test_guarda_checkable_entrada_malformada_exit_3():
    # G-H8 sem episode_id: entrada malformada => exit 3 (mesmo sem --store)
    r = run_guard({"guard": "G-H8", "skill": "loop-spec"})
    assert r.returncode == 3, r.stdout + r.stderr


def test_guarda_sem_campo_guard_exit_3():
    r = run_motor("--mode", "guard", "--input", "-", payload={"nota": "sem guard"})
    assert r.returncode == 3, r.stdout + r.stderr


def test_guards_contrato_fsm_bate_com_o_motor():
    """Sincronia P0-3: as 6 checkable:true do contrato são conhecidas do motor.

    Apenas G-H8 permanece executável (deriva do counter-store); G-H3/G-H4/G-H7/
    G-H9/G-H10 têm entrada decisiva autorreportada sem fonte externa conferível e
    foram rebaixadas para protocol_only (checkable:false, executed:false).
    """
    fsm = json.loads((ROOT / "contracts" / "fsm.v1.json").read_text(encoding="utf-8"))
    checkable = sorted(g for g, spec in fsm["guards"].items() if spec.get("checkable") is True)
    non_checkable = sorted(g for g, spec in fsm["guards"].items() if spec.get("checkable") is not True)
    assert checkable == ["G-H10", "G-H3", "G-H4", "G-H7", "G-H8", "G-H9"]
    assert non_checkable == ["G-H1", "G-H2", "G-H5", "G-H6"]
    # motor executa apenas G-H8 (allow/block acima); as demais são rebaixadas
    assert {g for g, _ in GUARD_ALLOW} == {"G-H8"}
    assert {g for g, _ in GUARD_BLOCK} == {"G-H8"}
    assert DOWNGRADED_GUARDS == ["G-H3", "G-H4", "G-H7", "G-H9", "G-H10"]
    assert set(DOWNGRADED_GUARDS) | {"G-H8"} == set(checkable)


# --------------------------------------------------------------------------- #
# Critério 6 — runbook mínimo F4 (V2-R8)
# --------------------------------------------------------------------------- #


def test_runbook_f4_v2_r8_minimum_fields():
    assert RUNBOOK.is_file(), f"runbook ausente: {RUNBOOK}"
    text = RUNBOOK.read_text(encoding="utf-8")
    required = ["Propósito", "Pré-req", "Comandos", "Stop", "Artefatos", "Owner", "Rollback", "Simulação"]
    for section in required:
        assert section.lower() in text.lower(), f"seção ausente no runbook: {section}"


# --------------------------------------------------------------------------- #
# P0-1 — G-H8 deriva activation_count/same_episode do counter-store (--store)
# --------------------------------------------------------------------------- #


def test_gh8_sem_flag_store_fail_closed_exit_2():
    """Sem --store o motor não pode derivar nada => fail-closed exit 2 (não default permissivo)."""
    r = run_guard({"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0})
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "store_unavailable"
    assert out["executed"] is False
    assert out["exit_code"] == 2


def test_gh8_store_inexistente_fail_closed_exit_2(tmp_path: Path):
    r = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0},
        "--store",
        str(tmp_path / "nao-existe.jsonl"),
    )
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "store_unavailable"
    assert out["executed"] is False


def test_gh8_episodio_desconhecido_fail_closed_exit_2(tmp_path: Path):
    """Episódio que não consta no store => exit 2 (episódio desconhecido, sem default permissivo)."""
    store = tmp_path / "vazio.jsonl"
    store.write_text("", encoding="utf-8")
    r = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0},
        "--store",
        str(store),
    )
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "episode_unknown"
    assert out["executed"] is False


def test_gh8_store_malformado_exit_3(tmp_path: Path):
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{not json\n", encoding="utf-8")
    r = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0},
        "--store",
        str(bad),
    )
    assert r.returncode == 3, r.stdout + r.stderr


def test_gh8_contagem_derivada_do_store_permitir(tmp_path: Path):
    """Episódio conhecido com 0 ativações gravadas => allow (contagem vem do store)."""
    store = _gh8_store(tmp_path, activations=0)
    r = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0},
        "--store",
        str(store),
    )
    assert r.returncode == 0, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["executed"] is True
    assert out["activation_count"] == 0
    assert out["same_episode"] is True
    assert out["exit_code"] == 0


def test_gh8_repeticao_no_mesmo_episodio_bloqueia_exit_2(tmp_path: Path):
    """1 ativação já gravada no episódio => D4 bloqueia repetição (contagem do store)."""
    store = _gh8_store(tmp_path, activations=1)
    r = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 1},
        "--store",
        str(store),
    )
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["executed"] is True
    assert out["activation_count"] == 1
    assert out["reason_code"] == "guard_block"


def test_gh8_payload_divergente_do_store_exit_2(tmp_path: Path):
    """Payload afirma activation_count=0 mas o store tem 1 => exit 2 (divergência, store é fonte)."""
    store = _gh8_store(tmp_path, activations=1)
    r = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0},
        "--store",
        str(store),
    )
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "store_divergence"
    assert out["store_activation_count"] == 1
    assert out["payload_activation_count"] == 0


def test_gh8_mesmo_episodio_divergente_payload_exit_2(tmp_path: Path):
    """Payload afirma same_episode=false com episódio conhecido no store => exit 2 (divergência)."""
    store = _gh8_store(tmp_path, activations=0)
    r = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "same_episode": False},
        "--store",
        str(store),
    )
    assert r.returncode == 2, r.stdout + r.stderr
    assert first_json(r.stdout)["reason_code"] == "store_divergence"


def test_gh8_caminho_do_store_so_por_flag_cli(tmp_path: Path):
    """Caminho do store é parâmetro CLI; campo `store` no payload avaliado é ignorado como fonte."""
    store = _gh8_store(tmp_path, activations=0)
    payload = {
        "guard": "G-H8",
        "episode_id": "ep-f4",
        "skill": "loop-spec",
        "activation_count": 0,
        "store": str(tmp_path / "injetado-pelo-payload.jsonl"),
    }
    r = run_guard(payload, "--store", str(store))
    assert r.returncode == 0, r.stdout + r.stderr
    # sem --store, o campo no payload NÃO substitui a fonte => fail-closed
    r2 = run_guard(payload)
    assert r2.returncode == 2, r2.stdout + r2.stderr
    assert first_json(r2.stdout)["reason_code"] == "store_unavailable"


def test_gh8_store_com_linha_sem_episode_id_exit_3(tmp_path: Path):
    """Linha sem episode_id não sustenta derivação => malformado exit 3 (fail-closed, sem default)."""
    store = tmp_path / "sem-episode.jsonl"
    ev = {
        "schema_version": "counter-store.v1",
        "event_id": "ev-x",
        "ts": "2026-12-14T10:00:00+00:00",
        "scope_key": "f4",
        "counter_name": "skill_ativacao",
        "op": "observe",
        "outcome": "success",
        "exit_code": 0,
        "value_delta": 0,
    }
    store.write_text(json.dumps(ev, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    r = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0},
        "--store",
        str(store),
    )
    assert r.returncode == 3, r.stdout + r.stderr


# --------------------------------------------------------------------------- #
# P0-2 — G-H7 sem autoatestação de token: rebaixada para protocol_only
# --------------------------------------------------------------------------- #


def test_gh7_rebaixada_protocol_only_exit_2():
    """G-H7 não tem fonte de token fora do controle do chamador => protocol_only (não allow)."""
    r = run_guard(
        {
            "guard": "G-H7",
            "skill": "critica-construciva",
            "activation_requested": True,
            "trigger_verifiable": True,
        }
    )
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["executed"] is False
    assert out["checkable"] is False
    assert out["contract_checkable"] is True
    assert out["handling"] == "protocol_only"
    assert out["reason_code"] == "guard_no_trusted_source_protocol_only"
    assert out["exit_code"] == 2
    assert "LACUNA" in out["registro"]


def test_gh7_expected_token_nao_produz_allow_e_nao_vaza():
    """expected_token no payload é ignorado como fonte, registrado na saída e nunca impresso."""
    token = "PLACEHOLDER_EXPECTED_VALUE"
    r = run_guard(
        {
            "guard": "G-H7",
            "skill": "loop-spec",
            "activation_requested": True,
            "trigger_verifiable": True,
            "expected_token": token,
        }
    )
    assert r.returncode == 2, r.stdout + r.stderr
    assert token not in r.stdout
    assert token not in r.stderr
    out = first_json(r.stdout)
    assert out["executed"] is False
    assert out["exit_code"] == 2
    assert "expected_token" in out.get("ignored_self_asserted_fields", [])


# --------------------------------------------------------------------------- #
# P0-3 — inventário: guardas sem fonte externa conferível => protocol_only
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "guard,payload",
    [
        ("G-H3", {"guard": "G-H3", "evidence_status": "current", "proposed_work_status": "done"}),
        ("G-H4", {"guard": "G-H4", "conflicting_sources": False}),
        ("G-H9", {"guard": "G-H9", "summary_present": True, "summary_valid": True, "redelegacao_resumo_invalido": 0}),
        ("G-H10", {"guard": "G-H10", "classe_autonomia": "A", "irreversible_action": False}),
    ],
    ids=["G-H3", "G-H4", "G-H9", "G-H10"],
)
def test_guardas_sem_fonte_externa_rebaixadas_protocol_only(guard: str, payload: dict[str, Any]):
    """Entradas decisivas autorreportadas, sem fonte externa conferível => protocol_only (exit 2)."""
    r = run_guard(payload)
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["checkable"] is False
    assert out["contract_checkable"] is True
    assert out["executed"] is False
    assert out["handling"] == "protocol_only"
    assert out["reason_code"] == "guard_no_trusted_source_protocol_only"
    assert out["exit_code"] == 2
    assert "LACUNA" in out["registro"]


def test_runbook_inventario_p0_3_cobre_10_guardas():
    """P0-3: seção de inventário de fontes de verdade no runbook, com as 10 guardas G-H*."""
    text = RUNBOOK.read_text(encoding="utf-8")
    match = re.search(r"^## Inventário de fontes de verdade.*$", text, flags=re.MULTILINE)
    assert match, "seção de inventário P0-3 ausente no runbook"
    start = match.start()
    nxt = re.search(r"^## ", text[match.end():], flags=re.MULTILINE)
    section = text[start : match.end() + (nxt.start() if nxt else len(text))]
    for i in range(1, 11):
        assert f"G-H{i}" in section, f"guarda G-H{i} ausente no inventário"
    assert "checkable" in section
    assert "protocol_only" in section
    assert "counter-store" in section  # G-H8 deriva do store


# --------------------------------------------------------------------------- #
# P1-2 — motor: erros esperados => JSON em stdout + exit 3, nunca traceback
# --------------------------------------------------------------------------- #


def write_matrix(tmp_path: Path, mutate: Any, name: str = "matrix-custom.json") -> Path:
    """Cópia da matriz real com mutação estrutural (cenários P1-2)."""
    matrix = json.loads(CONTRACT_TG.read_text(encoding="utf-8"))
    mutate(matrix)
    path = tmp_path / name
    path.write_text(json.dumps(matrix, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return path


def test_gate_json_malformado_exit_3_com_json_sem_traceback():
    r = subprocess.run(
        [sys.executable, str(MOTOR), "--mode", "gate", "--input", "-"],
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


def test_gate_sem_input_exit_3_com_json():
    r = run_motor("--mode", "gate")
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "entrada_malformada"


def test_matriz_transicao_sem_campo_exit_3_json(tmp_path: Path):
    """Transição sem campo obrigatório ('to') => matriz malformada, JSON + exit 3."""

    def mutate(matrix: dict[str, Any]) -> None:
        del matrix["transitions"][0]["to"]

    path = write_matrix(tmp_path, mutate)
    r = run_motor(
        "--mode", "gate", "--input", "-", "--matrix", str(path),
        payload={"event": "classify", "state": "F_IN"},
    )
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "matriz_malformada"
    assert out["issues"] and any("'to'" in i for i in out["issues"])
    assert "Traceback" not in r.stdout + r.stderr


def test_matriz_precondicao_nao_string_exit_3_json(tmp_path: Path):
    def mutate(matrix: dict[str, Any]) -> None:
        matrix["transitions"][0]["precondition_observable"] = 123

    path = write_matrix(tmp_path, mutate)
    r = run_motor(
        "--mode", "gate", "--input", "-", "--matrix", str(path),
        payload={"event": "classify", "state": "F_IN"},
    )
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "matriz_malformada"
    assert any("precondition_observable" in i for i in out["issues"])
    assert "Traceback" not in r.stdout + r.stderr


def test_matriz_exit_on_block_invalido_exit_3_json(tmp_path: Path):
    """exit_on_block fora do contrato M4 ( != 2 ) => matriz malformada, exit 3."""

    def mutate(matrix: dict[str, Any]) -> None:
        matrix["transitions"][0]["exit_on_block"] = 1

    path = write_matrix(tmp_path, mutate)
    r = run_motor(
        "--mode", "gate", "--input", "-", "--matrix", str(path),
        payload={"event": "classify", "state": "F_IN"},
    )
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "matriz_malformada"
    assert any("exit_on_block" in i for i in out["issues"])
    assert "Traceback" not in r.stdout + r.stderr


def test_matriz_evento_duplicado_exit_3_json(tmp_path: Path):
    """Escolha P1-2: o motor casa por `event`; matriz com `event` duplicado
    (mesmo evento a partir de estados distintos) é rejeitada como malformada
    na carga (exit 3), nunca resolvida por ordem de leitura."""

    def mutate(matrix: dict[str, Any]) -> None:
        dup = dict(matrix["transitions"][0])  # classify de novo, a partir de F_SYN
        dup["from"] = "F_SYN"
        matrix["transitions"].append(dup)

    path = write_matrix(tmp_path, mutate)
    r = run_motor(
        "--mode", "gate", "--input", "-", "--matrix", str(path),
        payload={"event": "classify", "state": "F_IN"},
    )
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "matriz_malformada"
    assert any("duplicad" in i for i in out["issues"])
    assert "Traceback" not in r.stdout + r.stderr
    # `map` aplica a mesma validação na carga
    r_map = run_motor("--mode", "map", "--matrix", str(path))
    assert r_map.returncode == 3, r_map.stdout + r_map.stderr
    assert first_json(r_map.stdout)["reason_code"] == "matriz_malformada"


def test_matriz_inexistente_exit_3_json(tmp_path: Path):
    r = run_motor(
        "--mode", "gate", "--input", "-", "--matrix", str(tmp_path / "nao-existe.json"),
        payload={"event": "classify", "state": "F_IN"},
    )
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "matriz_malformada"
    assert "Traceback" not in r.stdout + r.stderr


def test_gate_falha_gravacao_log_exit_3_json(tmp_path: Path):
    """Falha de escrita do `--log` (mkdir em caminho inválido) => JSON + exit 3, sem traceback."""
    blocker = tmp_path / "arquivo-bloqueador"
    blocker.write_text("x", encoding="utf-8")
    log = blocker / "reg.jsonl"
    payload = {
        "event": "classify",
        "state": "F_IN",
        "envelope": {"classe_autonomia": "B", "objetivo": "log"},
        "gate_class_c_blocked": False,
    }
    r = run_motor("--mode", "gate", "--input", "-", "--log", str(log), payload=payload)
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "log_write_failed"
    assert "Traceback" not in r.stdout + r.stderr


def test_delegacao_falha_script_ausente_exit_3_json(tmp_path: Path, monkeypatch, capsys):
    """Falha de escrita/execução do script delegado => JSON + exit 3 (nunca allow)."""
    spec = importlib.util.spec_from_file_location("fsm_gate_motor_f4_under_test", MOTOR)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "GUARDS_SCRIPT", str(tmp_path / "validador-nao-existe.py"))
    store = _gh8_store(tmp_path, activations=0)
    inp = tmp_path / "guarda.json"
    inp.write_text(
        json.dumps({"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0}),
        encoding="utf-8",
    )
    rc = mod.main(["--mode", "guard", "--input", str(inp), "--store", str(store)])
    cap = capsys.readouterr()
    assert rc == 3, cap.out + cap.err
    out = first_json(cap.out)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "delegate_failed"
    assert out["executed"] is False
    assert "Traceback" not in cap.out + cap.err


def test_delegacao_timeout_exit_3_json(tmp_path: Path, monkeypatch, capsys):
    """Timeout do script delegado => JSON + exit 3 (nunca traceback, nunca allow)."""
    spec = importlib.util.spec_from_file_location("fsm_gate_motor_f4_under_test", MOTOR)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    def boom(*args: Any, **kwargs: Any):
        raise subprocess.TimeoutExpired(cmd="validate-fsm-guards.py", timeout=60)

    monkeypatch.setattr(mod.subprocess, "run", boom)
    store = _gh8_store(tmp_path, activations=0)
    inp = tmp_path / "guarda.json"
    inp.write_text(
        json.dumps({"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0}),
        encoding="utf-8",
    )
    rc = mod.main(["--mode", "guard", "--input", str(inp), "--store", str(store)])
    cap = capsys.readouterr()
    assert rc == 3, cap.out + cap.err
    out = first_json(cap.out)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "delegate_failed"
    assert "Traceback" not in cap.out + cap.err


@pytest.mark.skipif(not Path("/proc/1/mem").exists(), reason="/proc/1/mem indisponível (caso F_VAL 2026-12-14)")
def test_gh8_store_proc_mem_exit_3_json_sem_traceback():
    """Store ilegível (PermissionError) no motor => JSON + exit 3, sem traceback."""
    r = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0},
        "--store",
        "/proc/1/mem",
    )
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["exit_code"] == 3
    assert out["reason_code"] == "store_unreadable"
    assert "Traceback" not in r.stdout + r.stderr


def test_gh8_cauda_sem_newline_exit_3(tmp_path: Path):
    """Cauda sem newline final (linha parcial) no store => o motor também rejeita (exit 3)."""
    ev = {
        "schema_version": "counter-store.v1",
        "event_id": "ev-tail",
        "ts": "2026-12-14T10:00:00+00:00",
        "episode_id": "ep-f4",
        "scope_key": "f4",
        "counter_name": "skill_ativacao",
        "op": "observe",
        "outcome": "success",
        "exit_code": 0,
        "value_delta": 0,
    }
    store = tmp_path / "tail.jsonl"
    store.write_text(json.dumps(ev, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    r = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0},
        "--store",
        str(store),
    )
    assert r.returncode == 3, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["reason_code"] == "store_malformed"
    assert "linha 1" in str(out.get("detail", ""))
    assert "Traceback" not in r.stdout + r.stderr


# --------------------------------------------------------------------------- #
# P1-3 — motor: negativos e integração com o validador REAL
# --------------------------------------------------------------------------- #


def test_gh7_somente_expected_token_nao_permit():
    """G-H7 só com `expected_token` (sem demais campos) => protocol_only, nunca allow, sem vazar token."""
    token = "PLACEHOLDER_EXPECTED_VALUE"
    r = run_guard({"guard": "G-H7", "expected_token": token})
    assert r.returncode == 2, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["executed"] is False
    assert out["checkable"] is False
    assert out["handling"] == "protocol_only"
    assert out["reason_code"] == "guard_no_trusted_source_protocol_only"
    assert "expected_token" in out.get("ignored_self_asserted_fields", [])
    assert token not in r.stdout
    assert token not in r.stderr


def test_integracao_delegacao_validador_fsm_guards_real(tmp_path: Path):
    """P1-3: G-H8 delegado ao `validate-fsm-guards.py` REAL (subprocesso do repo).

    Prova que o motor reproduz a decisão/findings do validador F1 verdadeiro
    (allow e block), e não de um dublê.
    """
    delegated_allow = {"guard": "D4", "counter": "skill_ativacao", "current": 0, "same_episode": True}
    delegated_block = {"guard": "D4", "counter": "skill_ativacao", "current": 1, "same_episode": True}

    def run_real(delegated: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        rv = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate-fsm-guards.py"), "--input", "-"],
            input=json.dumps(delegated),
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        return rv.returncode, json.loads(rv.stdout)

    # ---- caso ALLOW: 0 ativações gravadas ----
    store0 = _gh8_store(tmp_path, activations=0)
    r0 = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0},
        "--store",
        str(store0),
    )
    assert r0.returncode == 0, r0.stdout + r0.stderr
    out0 = first_json(r0.stdout)
    assert out0["via"] == "validate-fsm-guards.py"
    assert out0["executed"] is True
    rc_real0, vres0 = run_real(delegated_allow)
    assert rc_real0 == 0, vres0
    assert vres0["ok"] is True
    assert out0["decision"] == vres0["decision"] == "allow_activation"
    assert out0["findings"] == vres0["findings"]

    # ---- caso BLOCK: 1 ativação já gravada ----
    store1 = _gh8_store(tmp_path, activations=1)
    r1 = run_guard(
        {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 1},
        "--store",
        str(store1),
    )
    assert r1.returncode == 2, r1.stdout + r1.stderr
    out1 = first_json(r1.stdout)
    assert out1["via"] == "validate-fsm-guards.py"
    assert out1["executed"] is True
    rc_real1, vres1 = run_real(delegated_block)
    assert rc_real1 == 1, vres1  # ok=false => exit 1 no validador; motor => 2
    assert vres1["ok"] is False
    assert out1["decision"] == vres1["decision"] == "block_repeat_same_episode"
    assert out1["findings"] == vres1["findings"]
    assert any(f.get("code") == "D4-SKILL-EPISODE" for f in vres1["findings"])
