"""Testes da Fase 6 — Makefile/CI report-only, sem promoção a bloqueante.

Cobertura:
- Makefile tem targets deterministic e validate-deterministic,
  marcados report-only, e audit os chama em best-effort.
- CI tem step "Deterministic FSM (report-only)" com continue-on-error
  e linha na tabela de resumo.
- Matriz §5.3 em docs/ARCHITECTURE.md tem linha deterministic-fsm,
  report-only, não bloqueante.
- pre-commit NÃO contém deterministic (não é gate bloqueante).
- run_tests.py funciona a partir da raiz do repo (bug corrigido na Fase 6).
"""
import os, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent

class TestMakefileCi(unittest.TestCase):
    def test_makefile_targets(self):
        make = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("deterministic:", make)
        self.assertIn("validate-deterministic:", make)
        self.assertIn("scripts/deterministic/run_tests.py", make)
        self.assertIn("deterministic falhou (report-only; não bloqueia audit)", make)

    def test_ci_step_report_only(self):
        ci = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        idx = ci.find("Deterministic FSM (report-only)")
        self.assertGreater(idx, 0)
        window = ci[max(0, idx-200): idx+300]
        self.assertIn("continue-on-error: true", window)
        self.assertIn("make deterministic validate-deterministic", ci)
        self.assertIn("Deterministic FSM (report-only) | p0-contracts | report-only", ci)

    def test_matriz_53_tem_linha(self):
        arch = (REPO_ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
        idx = arch.find("deterministic-fsm")
        self.assertGreater(idx, 0)
        row = arch[idx: arch.find("\n", idx)]
        self.assertIn("report-only", row)
        self.assertIn("Não (não bloqueante)", row)

    def test_precommit_nao_tem_deterministic(self):
        pre = (REPO_ROOT / "scripts" / "githooks" / "pre-commit").read_text(encoding="utf-8")
        self.assertNotIn("deterministic", pre)

    def test_run_tests_a_partir_da_raiz(self):
        # Sem a guarda abaixo, o subprocesso rodaria a suíte completa de
        # novo, que inclui este mesmo teste, em recursão infinita.
        if os.environ.get("DETERMINISTIC_SKIP_RECURSIVE"):
            self.skipTest("rodando dentro do subprocesso recursivo")
        env = dict(os.environ, DETERMINISTIC_SKIP_RECURSIVE="1")
        proc = subprocess.run([sys.executable, "scripts/deterministic/run_tests.py"],
                              cwd=str(REPO_ROOT), capture_output=True, text=True,
                              timeout=60, env=env)
        out = proc.stdout + proc.stderr  # unittest escreve em stderr
        self.assertEqual(proc.returncode, 0, out[-500:])
        # O subprocesso pula este mesmo teste (guarda anti-recursão),
        # mas o unittest conta o skip no total: Ran N, OK (skipped=1).
        # N muda a cada fase nova; o veredito é o que importa.
        import re
        self.assertRegex(out, r"Ran \d+ tests")
        self.assertIn("OK", out)

if __name__ == "__main__":
    unittest.main(verbosity=2)
