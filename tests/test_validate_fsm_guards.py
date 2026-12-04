"""Testes determinísticos para scripts/validate-fsm-guards.py (S4 FSM executável mínima).

Cobertura exigida: R11, D4 (contadores/retry/PSIO/redelegação), G-H3/G-H4/G-H10,
fast-path inválido, A-015. Subordinado aos SoTs fsm-orchestrator.md e
contrato-resumo-subagentes.md.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "validate-fsm-guards.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("validate_fsm_guards", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return load_mod()


def run_cli(payload: dict) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--input", "-"],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    )


# --- R11 ---


def test_r11_redelegate_once_on_invalid_summary(mod):
    r = mod.evaluate({"guard": "R11", "summary_present": True, "summary_valid": False, "redelegacao_resumo_invalido": 0})
    assert r["ok"] is True
    assert r["decision"] == "redelegate_once"
    assert any(f["code"] == "R11-REDELEGATE" for f in r["findings"])


def test_r11_escalate_after_persisting_invalid(mod):
    r = mod.evaluate({"guard": "R11", "summary_present": False, "summary_valid": False, "redelegacao_resumo_invalido": 1})
    assert r["ok"] is False
    assert r["decision"] == "escalate"
    assert any(f["code"] == "R11-ESCALATE" for f in r["findings"])


def test_r11_accept_valid_summary(mod):
    r = mod.evaluate({"guard": "R11", "summary_present": True, "summary_valid": True, "redelegacao_resumo_invalido": 0})
    assert r["ok"] is True
    assert r["decision"] == "accept"


# --- D4 counters/retry/PSIO/redelegação ---


def test_d4_retry_flaky_allows_within_limit(mod):
    r = mod.evaluate({"guard": "D4", "counter": "retry_flaky_ambiente", "current": 3, "next_attempt": 4})
    assert r["ok"] is True
    assert r["decision"] == "allow_retry_with_diagnosis"


def test_d4_retry_flaky_exhausted(mod):
    r = mod.evaluate({"guard": "D4", "counter": "retry_flaky_ambiente", "current": 4, "next_attempt": 5})
    assert r["ok"] is False
    assert r["decision"] == "blocked_or_partial_with_diagnosis"
    assert any(f["code"] == "D4-RETRY-EXHAUSTED" for f in r["findings"])


def test_d4_logica_second_similar_requires_psio(mod):
    r = mod.evaluate({"guard": "D4", "counter": "falha_logica_correcao", "current": 1, "similar_logic_failure": True})
    assert r["ok"] is True
    assert r["decision"] == "require_psio"
    assert any("PSIO" in f["message"] for f in r["findings"])


def test_d4_logica_blind_retry_requires_psio(mod):
    r = mod.evaluate({"guard": "D4", "counter": "falha_logica_correcao", "current": 1, "blind_retry": True})
    assert r["ok"] is True
    assert r["decision"] == "require_psio"


def test_d4_psio_activation_blocked_same_episode(mod):
    r = mod.evaluate({"guard": "D4", "counter": "psio_ativacao", "current": 1, "same_episode": True})
    assert r["ok"] is False
    assert r["decision"] == "block_repeat_same_episode"


def test_d4_psio_activation_allowed_new_episode(mod):
    r = mod.evaluate({"guard": "D4", "counter": "psio_ativacao", "current": 1, "same_episode": True, "new_episode": True})
    assert r["ok"] is True
    assert r["decision"] == "allow_activation"


def test_d4_skill_activation_blocked_same_episode(mod):
    r = mod.evaluate({"guard": "D4", "counter": "skill_ativacao", "current": 1, "same_episode": True})
    assert r["ok"] is False
    assert r["decision"] == "block_repeat_same_episode"


def test_d4_redelegacao_resumo_invalido_exhausted(mod):
    r = mod.evaluate({"guard": "D4", "counter": "redelegacao_resumo_invalido", "current": 1})
    assert r["ok"] is False
    assert r["decision"] == "escalate"


def test_d4_redelegacao_resumo_invalido_allows_first(mod):
    r = mod.evaluate({"guard": "D4", "counter": "redelegacao_resumo_invalido", "current": 0})
    assert r["ok"] is True
    assert r["decision"] == "allow_redelegate_once"


# --- G-H3 ---


@pytest.mark.parametrize("evidence_status", ["missing", "stale", "conflicting"])
def test_gh3_blocks_done_when_evidence_not_current(mod, evidence_status):
    r = mod.evaluate({"guard": "G-H3", "evidence_status": evidence_status, "proposed_work_status": "done"})
    assert r["ok"] is False
    assert r["decision"] == "block_done"
    assert any(f["code"] == "G-H3-BLOCK" for f in r["findings"])


def test_gh3_allows_done_when_current(mod):
    r = mod.evaluate({"guard": "G-H3", "evidence_status": "current", "proposed_work_status": "done"})
    assert r["ok"] is True
    assert r["decision"] == "allow"


# --- G-H4 ---


def test_gh4_conflict_requires_reconciling_no_silent_choice(mod):
    r = mod.evaluate(
        {
            "guard": "G-H4",
            "conflicting_sources": True,
            "proposed_work_status": "done",
            "silent_choice": True,
            "conflict_owner": "[LACUNA]",
            "action_binary": "escolher fonte A ou B",
        }
    )
    assert r["ok"] is False
    assert r["decision"] == "block_silent_choice"
    codes = {f["code"] for f in r["findings"]}
    assert "G-H4-SILENT" in codes
    assert "G-H4-STATUS" in codes


def test_gh4_conflict_valid_reconciling(mod):
    r = mod.evaluate(
        {
            "guard": "G-H4",
            "conflicting_sources": True,
            "proposed_work_status": "reconciling",
            "silent_choice": False,
            "conflict_owner": "tech-lead",
            "action_binary": "aprovar A ou B com evidência",
        }
    )
    assert r["ok"] is True
    assert r["decision"] == "reconciling_required"
    assert r["evidence_status"] == "conflicting"


# --- G-H10 ---


def test_gh10_blocks_irreversible_class_c_without_gate(mod):
    r = mod.evaluate(
        {
            "guard": "G-H10",
            "classe_autonomia": "C",
            "irreversible_action": True,
            "gate_confirmed": False,
        }
    )
    assert r["ok"] is False
    assert r["decision"] == "block_pending_gate"
    assert any(f["code"] == "G-H10-BLOCK" for f in r["findings"])


def test_gh10_allows_irreversible_class_c_with_gate(mod):
    r = mod.evaluate(
        {
            "guard": "G-H10",
            "classe_autonomia": "C",
            "irreversible_action": True,
            "gate_confirmed": True,
            "options": ["opcao A", "opcao B"],
            "impact": "impacto conhecido",
            "rollback": "rollback documentado",
            "evidence": "file:docs/decisao.md",
        }
    )
    assert r["ok"] is True
    assert r["decision"] == "allow_with_confirmed_gate"


def test_gh10_not_applicable_for_class_a(mod):
    r = mod.evaluate({"guard": "G-H10", "classe_autonomia": "A", "irreversible_action": True})
    assert r["ok"] is True
    assert r["decision"] == "not_applicable"


# --- FAST_PATH inválido ---


def test_fast_path_invalid_when_precondition_fails(mod):
    r = mod.evaluate(
        {
            "guard": "FAST_PATH",
            "fast_path_requested": True,
            "context_class": "C1",
            "no_gate_class_c": True,
            "no_critical_semantic_ambiguity": True,
            "no_gh4_conflict": False,  # falha
            "no_external_send_or_web_bridge": True,
            "no_formal_state_change": True,
            "evidence_verifiable_or_obtainable_locally": True,
        }
    )
    assert r["ok"] is False
    assert r["decision"] == "fallback_full_flow"
    assert "no_gh4_conflict" in r["failed_preconditions"]
    assert any(f["code"] == "FAST-PATH-FALLBACK" for f in r["findings"])


def test_fast_path_invalid_for_c3(mod):
    r = mod.evaluate(
        {
            "guard": "FAST_PATH",
            "fast_path_requested": True,
            "context_class": "C3",
            "no_gate_class_c": True,
            "no_critical_semantic_ambiguity": True,
            "no_gh4_conflict": True,
            "no_external_send_or_web_bridge": True,
            "no_formal_state_change": True,
            "evidence_verifiable_or_obtainable_locally": True,
        }
    )
    assert r["ok"] is False
    assert r["decision"] == "fallback_full_flow"
    assert "class_c0_c2" in r["failed_preconditions"]


def test_fast_path_valid_when_all_preconditions_hold(mod):
    r = mod.evaluate(
        {
            "guard": "FAST_PATH",
            "fast_path_requested": True,
            "context_class": "C2",
            "no_gate_class_c": True,
            "no_critical_semantic_ambiguity": True,
            "no_gh4_conflict": True,
            "no_external_send_or_web_bridge": True,
            "no_formal_state_change": True,
            "evidence_verifiable_or_obtainable_locally": True,
        }
    )
    assert r["ok"] is True
    assert r["decision"] == "allow_fast_path"


# --- A-015 ---


def test_a015_blocks_done_with_externa_nao_validada(mod):
    r = mod.evaluate(
        {
            "guard": "A-015",
            "status": "done",
            "summary_text": "evidencia: consulta externa_nao_validada sem checagem local",
        }
    )
    assert r["ok"] is False
    assert r["decision"] == "block_done_unvalidated_external"
    assert any(f["code"] == "A-015" for f in r["findings"])


def test_a015_allows_done_when_confirmada_localmente(mod):
    r = mod.evaluate(
        {
            "guard": "A-015",
            "status": "done",
            "summary_text": "evidencia: externa_nao_validada foi confirmada_localmente por cmd:pytest",
        }
    )
    assert r["ok"] is True
    assert r["decision"] == "allow"


def test_a015_allows_non_done_external_unvalidated(mod):
    r = mod.evaluate(
        {
            "guard": "A-015",
            "status": "partial",
            "summary_text": "evidencia: externa_nao_validada",
        }
    )
    assert r["ok"] is True
    assert r["decision"] == "allow"


# --- D4 reconciliação (cobertura de contador D4) ---


def test_d4_reconciliacao_escalates_after_cycle(mod):
    r = mod.evaluate({"guard": "D4", "counter": "reconciliacao_gestores", "current": 1})
    assert r["ok"] is True
    assert r["decision"] == "escalate_per_p4_p5"


# --- CLI smoke ---


def test_cli_smoke_ok():
    p = run_cli({"guard": "G-H3", "evidence_status": "current", "proposed_work_status": "done"})
    assert p.returncode == 0, p.stdout + p.stderr
    data = json.loads(p.stdout)
    assert data["ok"] is True


def test_cli_smoke_invalid():
    p = run_cli({"guard": "A-015", "status": "done", "summary_text": "externa_nao_validada"})
    assert p.returncode == 1, p.stdout + p.stderr
    data = json.loads(p.stdout)
    assert data["ok"] is False
    assert data["guard"] == "A-015"


def test_cli_unknown_guard():
    p = run_cli({"guard": "NOPE"})
    assert p.returncode == 1
    data = json.loads(p.stdout)
    assert data["ok"] is False
    assert data["decision"] == "invalid_input"
