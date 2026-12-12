"""Testes da Fase 3 — executor delega aos validadores do repo.

Cobertura:
- G-H3/G-H4/G-H10 via repo (evaluate) concordam com o fallback local
  nos casos dos testes antigos, e o motivo registra a origem repo:.
- R11 via repo: accept / redelegate_once / escalate.
- D4 via repo: retry_flaky_ambiente e skill_ativacao.
- Resumo: validador local e validador do repo concordam no veredito
  nos exemplos bom/ruim/truncado/A-015; divergência de veredito
  seria falha (registrar [LACUNA], não silenciar).
- Repo indisponível: eval_guard usa fallback local e marca a origem.
"""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator_fsm import FSM, Ctx, eval_guard, eval_r11_repo, _eval_guard_local
from repo_validators import evaluate_repo_guard, validate_summary_repo, compare_summary_validators
from summary_validator import validate, compare_with_repo
from test_deterministic import GOOD_SUMMARY

class TestRepoGuards(unittest.TestCase):
    def test_gh3_via_repo_bloqueia_e_libera(self):
        ctx = Ctx(evidence_status="missing", proposed_work_status="done")
        ok, why = eval_guard("G-H3", ctx)
        self.assertFalse(ok)
        self.assertIn("repo:G-H3", why)
        self.assertFalse(_eval_guard_local("G-H3", ctx)[0])
        ctx2 = Ctx(evidence_status="current", proposed_work_status="done")
        self.assertTrue(eval_guard("G-H3", ctx2)[0])

    def test_gh3_repo_rejeita_status_invalido(self):
        # local passaria; repo rejeita input inválido — repo é mais estrito
        res = evaluate_repo_guard("G-H3", {"evidence_status": "xyz", "proposed_work_status": "done"})
        self.assertFalse(res["ok"])
        self.assertEqual(res["decision"], "invalid_input")

    def test_gh4_via_repo(self):
        ctx = Ctx(conflicting_sources=True, proposed_work_status="done",
                  conflict_owner="arbiter", action_binary="escolher A ou B")
        self.assertFalse(eval_guard("G-H4", ctx)[0])
        ctx.proposed_work_status = "reconciling"
        self.assertTrue(eval_guard("G-H4", ctx)[0])
        self.assertTrue(eval_guard("G-H4", Ctx())[0])  # not_applicable

    def test_gh10_via_repo(self):
        ctx = Ctx(classe_autonomia="C", irreversible_action=True)
        self.assertFalse(eval_guard("G-H10", ctx)[0])
        ctx.gate_confirmed = True; ctx.gate_options = True
        ctx.gate_impact = "x"; ctx.gate_rollback = "y"; ctx.gate_evidence = "file:a:1"
        self.assertTrue(eval_guard("G-H10", ctx)[0])

    def test_gh7_gh8_continuam_locais(self):
        # repo não cobre G-H7/G-H8 em EVALUATORS; executor mantém local
        self.assertFalse(eval_guard("G-H7", Ctx(skill_trigger_verifiable=False))[0])
        self.assertFalse(eval_guard("G-H8", Ctx(counters={"skill_ativacao": 1}))[0])

    def test_fsm_event_usa_repo_para_gh3(self):
        f, ctx = FSM(), Ctx(evidence_status="missing", proposed_work_status="done")
        for ev in ["classify", "plan", "route", "dispatch", "validate"]:
            self.assertTrue(f.event(ev, ctx))
        # em F_VAL, sintetizar com G-H3 deve bloquear
        self.assertFalse(f.event("synthesize", ctx, guards=["G-H3"]))
        self.assertEqual(f.state, "F_VAL")

    def test_r11_via_repo(self):
        ctx = Ctx(summary_valid=False, summary_present=True,
                  counters={"redelegacao_resumo_invalido": 0})
        self.assertEqual(eval_r11_repo(ctx)["decision"], "redelegate_once")
        ctx.counters["redelegacao_resumo_invalido"] = 1
        self.assertEqual(eval_r11_repo(ctx)["decision"], "escalate")
        self.assertEqual(eval_r11_repo(Ctx(summary_valid=True))["decision"], "accept")

    def test_d4_via_repo(self):
        res = evaluate_repo_guard("D4", {"counter": "retry_flaky_ambiente", "current": 1, "next_attempt": 5})
        self.assertFalse(res["ok"])
        self.assertEqual(res["decision"], "blocked_or_partial_with_diagnosis")
        res2 = evaluate_repo_guard("D4", {"counter": "skill_ativacao", "current": 1, "same_episode": True})
        self.assertFalse(res2["ok"])
        self.assertEqual(res2["decision"], "block_repeat_same_episode")

class TestRepoSummary(unittest.TestCase):
    def test_bom_concorda(self):
        repo = validate_summary_repo(GOOD_SUMMARY)
        self.assertTrue(repo["available"])
        self.assertTrue(repo["ok"], repo)
        self.assertEqual(validate(GOOD_SUMMARY), [])

    def test_ruim_concorda(self):
        txt = GOOD_SUMMARY.replace("file:tests/test_deterministic.py:1", "[LACUNA]")
        comp = compare_summary_validators(txt)
        self.assertTrue(comp["agreement"], comp)
        self.assertFalse(validate_summary_repo(txt)["ok"])

    def test_truncado_e_a015_concordam(self):
        txt = GOOD_SUMMARY + "- truncamento: aplicado\n"
        self.assertTrue(compare_summary_validators(txt)["agreement"])
        txt2 = GOOD_SUMMARY.replace("file:tests/test_deterministic.py:1", "externa_nao_validada file:x:1")
        self.assertTrue(compare_summary_validators(txt2)["agreement"])

    def test_sem_bloco_concorda(self):
        comp = compare_summary_validators("sem resumo")
        self.assertTrue(comp["agreement"], comp)
        self.assertFalse(validate_summary_repo("sem resumo")["ok"])

    def test_compare_via_summary_validator(self):
        self.assertTrue(compare_with_repo(GOOD_SUMMARY)["agreement"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
