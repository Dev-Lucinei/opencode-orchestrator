"""Testes da interface de terminal — só as funções puras + drive da
sessão via stdin (subprocesso). A interface não duplica lógica: ela
chama os mesmos módulos do executor; aqui se testa a camada de
interação (parse, presets, budget, resumo, fixtures, log).
"""
import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DET = Path(__file__).resolve().parent.parent
import interface_terminal as it

class TestParseCtx(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(it.parse_ctx_json('{"evidence_status": "missing"}'),
                         {"evidence_status": "missing"})

    def test_json_invalido(self):
        with self.assertRaises(ValueError):
            it.parse_ctx_json("{nao json")

    def test_nao_objeto(self):
        with self.assertRaises(ValueError):
            it.parse_ctx_json("[1, 2]")

    def test_campo_desconhecido(self):
        with self.assertRaises(ValueError):
            it.parse_ctx_json('{"campo_inventado": 1}')

class TestBudget(unittest.TestCase):
    def test_c2_8000_chars(self):
        res = it.check_budget("C2", 8000)
        self.assertEqual(res["tokens_est"], 2000)
        self.assertEqual(res["input_budget"], 6000)
        self.assertTrue(res["dentro_do_orcamento"])

    def test_estoura(self):
        res = it.check_budget("C0", 8000)
        self.assertFalse(res["dentro_do_orcamento"])

    def test_classe_invalida(self):
        with self.assertRaises(ValueError):
            it.check_budget("C9", 100)

class TestSummary(unittest.TestCase):
    GOOD = ("## Resumo do Subagente\n- objetivo: x\n- ação executada: y\n"
            "- resultado/artefato: z\n- evidência: cmd: pytest => ok\n- status: done\n")
    BAD = ("## Resumo do Subagente\n- objetivo: x\n- ação executada: y\n"
           "- resultado/artefato: z\n- evidência: [LACUNA]\n- status: done\n")

    def test_bom_concorda(self):
        res = it.validate_summary(self.GOOD)
        self.assertEqual(res["local_errors"], [])
        self.assertTrue(res["repo_ok"])
        self.assertTrue(res["agreement"])

    def test_ruim_concorda(self):
        res = it.validate_summary(self.BAD)
        self.assertTrue(res["local_errors"])
        self.assertFalse(res["repo_ok"])
        self.assertTrue(res["agreement"])

class TestFixtures(unittest.TestCase):
    def test_todas_concordam(self):
        rows = it.fixtures_report()
        self.assertEqual(len(rows), 15)
        bad = [r for r in rows if not r["ok"]]
        self.assertEqual(bad, [], bad)

class TestArquivos(unittest.TestCase):
    def test_safe_path_rejeita_fuga(self):
        root = it.project_roots()["opencode-orchestrator"]
        self.assertEqual(it.safe_path(root, "scripts/deterministic/README.md").name, "README.md")
        with self.assertRaises(ValueError):
            it.safe_path(root, "../../etc/passwd")
        with self.assertRaises(ValueError):
            it.safe_path(root, "/etc/passwd")

    def test_list_dir(self):
        root = it.project_roots()["opencode-orchestrator"]
        names = [e["name"] for e in it.list_dir(root)]
        self.assertIn("scripts", names)
        self.assertIn("README.md", names)
        self.assertNotIn(".git", names)

    def test_search_text(self):
        root = it.project_roots()["opencode-orchestrator"]
        # "fsm.v1.json" hoje aparece também em README.md, docs/ARCHITECTURE.md
        # e orchestrator-agent.md (que ordenam antes de contracts/ e
        # scripts/deterministic/ na busca por caminho), então usa a janela
        # padrão (20) em vez de 5: o invariante é encontrar os artefatos
        # determinísticos, não estar entre os 5 primeiros.
        hits = it.search_text(root, "fsm.v1.json")
        self.assertTrue(hits)
        self.assertTrue(any("deterministic" in h["file"] or "contracts" in h["file"] for h in hits))

    def test_apply_line_edit(self):
        lines = ["a", "b", "c"]
        self.assertEqual(it.apply_line_edit(lines, "s 2 B"), ["a", "B", "c"])
        self.assertEqual(it.apply_line_edit(lines, "i 2 X"), ["a", "X", "b", "c"])
        self.assertEqual(it.apply_line_edit(lines, "d 1"), ["b", "c"])
        self.assertEqual(it.apply_line_edit(lines, "a d"), ["a", "b", "c", "d"])
        with self.assertRaises(ValueError):
            it.apply_line_edit(lines, "s 99 x")
        with self.assertRaises(ValueError):
            it.apply_line_edit(lines, "z 1 x")

    def test_run_install_temp(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            rc, tail = it.run_install(temp=True, base=Path(tmp))
            self.assertEqual(rc, 0, tail)
            self.assertTrue((Path(tmp) / "opencode-home" / "scripts").is_symlink())
            rc2, _ = it.run_uninstall(temp=True, base=Path(tmp))
            self.assertEqual(rc2, 0)
            self.assertFalse((Path(tmp) / "opencode-home" / "scripts").exists())

class TestDriveSessao(unittest.TestCase):
    def _drive(self, stdin_text):
        proc = subprocess.run([sys.executable, str(DET / "interface_terminal.py"),
                               "--log", "/tmp/opencode/test-interface-unittest.jsonl"],
                              input=stdin_text, capture_output=True, text=True, timeout=60)
        return proc

    def test_status_e_sair(self):
        proc = self._drive("9\n0\n")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("estado atual: F_IN", proc.stdout)
        self.assertIn("Saindo.", proc.stdout)

    def test_fsm_classify_e_log(self):
        proc = self._drive("1\n3\n1\n\n6\n0\n")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK: F_IN --classify--> F_CTX", proc.stdout)
        self.assertIn("fsm.transition", proc.stdout)

    def test_opcao_invalida_nao_derruba(self):
        proc = self._drive("99\nxyz\n0\n")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("fora do intervalo", proc.stdout)
        self.assertIn("Saindo.", proc.stdout)

    def test_eof_sai(self):
        proc = self._drive("")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_navegar_e_ler_arquivo(self):
        # 10=navegar, 1=opencode-orchestrator, 1=primeiro item (dir),
        # depois q para fechar — só verifica que navega e sai sem erro.
        proc = self._drive("10\n1\nq\n0\n")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("Navegar arquivos", proc.stdout)

    def test_editar_arquivo_temporario(self):
        import tempfile, os
        # edita um arquivo dentro da raiz prototypes (cópia temporária não é
        # possível — usa um arquivo novo dentro de prototypes e o remove depois)
        root = it.project_roots()["prototypes"]
        rel = "teste-interface-terminal.txt"
        proc = self._drive(f"11\n2\n{rel}\ns\na linha um\nw\n0\n")
        try:
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("salvo", proc.stdout)
            self.assertEqual((root / rel).read_text(encoding="utf-8"), "linha um\n")
        finally:
            try:
                os.remove(root / rel)
            except OSError:
                pass

    def test_instalar_temporario(self):
        proc = self._drive("12\n1\n0\n")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("exit: 0 (OK)", proc.stdout)

if __name__ == "__main__":
    unittest.main(verbosity=2)
