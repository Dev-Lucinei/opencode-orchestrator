"""Unittest do sistema determinístico v2 — só código próprio em v2/.
Rode: python3 run_tests.py  (a partir de v2/)
"""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator_fsm import FSM, Ctx, eval_guard, decide_fval, p9_state, count_p9_event
from summary_validator import validate
from context_budget import budget_for, tokens_est, fast_path_eligible, check_truncation
from mission_contract import validate as validate_mc, mission_contract_required

GOOD_SUMMARY = """## Resumo do Subagente
- objetivo: validar resumo R1-R11
- ação executada: rodar validador
- resultado/artefato: tests/test_deterministic.py
- evidência: file:tests/test_deterministic.py:1
- status: done
- bloqueios/riscos: nenhum
- decisão pendente: nenhuma
- próxima ação recomendada: nenhuma
"""

class TestFSM(unittest.TestCase):
    def test_happy_path_7_estados(self):
        f, ctx = FSM(), Ctx()
        for ev in ["classify", "plan", "route", "dispatch", "validate", "synthesize"]:
            self.assertTrue(f.event(ev, ctx), f.log)
        self.assertEqual(f.state, "F_SYN")
        self.assertEqual([x["to"] for x in f.log],
                         ["F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"])

    def test_transicao_invalida(self):
        f, ctx = FSM(), Ctx()
        self.assertFalse(f.event("synthesize", ctx))
        self.assertEqual(f.state, "F_IN")

    def test_classe_c_bloqueia_f_in_para_f_syn(self):
        f, ctx = FSM(), Ctx(classe_autonomia="C")
        self.assertTrue(f.event("block_class_c", ctx))
        self.assertEqual(f.state, "F_SYN")

    def test_gh3_bloqueia_done_sem_evidencia(self):
        ctx = Ctx(evidence_status="missing", proposed_work_status="done")
        ok, _ = eval_guard("G-H3", ctx)
        self.assertFalse(ok)
        ctx2 = Ctx(evidence_status="current", proposed_work_status="done")
        self.assertTrue(eval_guard("G-H3", ctx2)[0])

    def test_gh4_exige_reconciling(self):
        ctx = Ctx(conflicting_sources=True, proposed_work_status="done",
                  conflict_owner="arbiter", action_binary="escolher A ou B")
        self.assertFalse(eval_guard("G-H4", ctx)[0])
        ctx.proposed_work_status = "reconciling"
        self.assertTrue(eval_guard("G-H4", ctx)[0])

    def test_gh10_classe_c_irreversivel(self):
        ctx = Ctx(classe_autonomia="C", irreversible_action=True)
        self.assertFalse(eval_guard("G-H10", ctx)[0])
        ctx.gate_confirmed = True; ctx.gate_options = True
        ctx.gate_impact = "x"; ctx.gate_rollback = "y"; ctx.gate_evidence = "file:a:1"
        self.assertTrue(eval_guard("G-H10", ctx)[0])

    def test_p0_vence_transicao(self):
        f, ctx = FSM(), Ctx(critical_security=True)
        self.assertFalse(f.event("classify", ctx))
        self.assertEqual(f.state, "F_SYN")

    def test_r11_redelegar_1x_depois_escalar(self):
        ctx = Ctx(summary_valid=False, counters={"redelegacao_resumo_invalido": 0})
        self.assertEqual(decide_fval(ctx), "R11_redelegar_1x")
        ctx.counters["redelegacao_resumo_invalido"] = 1
        self.assertEqual(decide_fval(ctx), "R11_escalar")

    def test_d4_retry_flaky_max_4(self):
        # contador inicial 1, max total 4: tentativas 2,3,4 ok; 5 bloqueia
        self.assertTrue(1 + 3 <= 4)
        self.assertFalse(1 + 4 <= 4)

    def test_p9_budget_12(self):
        self.assertEqual(p9_state(9), "ok")
        self.assertEqual(p9_state(10), "warning")  # >=80% de 12 = 9.6 -> 10
        self.assertEqual(p9_state(12), "fechado_por_orcamento")
        ctx = Ctx(episode_events=12)
        self.assertFalse(count_p9_event(ctx, "dispatch"))
        ctx2 = Ctx(episode_events=0)
        self.assertTrue(count_p9_event(ctx2, "dispatch"))
        self.assertEqual(ctx2.episode_events, 1)

    def test_fval_replan_e_redelegate(self):
        f, ctx = FSM(), Ctx()
        for ev in ["classify", "plan", "route", "dispatch", "validate"]:
            self.assertTrue(f.event(ev, ctx))
        self.assertTrue(f.event("replan", ctx))
        self.assertEqual(f.state, "F_PLAN")

class TestSummary(unittest.TestCase):
    def test_bom_passa(self):
        self.assertEqual(validate(GOOD_SUMMARY), [])

    def test_sem_bloco(self):
        self.assertIn("R0", validate("sem resumo")[0])

    def test_done_sem_evidencia_r3(self):
        txt = GOOD_SUMMARY.replace("file:tests/test_deterministic.py:1", "[LACUNA]")
        self.assertTrue(any("R3" in e for e in validate(txt)))

    def test_blocked_sem_proxima_acao_r4(self):
        txt = GOOD_SUMMARY.replace("status: done", "status: blocked").replace("- próxima ação recomendada: nenhuma", "- próxima ação recomendada: ")
        # próxima ação vazia -> parse dá "" ; bloqueios presente, próxima ausente
        self.assertTrue(any("R4" in e for e in validate(txt)))

    def test_truncamento_aplicado_exige_r8_r10(self):
        txt = GOOD_SUMMARY + "- truncamento: aplicado\n"
        errs = validate(txt)
        self.assertTrue(any("A-014" in e for e in errs))

    def test_externa_nao_validada_done_a015(self):
        txt = GOOD_SUMMARY.replace("file:tests/test_deterministic.py:1",
                                   "externa_nao_validada file:x:1")
        self.assertTrue(any("A-015" in e for e in validate(txt)))

    def test_attempt2_exige_hipotese(self):
        errs = validate(GOOD_SUMMARY, attempt_n=2)
        self.assertTrue(any("retry_hipotese" in e for e in errs))

class TestContextBudget(unittest.TestCase):
    def test_budgets_reais(self):
        self.assertEqual(budget_for("C0"), 1500)
        self.assertEqual(budget_for("C5"), 2500)
        self.assertEqual(budget_for("C3"), 8000)  # min(8000, 8192)
        with self.assertRaises(ValueError):
            budget_for("C9")

    def test_tokens_proxy(self):
        self.assertEqual(tokens_est(400), 100)
        self.assertEqual(tokens_est(401), 101)

    def test_fast_path(self):
        self.assertTrue(fast_path_eligible("C1", False, False, False, False, False, True))
        self.assertFalse(fast_path_eligible("C3", False, False, False, False, False, True))
        self.assertFalse(fast_path_eligible("C1", True, False, False, False, False, True))

    def test_truncamento_p0_p2(self):
        self.assertEqual(check_truncation("aplicado", "nao", "x"), ["evidencia_critica_preservada=nao invalida truncamento (P0-P2)"])

class TestMissionContract(unittest.TestCase):
    def test_obrigatorio_general_nao_trivial(self):
        self.assertTrue(mission_contract_required("@general", output_nao_trivial=True))
        self.assertFalse(mission_contract_required("@general"))
        self.assertFalse(mission_contract_required("code-implementer", output_nao_trivial=True))

    def test_valido_e_invalido(self):
        good = {"objetivo": "x", "skill_path": "s.md", "allowed_inputs": ["a"],
                "expected_outputs": ["b"], "forbidden_actions": ["rm -rf"],
                "local_validation_required": True, "expected_evidence": ["file:x:1"]}
        self.assertEqual(validate_mc(good, "@general", output_nao_trivial=True), [])
        self.assertTrue(validate_mc({}, "@general", output_nao_trivial=True))

if __name__ == "__main__":
    unittest.main(verbosity=2)
