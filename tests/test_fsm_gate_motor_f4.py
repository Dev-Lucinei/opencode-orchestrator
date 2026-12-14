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

import json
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
    ("G-H3", {"guard": "G-H3", "evidence_status": "current", "proposed_work_status": "done"}),
    ("G-H4", {"guard": "G-H4", "conflicting_sources": False}),
    ("G-H7", {"guard": "G-H7", "skill": "critica-construciva", "activation_requested": True, "trigger_verifiable": True}),
    ("G-H8", {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 0}),
    ("G-H9", {"guard": "G-H9", "summary_present": True, "summary_valid": True, "redelegacao_resumo_invalido": 0}),
    ("G-H10", {"guard": "G-H10", "classe_autonomia": "A", "irreversible_action": False}),
]

GUARD_BLOCK: list[tuple[str, dict[str, Any]]] = [
    ("G-H3", {"guard": "G-H3", "evidence_status": "missing", "proposed_work_status": "done"}),
    (
        "G-H4",
        {
            "guard": "G-H4",
            "conflicting_sources": True,
            "proposed_work_status": "done",
            "silent_choice": True,
            "conflict_owner": "lucinei",
            "action_binary": "reconcile",
        },
    ),
    ("G-H7", {"guard": "G-H7", "skill": "loop-spec", "activation_requested": True, "trigger_verifiable": False}),
    ("G-H8", {"guard": "G-H8", "episode_id": "ep-f4", "skill": "loop-spec", "activation_count": 1}),
    ("G-H9", {"guard": "G-H9", "summary_present": True, "summary_valid": False, "redelegacao_resumo_invalido": 1}),
    ("G-H10", {"guard": "G-H10", "classe_autonomia": "C", "irreversible_action": True, "gate_confirmed": False}),
]


@pytest.mark.parametrize("guard,payload", GUARD_ALLOW, ids=[g for g, _ in GUARD_ALLOW])
def test_guarda_checkable_permite_exit_0(guard: str, payload: dict[str, Any]):
    r = run_motor("--mode", "guard", "--input", "-", payload=payload)
    assert r.returncode == 0, r.stdout + r.stderr
    out = first_json(r.stdout)
    assert out["checkable"] is True
    assert out["executed"] is True
    assert out["handling"] == "executable_gate"
    assert out["exit_code"] == 0


@pytest.mark.parametrize("guard,payload", GUARD_BLOCK, ids=[g for g, _ in GUARD_BLOCK])
def test_guarda_checkable_bloqueia_exit_2(guard: str, payload: dict[str, Any]):
    r = run_motor("--mode", "guard", "--input", "-", payload=payload)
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
    r = run_motor("--mode", "guard", "--input", "-", payload={"guard": "G-H3", "evidence_status": "????"})
    assert r.returncode == 3, r.stdout + r.stderr


def test_guarda_sem_campo_guard_exit_3():
    r = run_motor("--mode", "guard", "--input", "-", payload={"nota": "sem guard"})
    assert r.returncode == 3, r.stdout + r.stderr


def test_guards_contrato_fsm_bate_com_o_motor():
    """Sincronia: as 6 checkable:true do contrato têm avaliador no motor."""
    fsm = json.loads((ROOT / "contracts" / "fsm.v1.json").read_text(encoding="utf-8"))
    checkable = sorted(g for g, spec in fsm["guards"].items() if spec.get("checkable") is True)
    non_checkable = sorted(g for g, spec in fsm["guards"].items() if spec.get("checkable") is not True)
    assert checkable == ["G-H10", "G-H3", "G-H4", "G-H7", "G-H8", "G-H9"]
    assert non_checkable == ["G-H1", "G-H2", "G-H5", "G-H6"]
    # cada checkable:true passou pelos testes de allow/block acima
    assert {g for g, _ in GUARD_ALLOW} == set(checkable)
    assert {g for g, _ in GUARD_BLOCK} == set(checkable)


# --------------------------------------------------------------------------- #
# Critério 6 — runbook mínimo F4 (V2-R8)
# --------------------------------------------------------------------------- #


def test_runbook_f4_v2_r8_minimum_fields():
    assert RUNBOOK.is_file(), f"runbook ausente: {RUNBOOK}"
    text = RUNBOOK.read_text(encoding="utf-8")
    required = ["Propósito", "Pré-req", "Comandos", "Stop", "Artefatos", "Owner", "Rollback", "Simulação"]
    for section in required:
        assert section.lower() in text.lower(), f"seção ausente no runbook: {section}"
