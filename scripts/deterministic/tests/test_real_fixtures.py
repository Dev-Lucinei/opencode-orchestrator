"""Testes da Fase 7 — executor contra fixtures reais do repo.

Fontes (lidas, não copiadas):
- tests/fixtures/fsm-guards/{valid,invalid}.json
- tests/fixtures/event-log/{valid,invalid}.jsonl + append-event.json
- tests/fixtures/s3-payload-real/dp4-summary/*.md (6)
- tests/fixtures/s3-payload-real/mission-contract/*.json (4)
- tests/fixtures/s3-payload-real/delegation-plan/*.json (4)

Vereditos confirmados empiricamente em 2026-12-11 (ver STATUS_FASE7.md):
- DP4 summaries: 6/6 concordância local vs repo, mensagens idênticas.
- Mission contracts standalone: 4/4 concordância de veredito.
- Delegation plans: 3/4 concordância direta; o 4º
  (valid-with-mission-contract.json) é a divergência documentada:
  o executor rejeita (falta expected_evidence + objetivo, como exige
  schemas/mission-contract.v1.schema.json e o SoT), enquanto o
  schema aninhado de delegation-plan aceita. Não é bug do executor;
  é [LACUNA] no schema aninhado do repo.
- FSM guards fixtures: valid G-H3 allow, invalid A-015 block.
- Event-log: valid 2/2 passam, invalid falha por event_type ausente.

A suíte pytest do repo para os validadores ligados (113 testes em
test_validate_fsm_guards, test_validate_subagent_summary,
test_wired_validators, test_event_log_s5, test_validate_contract_schemas,
test_emit_fsyn_event) foi rodada separadamente em venv e passou —
ver STATUS_FASE7.md. Não é re-rodada aqui (pytest não está no
python do sistema; exige venv).
"""
import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
FIX = REPO_ROOT / "tests" / "fixtures"
S3 = FIX / "s3-payload-real"

from summary_validator import validate as local_summary, compare_with_repo
from mission_contract import validate as mc_validate
from repo_validators import evaluate_repo_guard, validate_summary_repo
from event_log import validate_event_local
from orchestrator_fsm import eval_guard, Ctx

def _repo_contract_schemas(type_, path):
    proc = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "validate-contract-schemas.py"),
                           "--type", type_, "--input", str(path)],
                          capture_output=True, text=True, timeout=30)
    return proc.returncode

class TestFsmGuardsFixtures(unittest.TestCase):
    def test_valid_gh3_allow(self):
        payload = json.loads((FIX / "fsm-guards" / "valid.json").read_text())
        self.assertTrue(evaluate_repo_guard(payload["guard"], payload)["ok"])
        ctx = Ctx(evidence_status=payload["evidence_status"],
                  proposed_work_status=payload["proposed_work_status"])
        self.assertTrue(eval_guard("G-H3", ctx)[0])

    def test_invalid_a015_block(self):
        payload = json.loads((FIX / "fsm-guards" / "invalid.json").read_text())
        res = evaluate_repo_guard(payload["guard"], payload)
        self.assertFalse(res["ok"])
        self.assertEqual(res["decision"], "block_done_unvalidated_external")

class TestDp4Summaries(unittest.TestCase):
    def test_todas_as_6_fixtures_concordam(self):
        cases = {
            "valid-done.md": True, "valid-blocked.md": True,
            "valid-partial-trunc.md": True, "invalid-invalid-status.md": False,
            "invalid-missing-fields.md": False, "invalid-no-evidence.md": False,
        }
        for name, expected_ok in cases.items():
            with self.subTest(name=name):
                txt = (S3 / "dp4-summary" / name).read_text(encoding="utf-8")
                comp = compare_with_repo(txt)
                self.assertTrue(comp["agreement"], comp)
                self.assertEqual(not local_summary(txt), expected_ok, local_summary(txt))
                self.assertEqual(validate_summary_repo(txt)["ok"], expected_ok)

class TestMissionContracts(unittest.TestCase):
    def test_4_fixtures_concordam_no_veredito(self):
        cases = {"valid-full.json": True, "valid-alias-objetivo.json": True,
                 "invalid-bad-types.json": False,
                 "invalid-missing-expected-evidence.json": False}
        for name, expected_ok in cases.items():
            with self.subTest(name=name):
                p = S3 / "mission-contract" / name
                data = json.loads(p.read_text())
                self.assertEqual(not mc_validate(data, "@general", output_nao_trivial=True), expected_ok)
                self.assertEqual(_repo_contract_schemas("mission-contract", p) == 0, expected_ok)

class TestDelegationPlans(unittest.TestCase):
    def test_valid_minimal_e_invalid_general(self):
        p = S3 / "delegation-plan" / "valid-minimal.json"
        self.assertEqual(_repo_contract_schemas("delegation-plan", p), 0)
        p2 = S3 / "delegation-plan" / "invalid-general-without-mission-contract.json"
        data = json.loads(p2.read_text())["delegation_plan"]
        st = data["subtasks"][0]
        self.assertTrue(mc_validate(st.get("mission_contract"), st["agent"], output_nao_trivial=True))
        self.assertNotEqual(_repo_contract_schemas("delegation-plan", p2), 0)

    def test_divergencia_documentada_valid_with_mission_contract(self):
        # [LACUNA] no schema aninhado do repo: delegation-plan aceita,
        # mas o schema standalone de mission-contract (e o SoT) exige
        # expected_evidence + objetivo. O executor segue o standalone.
        p = S3 / "delegation-plan" / "valid-with-mission-contract.json"
        data = json.loads(p.read_text())["delegation_plan"]
        st = data["subtasks"][0]
        self.assertTrue(mc_validate(st.get("mission_contract"), st["agent"], output_nao_trivial=True))
        self.assertEqual(_repo_contract_schemas("delegation-plan", p), 0)
        # prova direta: o mesmo contrato, como mission-contract standalone, é rejeitado pelo repo
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(st["mission_contract"], f)
            tmp = f.name
        try:
            self.assertNotEqual(_repo_contract_schemas("mission-contract", tmp), 0)
        finally:
            Path(tmp).unlink()

class TestEventLogFixtures(unittest.TestCase):
    def test_valid_passam_invalid_falha(self):
        for line in (FIX / "event-log" / "valid.jsonl").read_text().splitlines():
            self.assertEqual(validate_event_local(json.loads(line)), [])
        for line in (FIX / "event-log" / "invalid.jsonl").read_text().splitlines():
            errs = validate_event_local(json.loads(line))
            self.assertTrue(errs)
            self.assertTrue(any(e.code == "MISSING_FIELD" for e in errs))

if __name__ == "__main__":
    unittest.main(verbosity=2)
