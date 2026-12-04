import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = REPO_ROOT / "scripts" / "validate-architecture-contract.py"
LINT_PATH = REPO_ROOT / "scripts" / "lint_prompts.py"
MANIFEST_PATH = REPO_ROOT / "contracts" / "architecture-anchors.v1.json"


def load_validator():
    spec = importlib.util.spec_from_file_location("validate_architecture_contract", VALIDATOR_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class ArchitectureContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_validator()

    def _write(self, root: Path, rel: str, content: str) -> None:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    def _write_manifest(self, root: Path) -> None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self._write(root, "contracts/architecture-anchors.v1.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

    def _make_minimal_valid(self, root: Path) -> None:
        self._write_manifest(root)
        # 16 prompt files
        for name in sorted(self.mod.EXPECTED_PROMPTS):
            self._write(root, name, "---\ndescription: x\n---\nDiretrizes do runtime OpenCode: ~/.config/opencode/AGENTS.md\n\n## T\n")
        # required routing docs
        self._write(root, "README.md", "prompt-architect\nDestino especialista\n")
        self._write(root, "docs/ARCHITECTURE.md", "prompt-architect\nDestino especialista\n")
        # orchestrator-agent refs
        self._write(
            root,
            "orchestrator-agent.md",
            "---\ndescription: x\n---\nDiretrizes do runtime OpenCode: ~/.config/opencode/AGENTS.md\n\n"
            "## 4. Domínios\n- **Especialistas de repositório:** `prompt-architect`\n\n"
            "Matriz em [`references/fsm-orchestrator.md`](../references/fsm-orchestrator.md) §1.1 boot matrix.\n"
            "Cadência em [`fsm-orchestrator.md §1.2`](../references/fsm-orchestrator.md) e rollback em [`fsm-orchestrator.md §3.2`](../references/fsm-orchestrator.md).\n"
            "WIP D3: [`delegacao-e-board.md §4`](../references/delegacao-e-board.md).\n",
        )
        self._write(
            root,
            "references/fsm-orchestrator.md",
            "## 0. Matriz de canonicidade (Fase 1)\n\n"
            "### 1.1 Boot completo vs leve (fast-path)\n\n"
            "### 1.2 Cadência de Execução por Unidade\n\n"
            "### 3.0 Distinção de conceitos operacionais (D3/D4)\n\n"
            "### 3.1 Tabela de contadores (D4)\n"
            "Exigir retry_hipotese (hipótese), diferenca_vs_anterior (diferença) e efeitos persistidos.\n\n"
            "### 3.2 Protocolo de Reparo Semântico e Rollback\n"
            "Rollback por patch/diff; efeitos persistidos preservados.\n",
        )
        self._write(
            root,
            "references/implementer-checklist.md",
            "R13.7.1: retry_hipotese e diferenca_vs_anterior obrigatórios.\n"
            "R15.4.1: Ler-Editar-Verificar (fsm-orchestrator.md §1.2).\n",
        )
        self._write(
            root,
            "references/delegacao-e-board.md",
            "## 4. Lotes, Paralelismo e WIP (D3 — fonte canônica)\n",
        )
        self._write(
            root,
            "references/autonomia-e-estados.md",
            "Contadores D4 em fsm-orchestrator.md §3.1. R11 separado conforme aplicado.\n",
        )
        self._write(
            root,
            "references/contrato-resumo-subagentes.md",
            "R11 separada de retry técnico e ativação de skill/PSIO (SoT contadores: fsm-orchestrator.md §3.1).\n",
        )

    def test_positive_current_repo(self):
        findings = self.mod.collect_architecture_findings(REPO_ROOT)
        erros = [f for f in findings if f.severidade == "ERRO"]
        self.assertEqual(erros, [], f"erros inesperados: {erros}")

    def test_parity_baseline_current_repo(self):
        """Paridade 1:1 (GAP-04 Inc 1): baseline do repo atual == saída do validador refatorado."""
        baseline = []  # baseline capturado do estado atual do repo: zero findings
        findings = self.mod.collect_architecture_findings(REPO_ROOT)
        formatted = [self.mod.format_finding(f) for f in findings]
        self.assertEqual(formatted, baseline, "diff de paridade 1:1 em findings do repo atual")

        # Mesma paridade quando manifesto é carregado explicitamente.
        findings_explicit = self.mod.collect_architecture_findings(REPO_ROOT, manifest_path=MANIFEST_PATH)
        formatted_explicit = [self.mod.format_finding(f) for f in findings_explicit]
        self.assertEqual(formatted_explicit, baseline, "diff de paridade 1:1 com manifesto explícito")

    def test_negative_missing_prompt_architect_routing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            self._write(root, "README.md", "sem roteamento\n")
            findings = self.mod.collect_architecture_findings(root)
            self.assertTrue(any(f.severidade == "ERRO" and f.arquivo == "README.md" and "prompt-architect" in f.msg for f in findings))

    def test_negative_categoria_destino_ambigua(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            self._write(root, "docs/ARCHITECTURE.md", "prompt-architect\nUse Categoria B para especialistas.\n")
            findings = self.mod.collect_architecture_findings(root)
            self.assertTrue(any(f.severidade == "ERRO" and f.arquivo == "docs/ARCHITECTURE.md" and "nomenclatura ambígua" in f.msg for f in findings))

    def test_negative_missing_fsm_anchor(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            self._write(root, "references/fsm-orchestrator.md", "## 0. Matriz de canonicidade\n### 1.1 Boot completo vs leve\n### 1.2 Cadência de Execução por Unidade\n### 3.0 Distinção de conceitos operacionais (D3/D4)\n### 3.2 Protocolo de Reparo Semântico e Rollback\n")
            findings = self.mod.collect_architecture_findings(root)
            self.assertTrue(any(f.severidade == "ERRO" and "§3.1" in f.msg for f in findings))

    def test_negative_missing_fsm_anchor_1_2(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            self._write(
                root,
                "references/fsm-orchestrator.md",
                "## 0. Matriz de canonicidade\n### 1.1 Boot completo vs leve\n### 3.0 Distinção de conceitos operacionais (D3/D4)\n### 3.1 Tabela de contadores (D4)\n### 3.2 Protocolo de Reparo Semântico e Rollback\nhipótese diferença rollback efeitos persistidos\n",
            )
            findings = self.mod.collect_architecture_findings(root)
            self.assertTrue(any(f.severidade == "ERRO" and "§1.2" in f.msg for f in findings))

    def test_negative_missing_fsm_anchor_3_2(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            self._write(
                root,
                "references/fsm-orchestrator.md",
                "## 0. Matriz de canonicidade\n### 1.1 Boot completo vs leve\n### 1.2 Cadência de Execução por Unidade\n### 3.0 Distinção de conceitos operacionais (D3/D4)\n### 3.1 Tabela de contadores (D4)\nhipótese diferença rollback efeitos persistidos\n",
            )
            findings = self.mod.collect_architecture_findings(root)
            self.assertTrue(any(f.severidade == "ERRO" and "§3.2" in f.msg for f in findings))

    def test_negative_missing_fsm_critical_terms(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            self._write(
                root,
                "references/fsm-orchestrator.md",
                "## 0. Matriz de canonicidade\n### 1.1 Boot completo vs leve\n### 1.2 Cadência de Execução por Unidade\n### 3.0 Distinção de conceitos operacionais (D3/D4)\n### 3.1 Tabela de contadores (D4)\n### 3.2 Protocolo de Reparo Semântico e Rollback\n",
            )
            findings = self.mod.collect_architecture_findings(root)
            self.assertTrue(any(f.severidade == "ERRO" and "termo crítico ausente" in f.msg for f in findings))

    def test_negative_missing_implementer_checklist_bridge(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            self._write(root, "references/implementer-checklist.md", "sem referências mínimas\n")
            findings = self.mod.collect_architecture_findings(root)
            self.assertTrue(any(f.severidade == "ERRO" and f.arquivo == "references/implementer-checklist.md" for f in findings))

    def test_negative_inventory_extra_forbidden_runtime(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            self._write(root, "explore.md", "---\ndescription: x\n---\n")
            findings = self.mod.collect_architecture_findings(root)
            self.assertTrue(any(f.severidade == "ERRO" and "explore.md" in f.msg for f in findings))

    def test_negative_missing_cross_reference(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            self._write(root, "orchestrator-agent.md", "---\ndescription: x\n---\nprompt-architect\nEspecialistas de repositório: prompt-architect\n")
            findings = self.mod.collect_architecture_findings(root)
            self.assertTrue(any(f.severidade == "ERRO" and f.arquivo == "orchestrator-agent.md" and "delegacao-e-board.md §4" in f.msg for f in findings))

    def test_negative_manifest_missing_explicit_path(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            missing = root / "contracts" / "does-not-exist.json"
            findings = self.mod.collect_architecture_findings(root, manifest_path=missing)
            erros = [f for f in findings if f.severidade == "ERRO" and f.rule == "R12"]
            self.assertTrue(erros, f"esperado ERRO R12, obtido: {findings}")
            joined = "\n".join(f.msg for f in erros)
            self.assertIn("falha ao carregar manifesto", joined)
            self.assertTrue("não encontrado" in joined or "nao encontrado" in joined.lower())

    def test_negative_manifest_invalid_json(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            bad = root / "contracts" / "architecture-anchors.v1.json"
            bad.write_text("{invalid json", encoding="utf-8")
            findings = self.mod.collect_architecture_findings(root, manifest_path=bad)
            erros = [f for f in findings if f.severidade == "ERRO" and f.rule == "R12"]
            self.assertTrue(erros, f"esperado ERRO R12, obtido: {findings}")
            joined = "\n".join(f.msg for f in erros)
            self.assertIn("falha ao carregar manifesto", joined)

    def test_negative_manifest_invalid_shape(self):
        cases = [
            ("expected_prompts_not_list", lambda m: {**m, "expected_prompts": "nope"}),
            ("missing_rule", lambda m: {k: v for k, v in m.items() if k != "rule"}),
            ("canonical_anchors_not_list", lambda m: {**m, "canonical_anchors": {"bad": True}}),
        ]
        for name, mutate in cases:
            with self.subTest(case=name):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    self._make_minimal_valid(root)
                    mp = root / "contracts" / "architecture-anchors.v1.json"
                    manifest = json.loads(mp.read_text(encoding="utf-8"))
                    mp.write_text(json.dumps(mutate(manifest), ensure_ascii=False, indent=2), encoding="utf-8")
                    findings = self.mod.collect_architecture_findings(root, manifest_path=mp)
                    erros = [f for f in findings if f.severidade == "ERRO" and f.rule == "R12"]
                    self.assertTrue(erros, f"[{name}] esperado ERRO R12, obtido: {findings}")
                    joined = "\n".join(f.msg for f in erros)
                    self.assertTrue(
                        ("shape inválido" in joined) or ("shape invalido" in joined.lower()) or ("campo" in joined.lower()) or ("tipo" in joined.lower()),
                        f"[{name}] mensagem sem indicação de shape/tipo/campo: {joined}",
                    )

    def test_cli_exit_code(self):
        proc = subprocess.run([sys.executable, str(VALIDATOR_PATH), "--root", str(REPO_ROOT), "--verbose"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("RESUMO erros=0", proc.stdout)

    def test_lint_reports_r12_on_broken_fixture(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_minimal_valid(root)
            # quebra âncora canônica
            self._write(root, "references/delegacao-e-board.md", "## 4. Sem D3\n")
            # lint_prompts requer manifesto SoT; criamos um mínimo inválido? Em vez disso, rode com --portable? R01 only.
            # Mas lint_prompts vai checar SoT; para evitar R02 por manifesto ausente no temp, criamos manifesto fake mínimo.
            # Simples: criar sot-manifest.json vazio válido estruturalmente? Mais fácil: criar com sots=[].
            self._write(root, "references/sot-manifest.json", '{"schema_version":"1.0","sots":[],"last_verified_at":"2026-01-01"}')
            # lint_prompts resolve manifesto por OPENCODE_HOME/references/sot-manifest.json ou root/references/sot-manifest.json.
            # Também precisa RUNTIME_INSTRUCTIONS? R01 pode ser ERRO, mas com --portable vira AVISO; mas ainda exit 1 se R12 ERRO.
            env = dict(**__import__("os").environ)
            env["OPENCODE_HOME"] = str(root / ".opencode-home")
            proc = subprocess.run([sys.executable, str(LINT_PATH), "--root", str(root), "--portable", "--verbose"], capture_output=True, text=True, env=env)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("R12", proc.stdout)
            self.assertIn("delegacao-e-board.md", proc.stdout)


if __name__ == "__main__":
    unittest.main()
