"""Testes para scripts/render-operational-status.py (T2/F2).

Cobre: determinismo, banner não-SoT, --check missing target (no-write) / missing input,
e ausência de vazamento de path absoluto / generated_at.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "render-operational-status.py"


def _load_module(name: str = "render_operational_status_under_test"):
    loader = importlib.machinery.SourceFileLoader(name, str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


def run_cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(cwd) if cwd else None,
    )


def _sample_snapshot() -> dict:
    # Fixture mínima mas representativa (schema operational-snapshot.v1).
    return {
        "schema_version": "operational-snapshot.v1",
        "kind": "derived_operational_snapshot",
        "authority": "non_sot_derived_view",
        "source_repo": "opencode-orchestrator",
        "input_fingerprint": "abc123",
        "generator": {"name": "generate-operational-snapshot.py", "version": "1"},
        "sot_refs": [
            "docs/ARCHITECTURE.md#5.3",
            "references/event-envelope.schema.json",
        ],
        "results": [
            {
                "id": "s3_corpus_report",
                "status": "pass",
                "status_basis": "adapter_json",
                "epistemic": "factual",
                "evidence_ref": {"type": "cmd", "locator": "python3 scripts/validate-s3-corpus-report.py --json"},
                "note": "ok",
                "result": {"exit_code": 0, "mismatches_total": 0},
            },
            {
                "id": "routing_catalog_sample",
                "status": "fail",
                "status_basis": "adapter_json",
                "reason_code": "not_mapped",
                "epistemic": "factual",
                "evidence_ref": {"type": "cmd", "locator": "python3 scripts/validate-routing-catalog.py --input docs/routing-catalog-sample.proposta.json --json"},
                "note": "validator reportou ok=false",
                "result": {"exit_code": 0, "ok": False},
            },
        ],
        "drift": {"detected": False, "reasons": []},
        "health": {"ok": False, "summary": "has_fail"},
        "limitations": [
            "non_sot_derived_view: não substitui SoTs (references/*, docs/ARCHITECTURE.md §5.3).",
            "validation-time snapshot: sem telemetria real-time.",
        ],
    }


def test_render_deterministico_mesma_entrada_mesmos_bytes():
    m = _load_module("render_status_determinism")
    snap = _sample_snapshot()
    b1 = m.canonical_md_bytes(m.render_markdown(snap, "artifacts/operational-snapshot.v1.json"))
    b2 = m.canonical_md_bytes(m.render_markdown(snap, "artifacts/operational-snapshot.v1.json"))
    assert b1 == b2
    text = b1.decode("utf-8")
    assert text.endswith("\n")
    assert "\r\n" not in text
    # resultados ordenados por id (routing_catalog_sample antes de s3_corpus_report)
    assert text.index("routing_catalog_sample") < text.index("s3_corpus_report")


def test_render_contem_banner_non_sot_e_nao_autoritativo():
    m = _load_module("render_status_banner")
    md = m.render_markdown(_sample_snapshot(), "snapshot.json")
    assert "non_sot_derived_view" in md
    assert "não autoritativo" in md
    assert "docs/ARCHITECTURE.md §5.3" in md
    assert "references/*" in md
    assert "GUIA curado prevalece para narrativa" in md
    # tabela e seções mínimas
    assert "| id | status | status_basis | reason_code | epistemic | evidence_locator | note |" in md
    assert "## Limitações [LACUNA]" in md
    assert "fonte: `snapshot.json`" in md


def test_check_missing_target_retorna_1_e_nao_cria_arquivo_nem_pai(tmp_path: Path):
    snap_path = tmp_path / "snapshot.json"
    snap_path.write_text(json.dumps(_sample_snapshot()), encoding="utf-8")
    target = tmp_path / "nope-dir" / "status.md"
    assert not target.parent.exists()

    r = run_cli("--input", str(snap_path), "--output", str(target), "--check")
    assert r.returncode == 1, r.stdout + r.stderr
    assert not target.exists()
    assert not target.parent.exists()
    assert "DRIFT" in (r.stderr + r.stdout)


def test_check_missing_input_retorna_2(tmp_path: Path):
    missing_input = tmp_path / "missing-snapshot.json"
    target = tmp_path / "status.md"
    r = run_cli("--input", str(missing_input), "--output", str(target), "--check")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "input ausente" in (r.stderr + r.stdout)
    assert not target.exists()


def test_render_nao_vaza_path_absoluto_nem_generated_at(tmp_path: Path):
    m = _load_module("render_status_no_leak")
    snap = _sample_snapshot()
    # input absoluto deve ser sanitizado no rodapé
    abs_input = str((tmp_path / "snapshots" / "operational-snapshot.v1.json").resolve())
    md = m.render_markdown(snap, m._safe_source_label(abs_input, REPO_ROOT))
    assert "generated_at" not in md
    assert "generated_at" not in json.dumps(snap)
    # não deve vazar o path absoluto passado
    assert abs_input not in md
    assert "/home/" not in md
    # mas deve ter alguma fonte segura
    assert "fonte:" in md


def _sample_snapshot_with_tasks(status: str = "ok") -> dict:
    snap = _sample_snapshot()
    snap["tasks"] = {
        "source": "docs/status/project-tasks.json",
        "schema_version": "project-tasks.v1",
        "status": status,
        "summary": {
            "total": 3,
            "pendente": 1,
            "em_andamento": 1,
            "concluido": 1,
            "bloqueado": 0,
        },
        "items": [
            {
                "id": "TASK-002",
                "title": "Segunda tarefa",
                "status": "em_andamento",
                "owner": "maintainer",
                "scope": "s",
                "acceptance": ["a"],
                "evidence": ["cmd: pytest -q ok"],
                "blocked_by": [],
                "notes": "em progresso",
                "updated_at": "2026-12-10",
            },
            {
                "id": "TASK-001",
                "title": "Primeira tarefa",
                "status": "concluido",
                "owner": "maintainer",
                "scope": "s",
                "acceptance": ["a"],
                "evidence": ["file: x.py"],
                "blocked_by": [],
                "notes": "",
                "updated_at": "2026-12-10",
            },
            {
                "id": "TASK-003",
                "title": "Terceira tarefa bloqueada",
                "status": "bloqueado",
                "owner": "maintainer",
                "scope": "s",
                "acceptance": ["a"],
                "evidence": [],
                "blocked_by": ["TASK-001"],
                "notes": "aguardando",
                "updated_at": "2026-12-10",
            },
        ],
    }
    if status != "ok":
        snap["tasks"]["note"] = "[LACUNA] input ausente: docs/status/project-tasks.json"
        snap["tasks"]["items"] = []
        snap["tasks"]["summary"] = {"total": 0, "pendente": 0, "em_andamento": 0, "concluido": 0, "bloqueado": 0}
    return snap


def test_render_secao_tarefas_com_contagens_e_tabela():
    m = _load_module("render_status_tasks")
    md = m.render_markdown(_sample_snapshot_with_tasks("ok"), "snapshot.json")
    assert "## Tarefas do projeto" in md
    assert "source: `docs/status/project-tasks.json`" in md
    assert "status: `ok`" in md
    assert "summary: total=3 pendente=1 em_andamento=1 concluido=1 bloqueado=0" in md
    # cabeçalho da tabela (inclui plan_ref)
    assert "| id | status | title | owner | plan_ref | blocked_by | evidence(notes) |" in md
    # ordenado por id
    assert md.index("TASK-001") < md.index("TASK-002") < md.index("TASK-003")
    assert "TASK-001" in md
    assert "concluido" in md
    assert "TASK-003" in md
    assert "aguardando" in md
    # plan_ref ausente/vazio => '-'
    assert "| TASK-001 | concluido | Primeira tarefa | maintainer | - |" in md


def test_render_tarefas_ausente_mostra_lacuna():
    m = _load_module("render_status_tasks_missing")
    md = m.render_markdown(_sample_snapshot(), "snapshot.json")  # sem bloco tasks
    assert "## Tarefas do projeto" in md
    assert "[LACUNA]" in md
    assert "bloco `tasks` ausente" in md


def test_render_tarefas_unknown_mostra_lacuna():
    m = _load_module("render_status_tasks_unknown")
    md = m.render_markdown(_sample_snapshot_with_tasks("unknown"), "snapshot.json")
    assert "## Tarefas do projeto" in md
    assert "status: `unknown`" in md
    assert "sem inventário confiável" in md
    assert "[LACUNA]" in md



def test_render_tarefas_mostra_plan_ref_quando_presente():
    m = _load_module("render_status_tasks_plan_ref")
    snap = _sample_snapshot_with_tasks("ok")
    snap["tasks"]["items"][0]["plan_ref"] = "docs/status/plans/TASK-002.md"  # TASK-002
    snap["tasks"]["items"][1]["plan_ref"] = ""  # TASK-001 vazio
    # TASK-003 sem campo (compat)
    md = m.render_markdown(snap, "snapshot.json")
    assert "| id | status | title | owner | plan_ref | blocked_by | evidence(notes) |" in md
    assert "docs/status/plans/TASK-002.md" in md
    # vazio/ausente => '-'
    assert "| TASK-001 | concluido | Primeira tarefa | maintainer | - |" in md
    assert "| TASK-003 | bloqueado | Terceira tarefa bloqueada | maintainer | - | TASK-001 |" in md
