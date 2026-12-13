"""Testes para scripts/validate-contract-schemas.py (A-013)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "validate-contract-schemas.py"
SMOKE_EXT = REPO_ROOT / "tests" / "ext-registry-v1-smoke.jsonl"


def run_cli(*args: str, input_text: str | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT), *args]
    return subprocess.run(cmd, input=input_text, capture_output=True, text=True, check=False)


def write_tmp(tmp_path: Path, name: str, content: str) -> Path:
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return p


DP4_DONE_MD = """\
## Resumo do Subagente
- objetivo: implementar schemas
- ação executada: criou schemas e validador
- resultado/artefato: schemas/dp4-summary.v1.schema.json
- evidência: `python3 -m pytest -q` => 10 passed, exit 0
- status: done
"""

DP4_BLOCKED_MD = """\
## Resumo do Subagente
- objetivo: validar
- ação executada: analisou
- resultado/artefato: [LACUNA]
- evidência: [LACUNA]
- status: blocked
- bloqueios/riscos: dependência ausente
- próxima ação recomendada: instalar dependência
"""


def test_dp4_markdown_valid(tmp_path):
    p = write_tmp(tmp_path, "s.md", DP4_DONE_MD)
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK" in r.stdout


def test_dp4_json_includes_schema_meta(tmp_path):
    obj = {
        "objetivo": "x",
        "acao_executada": "y",
        "resultado_artefato": "z",
        "evidencia": "cmd: pytest => ok",
        "status": "done",
    }
    p = write_tmp(tmp_path, "s.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "dp4-summary", "--input", str(p), "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data.get("schema", {}).get("path")
    assert data["schema"]["path"].endswith("dp4-summary.v1.schema.json")
    assert data["schema"]["loaded"] is True


def test_dp4_markdown_invalid_status(tmp_path):
    p = write_tmp(tmp_path, "s.md", DP4_DONE_MD.replace("status: done", "status: completed"))
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 1
    assert "R1" in r.stdout


def test_dp4_markdown_invalid_blocked_missing_fields(tmp_path):
    p = write_tmp(tmp_path, "s.md", """\
## Resumo do Subagente
- objetivo: x
- ação executada: y
- resultado/artefato: z
- evidência: [LACUNA]
- status: blocked
""")
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 1
    assert "R4" in r.stdout


def test_dp4_json_valid(tmp_path):
    obj = {
        "objetivo": "x",
        "acao_executada": "y",
        "resultado_artefato": "z",
        "evidencia": "cmd: pytest => ok",
        "status": "done",
    }
    p = write_tmp(tmp_path, "s.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 0, r.stdout + r.stderr


def test_dp4_json_alias_acao_executada_and_truncamento(tmp_path):
    obj = {
        "objetivo": "x",
        "ação executada": "y",
        "resultado/artefato": "z",
        "evidência": "ok",
        "status": "partial",
        "bloqueios/riscos": "b",
        "próxima ação recomendada": "p",
        "contexto_classe": "C2",
        "budget_estimado": "[PREMISSA] tokens_est=ceil(chars/4)",
        "truncamento": "aplicado",
        "evidencia_critica_preservada": "sim",
        "itens_omitidos_resumo": "omitido por budget; recuperar: reler arquivo alvo",
    }
    p = write_tmp(tmp_path, "s.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 0, r.stdout + r.stderr


def test_context_budget_valid(tmp_path):
    obj = {
        "class": "C5",
        "max_input_tokens_est": 2500,
        "max_output_tokens_est": 600,
        "priority_evidence": ["paths", "cmd"],
        "truncation_policy": "P5->P4",
    }
    p = write_tmp(tmp_path, "cb.json", json.dumps(obj))
    r = run_cli("--type", "context-budget", "--input", str(p))
    assert r.returncode == 0, r.stdout + r.stderr


def test_context_budget_invalid_class(tmp_path):
    obj = {
        "class": "C9",
        "max_input_tokens_est": 1,
        "max_output_tokens_est": 1,
        "priority_evidence": [],
        "truncation_policy": "x",
    }
    p = write_tmp(tmp_path, "cb.json", json.dumps(obj))
    r = run_cli("--type", "context-budget", "--input", str(p))
    assert r.returncode == 1
    assert "class" in r.stdout


def test_mission_contract_valid(tmp_path):
    obj = {
        "objetivo": "analisar",
        "skill_path": "skills/x/SKILL.md",
        "allowed_inputs": ["a.md"],
        "expected_outputs": ["report"],
        "forbidden_actions": ["no secrets"],
        "local_validation_required": True,
        "expected_evidence": ["cmd: pytest"],
    }
    p = write_tmp(tmp_path, "mc.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "mission-contract", "--input", str(p))
    assert r.returncode == 0, r.stdout + r.stderr


def test_mission_contract_invalid_missing_expected_evidence(tmp_path):
    obj = {
        "objective": "analisar",
        "skill_path": "skills/x/SKILL.md",
        "allowed_inputs": ["a.md"],
        "expected_outputs": ["report"],
        "forbidden_actions": ["no secrets"],
        "local_validation_required": True,
    }
    p = write_tmp(tmp_path, "mc.json", json.dumps(obj))
    r = run_cli("--type", "mission-contract", "--input", str(p))
    assert r.returncode == 1
    assert "expected_evidence" in r.stdout


def test_delegation_plan_valid(tmp_path):
    obj = {
        "delegation_plan": {
            "owner_role": "tech-lead",
            "objective": "entregar X",
            "subtasks": [
                {
                    "id": "T1",
                    "agent": "@general",
                    "objective": "fazer",
                    "scope": "escopo",
                    "depends_on": [],
                    "deliverable": "artefato",
                    "expected_evidence": ["cmd: pytest"],
                    "done_when": ["ok"],
                    "risks": ["r"],
                    "mission_contract": {
                        "objective": "fazer",
                        "skill_path": "skills/x/SKILL.md",
                        "allowed_inputs": ["a"],
                        "expected_outputs": ["b"],
                        "forbidden_actions": ["c"],
                        "local_validation_required": True,
                        "expected_evidence": ["cmd: pytest"],
                    },
                    "context_budget": {
                        "class": "C5",
                        "max_input_tokens_est": 2500,
                        "max_output_tokens_est": 600,
                        "priority_evidence": ["paths"],
                        "truncation_policy": "P5->P4",
                    },
                }
            ],
            "integration_criteria": ["all green"],
            "transversal_handoffs": [],
        }
    }
    p = write_tmp(tmp_path, "dp.json", json.dumps(obj))
    r = run_cli("--type", "delegation-plan", "--input", str(p))
    assert r.returncode == 0, r.stdout + r.stderr


def test_delegation_plan_minimal_mission_contract_compat(tmp_path):
    obj = {
        "delegation_plan": {
            "owner_role": "tech-lead",
            "objective": "entregar X",
            "subtasks": [
                {
                    "id": "T1",
                    "agent": "@general",
                    "objective": "fazer",
                    "scope": "escopo",
                    "depends_on": [],
                    "deliverable": "artefato",
                    "expected_evidence": ["cmd: pytest"],
                    "done_when": ["ok"],
                    "risks": ["r"],
                    "mission_contract": {
                        "skill_path": "skills/x/SKILL.md",
                        "allowed_inputs": ["a"],
                        "expected_outputs": ["b"],
                        "forbidden_actions": ["c"],
                        "local_validation_required": True,
                    },
                }
            ],
            "integration_criteria": ["all green"],
        }
    }
    p = write_tmp(tmp_path, "dp.json", json.dumps(obj))
    r = run_cli("--type", "delegation-plan", "--input", str(p))
    assert r.returncode == 0, r.stdout + r.stderr


def test_delegation_plan_invalid_general_without_mission_contract(tmp_path):
    obj = {
        "owner_role": "tech-lead",
        "objective": "entregar X",
        "subtasks": [
            {
                "id": "T1",
                "agent": "@general",
                "objective": "fazer",
                "scope": "escopo",
                "depends_on": [],
                "deliverable": "artefato",
                "expected_evidence": ["cmd: pytest"],
                "done_when": ["ok"],
                "risks": ["r"],
            }
        ],
        "integration_criteria": ["all green"],
    }
    p = write_tmp(tmp_path, "dp.json", json.dumps(obj))
    r = run_cli("--type", "delegation-plan", "--input", str(p))
    assert r.returncode == 1
    assert "mission_contract" in r.stdout


def test_ext_registry_smoke_file():
    r = run_cli("--type", "ext-registry-event", "--input", str(SMOKE_EXT))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK" in r.stdout


def test_ext_registry_invalid_transition(tmp_path):
    obj = json.loads(SMOKE_EXT.read_text(encoding="utf-8").strip())
    obj["event_id"] = "01JTEST0000000000000000002"
    obj["revision"] = 2
    obj["from_status"] = "captured"
    obj["to_status"] = "prepared"
    obj["status"] = "prepared"
    obj["event_kind"] = "state_transition"
    p = write_tmp(tmp_path, "ev.json", json.dumps(obj))
    r = run_cli("--type", "ext-registry-event", "--input", str(p), "--strict")
    assert r.returncode == 1
    assert "TRANSITION" in r.stdout or "transition" in r.stdout.lower()


def test_ext_registry_invalid_missing_required(tmp_path):
    obj = json.loads(SMOKE_EXT.read_text(encoding="utf-8").strip())
    del obj["target"]
    p = write_tmp(tmp_path, "ev.json", json.dumps(obj))
    r = run_cli("--type", "ext-registry-event", "--input", str(p))
    assert r.returncode == 1
    assert "MISSING_FIELD" in r.stdout or "target" in r.stdout


def test_ext_registry_transport_null_with_state_ok(tmp_path):
    """Decisão C: 'nenhum transporte' é expresso com transport=null +
    transport_handle=null + transport_state explícito (não enum)."""
    obj = json.loads(SMOKE_EXT.read_text(encoding="utf-8").strip())
    obj["transport"] = None
    obj["transport_handle"] = None
    obj["transport_state"] = "blocked"
    obj["preflight_snapshot"] = {"transport_state": "blocked", "reason": "both transports unavailable"}
    p = write_tmp(tmp_path, "ev.json", json.dumps(obj))
    r = run_cli("--type", "ext-registry-event", "--input", str(p), "--strict")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK" in r.stdout


def test_ext_registry_transport_null_requires_state(tmp_path):
    obj = json.loads(SMOKE_EXT.read_text(encoding="utf-8").strip())
    obj["transport"] = None
    obj["transport_handle"] = None
    obj["transport_state"] = None
    p = write_tmp(tmp_path, "ev.json", json.dumps(obj))
    r = run_cli("--type", "ext-registry-event", "--input", str(p))
    assert r.returncode == 1
    assert "TRANSPORT_STATE" in r.stdout


def test_ext_registry_transport_null_rejects_handle(tmp_path):
    obj = json.loads(SMOKE_EXT.read_text(encoding="utf-8").strip())
    obj["transport"] = None
    obj["transport_handle"] = "tab:1"
    obj["transport_state"] = "blocked"
    p = write_tmp(tmp_path, "ev.json", json.dumps(obj))
    r = run_cli("--type", "ext-registry-event", "--input", str(p))
    assert r.returncode == 1
    assert "TRANSPORT_HANDLE" in r.stdout


SCRIPT_SUBAGENT = REPO_ROOT / "scripts" / "validate-subagent-summary.py"


DP4_MD_FIXTURES_PARITY = [
    ("done_valid", DP4_DONE_MD, 0),
    ("blocked_valid", DP4_BLOCKED_MD, 0),
    ("done_missing_evidence", DP4_DONE_MD.replace(
        "evidência: `python3 -m pytest -q` => 10 passed, exit 0",
        "evidência: [LACUNA]",
    ), 1),
    ("blocked_missing_r4", """\
## Resumo do Subagente
- objetivo: x
- ação executada: y
- resultado/artefato: z
- evidência: [LACUNA]
- status: blocked
""", 1),
    ("invalid_status", DP4_DONE_MD.replace("status: done", "status: completed"), 1),
]


@pytest.mark.parametrize("name,content,expected_rc", DP4_MD_FIXTURES_PARITY, ids=[x[0] for x in DP4_MD_FIXTURES_PARITY])
def test_dp4_parity_subagent_summary_vs_contract_schemas(tmp_path, name, content, expected_rc):
    p = tmp_path / f"{name}.md"
    p.write_text(content, encoding="utf-8")
    r1 = run_subagent_summary("--input", str(p))
    r2 = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r1.returncode == expected_rc, f"subagent-summary {name}: {r1.stdout}{r1.stderr}"
    assert r2.returncode == expected_rc, f"contract-schemas {name}: {r2.stdout}{r2.stderr}"
    assert (r1.returncode == 0) == (r2.returncode == 0), (
        f"parity mismatch {name}: subagent={r1.returncode} contract={r2.returncode}\n"
        f"subagent:{r1.stdout}\ncontract:{r2.stdout}"
    )


def run_subagent_summary(*args: str, input_text: str | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT_SUBAGENT), *args]
    return subprocess.run(cmd, input=input_text, capture_output=True, text=True, check=False)


# --- A-014: truncamento aplicado exige R8-R10 consistentes + P0-P2 não silencioso ---

def test_a014_dp4_truncamento_aplicado_missing_r8_r10(tmp_path):
    obj = {
        "objetivo": "x", "acao_executada": "y", "resultado_artefato": "z",
        "evidencia": "cmd: pytest => ok", "status": "partial",
        "bloqueios_riscos": "b", "proxima_acao_recomendada": "p",
        "truncamento": "aplicado", "itens_omitidos_resumo": "log grande omitido",
    }
    p = write_tmp(tmp_path, "s.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 1
    assert "R8/A-014" in r.stdout
    assert "R10/A-014" in r.stdout


def test_a014_dp4_truncamento_aplicado_valid(tmp_path):
    obj = {
        "objetivo": "x", "acao_executada": "y", "resultado_artefato": "z",
        "evidencia": "cmd: pytest => ok", "status": "partial",
        "bloqueios_riscos": "b", "proxima_acao_recomendada": "p",
        "contexto_classe": "C2",
        "budget_estimado": "[PREMISSA] tokens_est=ceil(chars/4), input<=6000",
        "truncamento": "aplicado",
        "evidencia_critica_preservada": "sim",
        "itens_omitidos_resumo": "omitido: logs verbosos do pytest; motivo: budget C2; recuperar: cmd:pytest -vv",
    }
    p = write_tmp(tmp_path, "s.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 0, r.stdout + r.stderr


def test_a014_dp4_truncamento_aplicado_ecp_nao_fails(tmp_path):
    obj = {
        "objetivo": "x", "acao_executada": "y", "resultado_artefato": "z",
        "evidencia": "cmd: pytest => ok", "status": "partial",
        "bloqueios_riscos": "b", "proxima_acao_recomendada": "p",
        "contexto_classe": "C2", "budget_estimado": "[PREMISSA] x",
        "truncamento": "aplicado", "evidencia_critica_preservada": "nao",
        "itens_omitidos_resumo": "omitido trecho grande",
    }
    p = write_tmp(tmp_path, "s.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 1
    assert "P0-P2" in r.stdout


def test_a014_dp4_truncamento_aplicado_p0_p2_heuristic_fails(tmp_path):
    obj = {
        "objetivo": "x", "acao_executada": "y", "resultado_artefato": "z",
        "evidencia": "cmd: pytest => ok", "status": "partial",
        "bloqueios_riscos": "b", "proxima_acao_recomendada": "p",
        "contexto_classe": "C3", "budget_estimado": "[PREMISSA] x",
        "truncamento": "aplicado", "evidencia_critica_preservada": "sim",
        "itens_omitidos_resumo": "omitido P1 pedido do usuario por budget",
    }
    p = write_tmp(tmp_path, "s.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 1
    assert "P0/P1/P2" in r.stdout or "P0-P2" in r.stdout


def test_a014_subagent_summary_truncamento_aplicado_missing_fields(tmp_path):
    md = """\
## Resumo do Subagente
- objetivo: x
- ação executada: y
- resultado/artefato: z
- evidência: cmd: pytest => ok
- status: partial
- bloqueios/riscos: b
- próxima ação recomendada: p
- truncamento: aplicado
- itens_omitidos_resumo: log omitido
"""
    p = write_tmp(tmp_path, "s.md", md)
    r = run_subagent_summary("--input", str(p))
    assert r.returncode == 1
    assert "A-014" in r.stdout


# --- A-015: gate segurança externa ---

def test_a015_dp4_done_externa_nao_validada_fails(tmp_path):
    obj = {
        "objetivo": "x", "acao_executada": "y", "resultado_artefato": "z",
        "evidencia": "fonte web: externa_nao_validada; resumo de artigo",
        "status": "done",
    }
    p = write_tmp(tmp_path, "s.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 1
    assert "A-015" in r.stdout


def test_a015_dp4_done_externa_nao_validada_confirmada_localmente_ok(tmp_path):
    obj = {
        "objetivo": "x", "acao_executada": "y", "resultado_artefato": "z",
        "evidencia": "fonte web: externa_nao_validada; validada contra cmd:pytest; confirmada_localmente por file:src/x.py:10",
        "status": "done",
    }
    p = write_tmp(tmp_path, "s.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 0, r.stdout + r.stderr


def test_a015_dp4_partial_externa_nao_validada_ok(tmp_path):
    obj = {
        "objetivo": "x", "acao_executada": "y", "resultado_artefato": "z",
        "evidencia": "fonte web: externa_nao_validada",
        "status": "partial",
        "bloqueios_riscos": "aguarda validacao local",
        "proxima_acao_recomendada": "validar com cmd:pytest",
    }
    p = write_tmp(tmp_path, "s.json", json.dumps(obj, ensure_ascii=False))
    r = run_cli("--type", "dp4-summary", "--input", str(p))
    assert r.returncode == 0, r.stdout + r.stderr


def test_a015_subagent_summary_done_externa_nao_validada_fails(tmp_path):
    md = """\
## Resumo do Subagente
- objetivo: x
- ação executada: y
- resultado/artefato: z
- evidência: consulta externa externa_nao_validada sem checagem
- status: done
"""
    p = write_tmp(tmp_path, "s.md", md)
    r = run_subagent_summary("--input", str(p))
    assert r.returncode == 1
    assert "A-015" in r.stdout
