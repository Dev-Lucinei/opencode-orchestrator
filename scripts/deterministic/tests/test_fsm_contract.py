"""Testes da Fase 2 — contrato executável contracts/fsm.v1.json.

O executor deve ler estados/transições/D4/P9/budgets do contrato,
não dos literais hardcoded. Um contrato adulterado deve mudar o
comportamento do executor; um contrato inválido deve ser rejeitado.
"""
import copy, json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
CONTRACT_PATH = REPO_ROOT / "contracts" / "fsm.v1.json"

from contract_loader import load_fsm_contract, validate_fsm_contract
import orchestrator_fsm as fsm_mod
from orchestrator_fsm import FSM, Ctx
import context_budget as cb

class TestContractFile(unittest.TestCase):
    def test_arquivo_existe_e_carrega(self):
        self.assertTrue(CONTRACT_PATH.is_file(), f"ausente: {CONTRACT_PATH}")
        data = load_fsm_contract(CONTRACT_PATH)
        self.assertEqual(data["schema_version"], "fsm.v1")
        self.assertEqual(data["sot_ref"], "references/fsm-orchestrator.md")

    def test_estados_e_transicoes_reais(self):
        data = load_fsm_contract(CONTRACT_PATH)
        self.assertEqual(data["states"], ["F_IN", "F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"])
        trans = {(t["from"], t["event"]): t["to"] for t in data["transitions"]}
        self.assertEqual(len(trans), 13)
        self.assertEqual(trans[("F_IN", "classify")], "F_CTX")
        self.assertEqual(trans[("F_VAL", "redelegate_r11")], "F_ROUTE")
        self.assertEqual(trans[("F_VAL", "synthesize")], "F_SYN")

    def test_guardas_precedencia_d4_p9(self):
        data = load_fsm_contract(CONTRACT_PATH)
        self.assertEqual(sorted(data["guards"], key=lambda g: int(g.split("-H")[1])), [f"G-H{i}" for i in range(1, 11)])
        self.assertEqual([p["id"] for p in data["precedence"]], ["P0", "P1", "P2", "P3", "P4", "P5"])
        self.assertEqual(data["counters_d4"]["retry_flaky_ambiente"]["max_total"], 4)
        self.assertEqual(data["counters_d4"]["psio_ativacao"]["max_per_episode"], 1)
        self.assertEqual(data["counters_d4"]["redelegacao_resumo_invalido"]["max"], 1)
        self.assertEqual(data["episode_budget_p9"]["max"], 12)
        self.assertEqual(data["episode_budget_p9"]["warning_threshold"], 0.8)

    def test_budgets_reais_do_sot(self):
        data = load_fsm_contract(CONTRACT_PATH)
        cc = data["context_classes"]
        self.assertEqual(cc["C0"], {"max_input_tokens_est": 1500, "max_output_tokens_est": 400, "description": "Trivial/Coordenação"})
        self.assertEqual(cc["C5"]["max_input_tokens_est"], 2500)
        self.assertEqual(cc["C5"]["max_output_tokens_est"], 600)
        self.assertEqual(cc["C3"]["max_input_tokens_est"], 8000)
        self.assertEqual(data["effective_cap_tokens"], 8192)

    def test_contrato_invalido_rejeitado(self):
        data = load_fsm_contract(CONTRACT_PATH)
        bad = copy.deepcopy(data)
        del bad["states"]
        self.assertTrue(validate_fsm_contract(bad))
        bad2 = copy.deepcopy(data)
        bad2["transitions"].append({"from": "F_IN", "event": "classify", "to": "F_X"})
        self.assertTrue(validate_fsm_contract(bad2))
        with self.assertRaises(FileNotFoundError):
            load_fsm_contract(REPO_ROOT / "contracts" / "nao-existe.json")
        with self.assertRaises(ValueError):
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
                json.dump(bad, f)
                bad_path = f.name
            try:
                load_fsm_contract(bad_path)
            finally:
                Path(bad_path).unlink()

class TestExecutorUsesContract(unittest.TestCase):
    def test_executor_carregou_contrato_do_repo(self):
        # no clone do repo, o contrato deve ter sido encontrado, não fallback
        self.assertNotEqual(fsm_mod.CONTRACT_SOURCE, "fallback_hardcoded", fsm_mod.CONTRACT_SOURCE)
        self.assertTrue(str(CONTRACT_PATH) in fsm_mod.CONTRACT_SOURCE or "fsm.v1.json" in fsm_mod.CONTRACT_SOURCE)
        self.assertEqual(fsm_mod.STATES, ["F_IN", "F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"])
        self.assertEqual(fsm_mod.P9_MAX, 12)
        self.assertEqual(cb.BUDGETS["C2"], 6000)
        self.assertEqual(cb.output_budget_for("C5"), 600)

    def test_contrato_adulterado_muda_comportamento(self):
        data = load_fsm_contract(CONTRACT_PATH)
        mutated = copy.deepcopy(data)
        mutated["transitions"] = [t for t in mutated["transitions"]
                                  if not (t["from"] == "F_VAL" and t["event"] == "synthesize")]
        f, ctx = FSM(contract=mutated), Ctx()
        for ev in ["classify", "plan", "route", "dispatch", "validate"]:
            self.assertTrue(f.event(ev, ctx))
        self.assertFalse(f.event("synthesize", ctx))
        self.assertEqual(f.state, "F_VAL")

    def test_caminho_feliz_com_contrato(self):
        data = load_fsm_contract(CONTRACT_PATH)
        f, ctx = FSM(contract=data), Ctx()
        for ev in ["classify", "plan", "route", "dispatch", "validate", "synthesize"]:
            self.assertTrue(f.event(ev, ctx))
        self.assertEqual(f.state, "F_SYN")

if __name__ == "__main__":
    unittest.main(verbosity=2)
