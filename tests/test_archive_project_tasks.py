import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


def run_archive(*args, cwd=None):
    cmd = [sys.executable, "scripts/archive-project-tasks.py", *args]
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def copy_scripts(repo: Path):
    (repo / "scripts").mkdir(exist_ok=True)
    src_dir = Path(__file__).resolve().parents[1] / "scripts"
    for name in ["archive-project-tasks.py", "validate-project-tasks.py"]:
        (repo / "scripts" / name).write_text((src_dir / name).read_text(encoding="utf-8"), encoding="utf-8")


def make_task(tid, status, updated_at, plan_ref=None):
    t = {
        "id": tid,
        "title": f"Task {tid}",
        "status": status,
        "owner": "maintainer",
        "scope": "s",
        "acceptance": ["a"],
        "evidence": ["e"],
        "blocked_by": ["dep"] if status == "bloqueado" else [],
        "notes": "",
        "updated_at": updated_at,
    }
    if plan_ref is not None:
        t["plan_ref"] = plan_ref
    return t


def base_doc(tasks):
    return {"schema_version": "project-tasks.v1", "project": "opencode-orchestrator", "tasks": tasks}


def test_dry_run_does_not_write(tmp_path):
    repo = tmp_path
    copy_scripts(repo)
    plans = repo / "docs/status/plans"
    plans.mkdir(parents=True)
    (plans / "TASK-001-a.md").write_text("# plan\n", encoding="utf-8")
    inp = repo / "docs/status/project-tasks.json"
    tasks = [make_task(f"TASK-{i:03d}", "concluido", f"2026-01-{i:02d}", plan_ref=f"docs/status/plans/TASK-{i:03d}-a.md" if i == 1 else "") for i in range(1, 13)]
    # only task 1 has real plan file
    for i in range(2, 13):
        tasks[i-1]["plan_ref"] = ""
    write_json(inp, base_doc(tasks))
    before = inp.read_text(encoding="utf-8")
    r = run_archive("--input", str(inp), "--archive-dir", str(repo / "docs/status/archive"), "--plans-dir", str(plans), "--plans-archive-dir", str(repo / "docs/status/plans/archive"), "--keep-done", "10", "--json", cwd=repo)
    assert r.returncode == 0, r.stderr + r.stdout
    out = json.loads(r.stdout)
    assert out["dry_run"] is True
    assert out["ok"] is True
    assert len(out["moved_tasks"]) == 2
    # oldest two
    assert out["moved_tasks"] == ["TASK-001", "TASK-002"]
    assert inp.read_text(encoding="utf-8") == before
    assert not (repo / "docs/status/archive").exists() or list((repo / "docs/status/archive").glob("*.json")) == []
    assert (plans / "TASK-001-a.md").exists()
    # M1: dry-run não usa data atual e não expõe archived_at inventado
    assert "archived_at" not in out or out["archived_at"] is None


def test_apply_moves_tasks_plans_and_updates_plan_ref(tmp_path):
    repo = tmp_path
    copy_scripts(repo)
    plans = repo / "docs/status/plans"
    archive_dir = repo / "docs/status/archive"
    plans_archive = repo / "docs/status/plans/archive"
    plans.mkdir(parents=True)
    (plans / "TASK-001-a.md").write_text("# plan 1\n", encoding="utf-8")
    inp = repo / "docs/status/project-tasks.json"
    tasks = [
        make_task("TASK-001", "concluido", "2026-01-01", plan_ref="docs/status/plans/TASK-001-a.md"),
        make_task("TASK-002", "concluido", "2026-01-02", plan_ref=""),
        make_task("TASK-003", "concluido", "2026-01-03", plan_ref=""),
        make_task("TASK-004", "em_andamento", "2026-01-04", plan_ref=""),
    ]
    write_json(inp, base_doc(tasks))
    r = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "2", "--apply", "--json", cwd=repo)
    assert r.returncode == 0, r.stderr + r.stdout
    out = json.loads(r.stdout)
    assert out["dry_run"] is False
    assert out["moved_tasks"] == ["TASK-001"]
    assert out["kept_done"] == ["TASK-003", "TASK-002"] or set(out["kept_done"]) == {"TASK-002", "TASK-003"}
    # active updated
    active = read_json(inp)
    ids = [t["id"] for t in active["tasks"]]
    assert ids == ["TASK-002", "TASK-003", "TASK-004"]
    # archive written
    arch_files = list(archive_dir.glob("project-tasks-*.json"))
    assert len(arch_files) == 1
    arch = read_json(arch_files[0])
    assert arch["schema_version"] == "project-tasks-archive.v1"
    assert arch["project"] == "opencode-orchestrator"
    assert [t["id"] for t in arch["tasks"]] == ["TASK-001"]
    assert arch["tasks"][0]["plan_ref"] == "docs/status/plans/archive/TASK-001-a.md"
    # M1: archived_at determinístico (max updated_at das movidas), sem date.today()
    assert arch["archived_at"] == "2026-01-01"
    # plan moved
    assert not (plans / "TASK-001-a.md").exists()
    assert (plans_archive / "TASK-001-a.md").exists()
    assert out["moved_plans"][0]["from"].endswith("docs/status/plans/TASK-001-a.md")


def test_idempotent_second_run(tmp_path):
    repo = tmp_path
    copy_scripts(repo)
    plans = repo / "docs/status/plans"
    archive_dir = repo / "docs/status/archive"
    plans_archive = repo / "docs/status/plans/archive"
    plans.mkdir(parents=True)
    inp = repo / "docs/status/project-tasks.json"
    tasks = [make_task(f"TASK-{i:03d}", "concluido", f"2026-01-{i:02d}") for i in range(1, 5)]
    write_json(inp, base_doc(tasks))
    r1 = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "2", "--apply", "--json", cwd=repo)
    assert r1.returncode == 0
    out1 = json.loads(r1.stdout)
    assert len(out1["moved_tasks"]) == 2
    active_after = inp.read_text(encoding="utf-8")
    r2 = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "2", "--apply", "--json", cwd=repo)
    assert r2.returncode == 0
    out2 = json.loads(r2.stdout)
    assert out2["moved_tasks"] == []
    assert out2["archive_file"] is None
    assert inp.read_text(encoding="utf-8") == active_after
    # no extra archive files
    assert len(list(archive_dir.glob("project-tasks-*.json"))) == 1


def test_never_moves_non_concluded(tmp_path):
    repo = tmp_path
    copy_scripts(repo)
    plans = repo / "docs/status/plans"
    archive_dir = repo / "docs/status/archive"
    plans_archive = repo / "docs/status/plans/archive"
    plans.mkdir(parents=True)
    inp = repo / "docs/status/project-tasks.json"
    tasks = [
        make_task("TASK-001", "concluido", "2026-01-01"),
        make_task("TASK-002", "pendente", "2026-01-02"),
        make_task("TASK-003", "em_andamento", "2026-01-03"),
        make_task("TASK-004", "bloqueado", "2026-01-04"),
        make_task("TASK-005", "concluido", "2026-01-05"),
    ]
    write_json(inp, base_doc(tasks))
    r = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "1", "--apply", "--json", cwd=repo)
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["moved_tasks"] == ["TASK-001"]
    active = read_json(inp)
    ids = [t["id"] for t in active["tasks"]]
    assert ids == ["TASK-002", "TASK-003", "TASK-004", "TASK-005"]
    statuses = {t["id"]: t["status"] for t in active["tasks"]}
    assert statuses["TASK-002"] == "pendente"
    assert statuses["TASK-003"] == "em_andamento"
    assert statuses["TASK-004"] == "bloqueado"


def test_keep_done_respected(tmp_path):
    repo = tmp_path
    copy_scripts(repo)
    inp = repo / "docs/status/project-tasks.json"
    tasks = [make_task(f"TASK-{i:03d}", "concluido", f"2026-01-{i:02d}") for i in range(1, 12)]  # 11 done
    write_json(inp, base_doc(tasks))
    r = run_archive("--input", str(inp), "--archive-dir", str(repo / "docs/status/archive"), "--plans-dir", str(repo / "docs/status/plans"), "--plans-archive-dir", str(repo / "docs/status/plans/archive"), "--keep-done", "10", "--json", cwd=repo)
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["moved_tasks"] == ["TASK-001"]
    assert len(out["kept_done"]) == 10


def test_invalid_contract_exits_2_without_writing(tmp_path):
    repo = tmp_path
    copy_scripts(repo)
    inp = repo / "docs/status/project-tasks.json"
    # contrato inválido: falta schema_version/tasks structure quebrada + status inválido
    bad = {"project": "x", "tasks": [{"id": "TASK-1", "status": "INVALIDO"}]}
    write_json(inp, bad)
    before = inp.read_text(encoding="utf-8")
    archive_dir = repo / "docs/status/archive"
    r = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--keep-done", "10", "--apply", "--json", cwd=repo)
    assert r.returncode == 2, r.stderr + r.stdout
    out = json.loads(r.stdout)
    assert out["ok"] is False
    assert out["issues"]
    # sem escrita/mutação
    assert inp.read_text(encoding="utf-8") == before
    assert not archive_dir.exists() or list(archive_dir.glob("*.json")) == []


@pytest.mark.skipif(
    os.geteuid() == 0,
    reason="artefato de root: chmod 0o555 é inócuo para euid 0 (os.remove de dir read-only ainda funciona)",
)
def test_apply_plan_move_failure_returns_exit_1_and_reports_issue(tmp_path):
    repo = tmp_path
    copy_scripts(repo)
    plans = repo / "docs/status/plans"
    archive_dir = repo / "docs/status/archive"
    plans_archive = repo / "docs/status/plans/archive"
    plans.mkdir(parents=True)
    plan = plans / "TASK-001-a.md"
    plan.write_text("# plan 1\n", encoding="utf-8")
    inp = repo / "docs/status/project-tasks.json"
    tasks = [
        make_task("TASK-001", "concluido", "2026-01-01", plan_ref="docs/status/plans/TASK-001-a.md"),
        make_task("TASK-002", "concluido", "2026-01-02", plan_ref=""),
        make_task("TASK-003", "concluido", "2026-01-03", plan_ref=""),
    ]
    write_json(inp, base_doc(tasks))

    # força falha no move: torna dir de origem read-only (os.replace não consegue unlinkar)
    plans_archive.mkdir(parents=True)
    os.chmod(plans, 0o555)
    try:
        r = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "2", "--apply", "--json", cwd=repo)
    finally:
        os.chmod(plans, 0o755)
    assert r.returncode == 1, r.stderr + r.stdout
    out = json.loads(r.stdout)
    assert out["ok"] is False
    assert any(i.get("code") == "PLAN_MOVE_ERROR" for i in out.get("issues", []))
    # JSONs foram persistidos antes do move (ordem segura) - archive existe e active foi atualizado
    arch_files = list(archive_dir.glob("project-tasks-*.json"))
    assert len(arch_files) == 1
    active = read_json(inp)
    assert [t["id"] for t in active["tasks"]] == ["TASK-002", "TASK-003"]
    # plano original ainda existe (move falhou)
    assert plan.exists()


def test_archived_at_arg_is_deterministic(tmp_path):
    repo = tmp_path
    copy_scripts(repo)
    plans = repo / "docs/status/plans"
    archive_dir = repo / "docs/status/archive"
    plans_archive = repo / "docs/status/plans/archive"
    plans.mkdir(parents=True)
    inp = repo / "docs/status/project-tasks.json"
    tasks = [
        make_task("TASK-001", "concluido", "2026-01-01", plan_ref=""),
        make_task("TASK-002", "concluido", "2026-01-02", plan_ref=""),
        make_task("TASK-003", "concluido", "2026-01-03", plan_ref=""),
    ]
    write_json(inp, base_doc(tasks))
    r = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "2", "--apply", "--archived-at", "2026-12-11", "--json", cwd=repo)
    assert r.returncode == 0, r.stderr + r.stdout
    out = json.loads(r.stdout)
    assert out["archived_at"] == "2026-12-11"
    arch_files = list(archive_dir.glob("project-tasks-*.json"))
    assert len(arch_files) == 1
    arch = read_json(arch_files[0])
    assert arch["archived_at"] == "2026-12-11"
    # nome do arquivo usa mês determinístico do archived_at
    assert arch_files[0].name == "project-tasks-2026-12.json"


def test_rerun_reconciles_when_archive_already_contains_ids_active_still_has_them(tmp_path):
    """Falha parcial: archive já promovido, active não promovido => rerun reconcilia sem duplicar."""
    repo = tmp_path
    copy_scripts(repo)
    plans = repo / "docs/status/plans"
    archive_dir = repo / "docs/status/archive"
    plans_archive = repo / "docs/status/plans/archive"
    plans.mkdir(parents=True)
    archive_dir.mkdir(parents=True)
    plans_archive.mkdir(parents=True)
    # estado parcial: archive já tem TASK-001, active ainda tem TASK-001
    archived_task = make_task("TASK-001", "concluido", "2026-01-01", plan_ref="docs/status/plans/archive/TASK-001-a.md")
    write_json(archive_dir / "project-tasks-2026-01.json", {
        "schema_version": "project-tasks-archive.v1",
        "project": "opencode-orchestrator",
        "archived_at": "2026-01-01",
        "source": "docs/status/project-tasks.json",
        "tasks": [archived_task],
    })
    # plano físico já movido (ou reconciliado) no destino
    (plans_archive / "TASK-001-a.md").write_text("# plan 1\n", encoding="utf-8")
    inp = repo / "docs/status/project-tasks.json"
    tasks = [
        make_task("TASK-001", "concluido", "2026-01-01", plan_ref="docs/status/plans/TASK-001-a.md"),
        make_task("TASK-002", "concluido", "2026-01-02", plan_ref=""),
        make_task("TASK-003", "concluido", "2026-01-03", plan_ref=""),
    ]
    write_json(inp, base_doc(tasks))
    r = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "2", "--apply", "--archived-at", "2026-01-03", "--json", cwd=repo)
    assert r.returncode == 0, r.stderr + r.stdout
    out = json.loads(r.stdout)
    assert out["ok"] is True
    # TASK-001 foi reconciliada (já estava no archive) - não deve duplicar
    arch_files = sorted(archive_dir.glob("project-tasks-*.json"))
    assert len(arch_files) == 1
    arch = read_json(arch_files[0])
    assert [t["id"] for t in arch["tasks"]] == ["TASK-001"]
    # active ficou sem TASK-001
    active = read_json(inp)
    assert [t["id"] for t in active["tasks"]] == ["TASK-002", "TASK-003"]
    # sem duplicação em rerun seguinte
    r2 = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "2", "--apply", "--archived-at", "2026-01-03", "--json", cwd=repo)
    assert r2.returncode == 0, r2.stderr + r2.stdout
    out2 = json.loads(r2.stdout)
    assert out2["moved_tasks"] == []
    assert len(list(archive_dir.glob("project-tasks-*.json"))) == 1


def test_plan_move_reconciles_when_dest_exists_and_source_missing(tmp_path):
    """Reconciliação: destino já existe e source ausente => tratado como já reconciliado."""
    repo = tmp_path
    copy_scripts(repo)
    plans = repo / "docs/status/plans"
    archive_dir = repo / "docs/status/archive"
    plans_archive = repo / "docs/status/plans/archive"
    plans.mkdir(parents=True)
    plans_archive.mkdir(parents=True)
    # source ausente, destino já existe
    (plans_archive / "TASK-001-a.md").write_text("# plan 1\n", encoding="utf-8")
    inp = repo / "docs/status/project-tasks.json"
    tasks = [
        make_task("TASK-001", "concluido", "2026-01-01", plan_ref="docs/status/plans/TASK-001-a.md"),
        make_task("TASK-002", "concluido", "2026-01-02", plan_ref=""),
        make_task("TASK-003", "concluido", "2026-01-03", plan_ref=""),
    ]
    write_json(inp, base_doc(tasks))
    r = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "2", "--apply", "--archived-at", "2026-01-03", "--json", cwd=repo)
    assert r.returncode == 0, r.stderr + r.stdout
    out = json.loads(r.stdout)
    assert out["ok"] is True
    assert out["moved_tasks"] == ["TASK-001"]
    # plan_ref no archive aponta para destino existente
    arch = read_json(next(archive_dir.glob("project-tasks-*.json")))
    assert arch["tasks"][0]["plan_ref"] == "docs/status/plans/archive/TASK-001-a.md"
    # sem erro de move
    assert not any(i.get("code") == "PLAN_MOVE_ERROR" for i in out.get("issues", []))


def test_apply_active_promote_failure_does_not_duplicate_on_rerun(tmp_path, monkeypatch):
    """Falha ao promover active após archive promovido => rerun reconcilia sem duplicar."""
    repo = tmp_path
    copy_scripts(repo)
    plans = repo / "docs/status/plans"
    archive_dir = repo / "docs/status/archive"
    plans_archive = repo / "docs/status/plans/archive"
    plans.mkdir(parents=True)
    (plans / "TASK-001-a.md").write_text("# plan 1\n", encoding="utf-8")
    inp = repo / "docs/status/project-tasks.json"
    tasks = [
        make_task("TASK-001", "concluido", "2026-01-01", plan_ref="docs/status/plans/TASK-001-a.md"),
        make_task("TASK-002", "concluido", "2026-01-02", plan_ref=""),
        make_task("TASK-003", "concluido", "2026-01-03", plan_ref=""),
    ]
    write_json(inp, base_doc(tasks))

    # importa o módulo para monkeypatch de os.replace (falha só no promote do active)
    import importlib.util
    script = repo / "scripts" / "archive-project-tasks.py"
    spec = importlib.util.spec_from_file_location("archive_project_tasks_mod", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[attr-defined]

    real_replace = os.replace
    calls = {"n": 0}

    def flaky_replace(src, dst):
        calls["n"] += 1
        # 1º replace = promote do archive; 2º = promote do active => falha
        if calls["n"] == 2:
            raise OSError("simulated active promote failure")
        return real_replace(src, dst)

    monkeypatch.setattr(mod.os, "replace", flaky_replace)
    rc = mod.main(["--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "2", "--apply", "--archived-at", "2026-01-03", "--json"])
    assert rc == 1
    # archive foi promovido, active não
    arch_files = list(archive_dir.glob("project-tasks-*.json"))
    assert len(arch_files) == 1
    active = read_json(inp)
    assert "TASK-001" in [t["id"] for t in active["tasks"]]  # active ainda tem

    # rerun real (sem monkeypatch) deve reconciliar sem duplicar
    r2 = run_archive("--input", str(inp), "--archive-dir", str(archive_dir), "--plans-dir", str(plans), "--plans-archive-dir", str(plans_archive), "--keep-done", "2", "--apply", "--archived-at", "2026-01-03", "--json", cwd=repo)
    assert r2.returncode == 0, r2.stderr + r2.stdout
    out2 = json.loads(r2.stdout)
    assert out2["ok"] is True
    active2 = read_json(inp)
    assert [t["id"] for t in active2["tasks"]] == ["TASK-002", "TASK-003"]
    # sem duplicação de archive
    arch_files2 = list(archive_dir.glob("project-tasks-*.json"))
    assert len(arch_files2) == 1
    arch = read_json(arch_files2[0])
    assert [t["id"] for t in arch["tasks"]] == ["TASK-001"]
