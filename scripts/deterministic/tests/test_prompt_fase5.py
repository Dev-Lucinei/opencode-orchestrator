"""Testes da Fase 5 — prompt consulta o executor antes de transitar.

Cobertura:
- orchestrator-agent.md §3.9 menciona o executor, o CLI e o contrato,
  sem duplicar a tabela de transições no prompt.
- fsm_cli.py: transição aceita (exit 0), guarda bloqueando (exit 1,
  estado não muda), transição inválida (exit 1), ctx inválido (exit 2).
- fsm_cli.py com --log persiste o evento no JSONL do repo.
"""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
PROMPT = REPO_ROOT / "orchestrator-agent.md"
CLI = Path(__file__).resolve().parent.parent / "fsm_cli.py"

def run_cli(*args):
    proc = subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=30)
    return proc.returncode, json.loads(proc.stdout.strip() or "{}")

class TestPrompt(unittest.TestCase):
    def test_prompt_referencia_executor_e_contrato(self):
        text = PROMPT.read_text(encoding="utf-8")
        self.assertIn("scripts/deterministic/fsm_cli.py", text)
        self.assertIn("contracts/fsm.v1.json", text)
        self.assertIn("antes de transitar", text.lower())
        self.assertIn("[LACUNA]", text)
        # sem duplicação da tabela de transições no prompt
        sec39 = text.split("### 3.9")[1].split("### 3.10")[0]
        self.assertNotIn('"F_IN", "classify"', sec39)
        self.assertNotIn("redelegate_r11", sec39)

class TestCli(unittest.TestCase):
    def test_transicao_aceita(self):
        rc, out = run_cli("--event", "classify", "--state", "F_IN",
                          "--ctx", '{"evidence_status": "current"}')
        self.assertEqual(rc, 0)
        self.assertTrue(out["ok"])
        self.assertEqual(out["state"], "F_CTX")

    def test_guarda_bloqueia_e_nao_muda_estado(self):
        rc, out = run_cli("--event", "synthesize", "--state", "F_VAL",
                          "--ctx", '{"evidence_status": "missing", "proposed_work_status": "done"}',
                          "--guards", "G-H3")
        self.assertEqual(rc, 1)
        self.assertFalse(out["ok"])
        self.assertEqual(out["state"], "F_VAL")

    def test_transicao_invalida(self):
        rc, out = run_cli("--event", "synthesize", "--state", "F_IN")
        self.assertEqual(rc, 1)
        self.assertFalse(out["ok"])

    def test_ctx_invalido_exit_2(self):
        rc, out = run_cli("--event", "classify", "--ctx", "{invalido")
        self.assertEqual(rc, 2)

    def test_cli_com_log_persiste(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "event-log.v1.jsonl"
            rc, out = run_cli("--event", "classify", "--state", "F_IN",
                              "--episode-id", "ep-001", "--scope-key", "s1",
                              "--log", str(log))
            self.assertEqual(rc, 0)
            lines = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]
            self.assertEqual(len(lines), 1)
            self.assertEqual(lines[0]["payload"]["episode_id"], "ep-001")
            self.assertEqual(lines[0]["payload"]["to"], "F_CTX")

if __name__ == "__main__":
    unittest.main(verbosity=2)
