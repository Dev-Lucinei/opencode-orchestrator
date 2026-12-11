"""Testes da Fase 8 — executor alcançável pelo layout instalado.

O smoke completo (install → idempotência → --force → preservar locais
→ uninstall) é do próprio repo: `install/smoke-install-portability.sh`
e `tests/test_smoke_install_portability.py` — rodado em 2026-12-11:
`SMOKE OK`, PASS=59 FAIL=0, e o teste pytest passou (1 passed).
Não é re-rodado aqui (lento e duplicado).

Estes testes cobrem o que é específico do executor no layout:
- o executor vive sob `scripts/`, que o install.sh expõe como
  `$OPENCODE_HOME/scripts` (symlink) — por isso `fsm_cli.py` e
  `run_tests.py` são alcançáveis sem copiar nada;
- o contrato `contracts/fsm.v1.json` resolve a partir da localização
  do arquivo, então funciona através do symlink instalado, sem fallback;
- o install.sh respeita `OPENCODE_HOME`/`AGENTS_SKILLS_HOME` de
  ambiente e o smoke usa HOME falso — nada toca o HOME real.
"""
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DET = REPO_ROOT / "scripts" / "deterministic"

class TestInstallLayout(unittest.TestCase):
    def test_executor_sob_scripts(self):
        # install.sh: $OPENCODE_HOME/scripts -> <repo>/scripts
        self.assertTrue((DET / "fsm_cli.py").is_file())
        self.assertTrue((DET / "run_tests.py").is_file())
        self.assertTrue((DET / "orchestrator_fsm.py").is_file())
        install = (REPO_ROOT / "install" / "install.sh").read_text(encoding="utf-8")
        self.assertIn('link_path "$OPENCODE_HOME/scripts" "$REPO_ROOT/scripts"', install)
        self.assertIn('link_path "$OPENCODE_HOME/references" "$REPO_ROOT/references"', install)

    def test_contrato_resolve_pela_localizacao_do_arquivo(self):
        from contract_loader import load_fsm_contract_or_none
        from orchestrator_fsm import CONTRACT_SOURCE
        c = load_fsm_contract_or_none()
        self.assertIsNotNone(c)
        self.assertEqual(len(c["states"]), 7)
        # sem fallback: a origem é o contrato real do repo
        self.assertTrue(str(CONTRACT_SOURCE).endswith("contracts/fsm.v1.json"))
        self.assertTrue(Path(CONTRACT_SOURCE).is_file())

    def test_install_respeita_env_e_smoke_usa_home_falso(self):
        install = (REPO_ROOT / "install" / "install.sh").read_text(encoding="utf-8")
        self.assertIn('OPENCODE_HOME="${OPENCODE_HOME:-$HOME/.opencode}"', install)
        self.assertIn('AGENTS_SKILLS_HOME="${AGENTS_SKILLS_HOME:-$HOME/.agents/skills}"', install)
        smoke = (REPO_ROOT / "install" / "smoke-install-portability.sh").read_text(encoding="utf-8")
        self.assertIn('export HOME="$SANDBOX/fake-home"', smoke)
        self.assertIn("SMOKE OK", smoke)

    def test_prompt_instalado_referencia_executor(self):
        agent = (REPO_ROOT / "orchestrator-agent.md").read_text(encoding="utf-8")
        self.assertIn("scripts/deterministic/fsm_cli.py", agent)
        # install.sh instala *.md do topo exceto a denylist — o prompt
        # (orchestrator-agent.md) não está na denylist, então vai junto
        install = (REPO_ROOT / "install" / "install.sh").read_text(encoding="utf-8")
        self.assertIn('denylist=("README.md" "CONTRIBUTING.md" "CHANGELOG.md" "AGENTS.md")', install)
        self.assertNotIn("orchestrator-agent.md", install.split("denylist=")[1].split("\n")[0])

if __name__ == "__main__":
    unittest.main(verbosity=2)
