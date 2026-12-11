"""Testes da fatia S1 — default seguro do executor determinístico.

Cobre os achados P1-B/P1-C/P1-D/P2-E da auditoria:
- S1.1 guardas aplicadas por default (opt-out explícito --skip-guards);
- S1.2 nomes de guarda desconhecidos rejeitados (CLI exit 2, FSM bloqueia);
- S1.3 proveniência exposta no JSON do CLI (contract_source/fallback);
- S1.4 contrato inválido fail-closed (exit 3, sem fallback silencioso);
- S1.5 P9/D4 no caminho real de transição.
"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from orchestrator_fsm import (FSM, Ctx, count_p9_event, eval_guard,
                              CONTRACT_SOURCE, CONTRACT_LOAD_ERROR)

DET = Path(__file__).resolve().parent.parent
CLI = DET / "fsm_cli.py"


def run_cli(*args, env=None):
    proc = subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=30,
                          env=env)
    return proc.returncode, json.loads(proc.stdout.strip() or "{}")


class TestDefaultGuards(unittest.TestCase):
    def test_synthesize_blocks_sem_guards_e_passa_com_skip(self):
        args = ("--event", "synthesize", "--state", "F_VAL",
                "--ctx", '{"evidence_status": "missing", "proposed_work_status": "done"}')
        rc, out = run_cli(*args)
        self.assertEqual(rc, 1)
        self.assertFalse(out["ok"])
        self.assertIn("G-H3", out["guards_applied"])
        self.assertEqual(out["state"], "F_VAL")
        rc2, out2 = run_cli(*args, "--skip-guards")
        self.assertEqual(rc2, 0)
        self.assertTrue(out2["ok"])
        self.assertEqual(out2["guards_applied"], [])
        self.assertEqual(out2["state"], "F_SYN")

    def test_guards_explicitas_substituem_default(self):
        rc, out = run_cli("--event", "classify", "--state", "F_IN",
                          "--guards", "G-H3")
        self.assertEqual(rc, 0)
        self.assertEqual(out["guards_applied"], ["G-H3"])


class TestUnknownGuards(unittest.TestCase):
    def test_cli_nome_desconhecido_exit_2(self):
        rc, out = run_cli("--event", "classify", "--state", "F_IN",
                          "--guards", "G-H99")
        self.assertEqual(rc, 2)
        self.assertFalse(out["ok"])
        self.assertTrue(out["error"].startswith("guards_desconhecidas:"))

    def test_fsm_event_bloqueia_guarda_desconhecida(self):
        f, ctx = FSM(), Ctx()
        self.assertFalse(f.event("classify", ctx, guards=["G-H99"]))
        self.assertEqual(f.log[-1]["error"], "guarda_desconhecida:G-H99")

    def test_eval_guard_local_dimensional_vs_desconhecida(self):
        self.assertTrue(eval_guard("G-H1", Ctx())[0])
        self.assertEqual(eval_guard("G-H1", Ctx())[1], "dimensional")
        ok, why = eval_guard("G-H99", Ctx())
        self.assertFalse(ok)
        self.assertEqual(why, "guarda_desconhecida:G-H99")


class TestContractProvenance(unittest.TestCase):
    def test_output_expoe_contract_source_e_fallback(self):
        rc, out = run_cli("--event", "classify", "--state", "F_IN")
        self.assertEqual(rc, 0)
        self.assertIn("contract_source", out)
        self.assertIn("fallback", out)
        self.assertTrue(out["contract_source"].endswith("contracts/fsm.v1.json"))
        self.assertFalse(out["fallback"])
        self.assertEqual(out["contract_source"], CONTRACT_SOURCE)
        self.assertIsNone(CONTRACT_LOAD_ERROR)

    def test_contrato_invalido_fail_closed_exit_3(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8") as f:
            f.write("{not valid json")
            bad_path = f.name
        try:
            env = dict(os.environ, FSM_CONTRACT_PATH=bad_path)
            rc, out = run_cli("--event", "classify", "--state", "F_IN", env=env)
            self.assertEqual(rc, 3)
            self.assertFalse(out["ok"])
            self.assertTrue(out["error"].startswith("contract_invalido:"))
            self.assertEqual(out["contract_source"], "fallback_hardcoded")
        finally:
            Path(bad_path).unlink()


class TestP9D4Path(unittest.TestCase):
    def test_episode_events_incrementa_em_transicao_aceita(self):
        f, ctx = FSM(), Ctx(episode_events=0)
        for ev in ["classify", "plan", "route", "dispatch"]:
            self.assertTrue(f.event(ev, ctx))
            self.assertEqual(ctx.episode_events, 1 if ev == "dispatch" else 0)
        self.assertTrue(f.event("validate", ctx))
        self.assertEqual(ctx.episode_events, 1)

    def test_p9_bloqueia_em_12(self):
        f, ctx = FSM(state="F_ROUTE"), Ctx(episode_events=12)
        self.assertFalse(f.event("dispatch", ctx))
        self.assertEqual(f.log[-1]["precedence"], "P9")
        f2, ctx2 = FSM(state="F_ROUTE"), Ctx(episode_events=0)
        self.assertTrue(f2.event("dispatch", ctx2))
        self.assertEqual(ctx2.episode_events, 1)

    def test_d4_redelegacao_max_1(self):
        f, ctx = FSM(state="F_VAL"), Ctx(summary_valid=False,
                                        counters={"redelegacao_resumo_invalido": 0})
        self.assertTrue(f.event("redelegate_r11", ctx))
        self.assertEqual(ctx.counters["redelegacao_resumo_invalido"], 1)
        f2, ctx2 = FSM(state="F_VAL"), Ctx(summary_valid=False,
                                          counters={"redelegacao_resumo_invalido": 1})
        self.assertFalse(f2.event("redelegate_r11", ctx2))
        self.assertIn("D4_redelegacao_resumo_invalido_esgotado", f2.log[-1]["error"])

    def test_count_p9_event_respeita_kind(self):
        ctx = Ctx(episode_events=0)
        self.assertTrue(count_p9_event(ctx, "synthesize"))
        self.assertEqual(ctx.episode_events, 0)
        self.assertTrue(count_p9_event(ctx, "dispatch"))
        self.assertEqual(ctx.episode_events, 1)
        # conjunto explícito: kind fora dele não incrementa
        ctx2 = Ctx(episode_events=0)
        self.assertTrue(count_p9_event(ctx2, "classify", counted_events={"dispatch"}))
        self.assertEqual(ctx2.episode_events, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
