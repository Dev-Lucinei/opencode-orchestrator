#!/usr/bin/env python3
"""Archiva tasks concluídas excedentes de project-tasks.json (report-only/dry-run por padrão).

Stdlib-only, sem rede. Não altera CI/ARCHITECTURE §5.3.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA_ACTIVE = "project-tasks.v1"
SCHEMA_ARCHIVE = "project-tasks-archive.v1"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _atomic_write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    data = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, path)


def _is_nonempty_str(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _task_date_key(task: dict[str, Any]) -> tuple[str, str]:
    # oldest first by updated_at, then id
    updated = task.get("updated_at")
    tid = task.get("id")
    updated_s = updated if isinstance(updated, str) else "9999-99-99"
    tid_s = tid if isinstance(tid, str) else ""
    return (updated_s, tid_s)


def _load_validate_tasks() -> Any:
    """Carrega validate_tasks de scripts/validate-project-tasks.py (mesmo dir do script)."""
    here = Path(__file__).resolve().parent
    cand = here / "validate-project-tasks.py"
    if not cand.exists():
        # fallback: cwd/scripts
        cand2 = Path.cwd() / "scripts" / "validate-project-tasks.py"
        if cand2.exists():
            cand = cand2
        else:
            return None
    spec = importlib.util.spec_from_file_location("validate_project_tasks_mod", cand)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[attr-defined]
    return getattr(mod, "validate_tasks", None)


def _normalize_contract_issues(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for it in raw:
        if not isinstance(it, dict):
            issues.append({"code": "CONTRACT_INVALID", "msg": str(it)})
            continue
        issues.append({
            "code": it.get("code", "CONTRACT_INVALID"),
            "msg": it.get("msg", "contrato inválido"),
        })
    return issues


def _max_updated_at(tasks: list[dict[str, Any]]) -> str | None:
    vals: list[str] = []
    for t in tasks:
        u = t.get("updated_at")
        if isinstance(u, str) and DATE_RE.match(u):
            vals.append(u)
    if not vals:
        return None
    return sorted(vals)[-1]


def _resolve_archived_at(arg: str | None, moved: list[dict[str, Any]], apply: bool) -> str | None:
    if not apply:
        # dry-run: omit/null, no current date
        if arg:
            return arg
        return None
    if arg:
        return arg
    return _max_updated_at(moved) or "0000-00-00"


def _month_for_archive(moved: list[dict[str, Any]], archived_at: str | None) -> str:
    # deterministic: prefer archived_at month; fallback to max updated_at month among moved tasks; else 0000-00
    if isinstance(archived_at, str) and len(archived_at) >= 7 and archived_at[4] == "-":
        return archived_at[:7]
    months = []
    for t in moved:
        u = t.get("updated_at")
        if isinstance(u, str) and len(u) >= 7 and u[4] == "-":
            months.append(u[:7])
    if months:
        return sorted(months)[-1]
    return "0000-00"


def _pick_archive_path(archive_dir: Path, month: str) -> Path:
    base = archive_dir / f"project-tasks-{month}.json"
    if not base.exists():
        return base
    n = 2
    while True:
        cand = archive_dir / f"project-tasks-{month}-{n}.json"
        if not cand.exists():
            return cand
        n += 1


def _load_archived_task_ids(archive_dir: Path) -> set[str]:
    """Carrega IDs já presentes em archives existentes (reconciliação idempotente)."""
    ids: set[str] = set()
    if not archive_dir.exists():
        return ids
    for p in sorted(archive_dir.glob("project-tasks-*.json")):
        if not p.is_file():
            continue
        try:
            obj = _load_json(p)
        except Exception:
            continue
        tasks = obj.get("tasks") if isinstance(obj, dict) else None
        if not isinstance(tasks, list):
            continue
        for t in tasks:
            if isinstance(t, dict) and isinstance(t.get("id"), str):
                ids.add(t["id"])
    return ids


def _relpath(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except Exception:
        return path.as_posix()


def compute_plan_move(plan_ref: Any, plans_dir: Path, plans_archive_dir: Path, repo_root: Path) -> dict[str, Any]:
    res = {"plan_ref": plan_ref, "moved": False, "new_plan_ref": plan_ref, "warning": None}
    if not _is_nonempty_str(plan_ref):
        return res
    ref = str(plan_ref)
    ref_path = Path(ref)
    # only move if within plans_dir
    try:
        ref_resolved = (repo_root / ref_path).resolve() if not ref_path.is_absolute() else ref_path.resolve()
        plans_dir_resolved = plans_dir.resolve()
        plans_archive_resolved = plans_archive_dir.resolve()
    except Exception as e:
        res["warning"] = f"plan_ref resolve error: {ref} ({e})"
        return res
    if plans_archive_resolved in ref_resolved.parents or ref_resolved == plans_archive_resolved:
        # already archived (path aponta para archive). Reconcilia estado parcial: JSON atualizado mas arquivo físico não movido.
        if not ref_resolved.exists():
            src_candidate = plans_dir / ref_resolved.name
            if src_candidate.exists() and src_candidate.is_file():
                try:
                    plans_archive_dir.mkdir(parents=True, exist_ok=True)
                    os.replace(src_candidate, ref_resolved)
                    res["moved"] = True
                    res["src"] = _relpath(src_candidate.resolve(), repo_root)
                    res["dest"] = _relpath(ref_resolved, repo_root)
                    res["new_plan_ref"] = _relpath(ref_resolved, repo_root)
                    res["warning"] = f"plan_ref reconciliado (arquivo movido para destino já referenciado): {ref}"
                except Exception as e:
                    res["warning"] = f"plan_ref archive apontado mas ausente; falha ao reconciliar {ref}: {e}"
            else:
                res["warning"] = f"plan_ref aponta para archive mas arquivo não existe: {ref}"
        return res
    if plans_dir_resolved not in ref_resolved.parents:
        res["warning"] = f"plan_ref fora de plans_dir, não movido: {ref}"
        return res
    # Reconciliação: source ausente mas destino já existe => já reconciliado (rerun pós-falha parcial).
    dest = plans_archive_dir / ref_resolved.name
    if not ref_resolved.exists():
        if dest.exists() and dest.is_file():
            res["new_plan_ref"] = _relpath(dest.resolve(), repo_root)
            res["warning"] = f"plan_ref reconciliado (source ausente, destino já existe): {ref}"
            return res
        res["warning"] = f"plan_ref não encontrado, não movido: {ref}"
        return res
    if not ref_resolved.is_file():
        res["warning"] = f"plan_ref não é arquivo, não movido: {ref}"
        return res
    # avoid overwrite: if exists with different content keep deterministic suffix
    if dest.exists():
        # source existe e destino existe => conflito (não sobrescrever silenciosamente)
        res["warning"] = f"plan_ref conflito (source e destino existem), não movido: {ref} -> {_relpath(dest.resolve(), repo_root)}"
        return res
    res["moved"] = True
    res["src"] = _relpath(ref_resolved, repo_root)
    res["dest"] = _relpath(dest, repo_root)
    res["new_plan_ref"] = _relpath(dest, repo_root)
    return res


def _emit(result: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f"dry_run={result.get('dry_run')} moved_tasks={len(result.get('moved_tasks', []))} kept_done={len(result.get('kept_done', []))}")
        for i in result.get("issues", []):
            print(f"- {i.get('code')}: {i.get('msg')}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Arquiva tasks concluídas excedentes (dry-run por padrão).")
    ap.add_argument("--input", default="docs/status/project-tasks.json")
    ap.add_argument("--archive-dir", default="docs/status/archive")
    ap.add_argument("--plans-dir", default="docs/status/plans")
    ap.add_argument("--plans-archive-dir", default="docs/status/plans/archive")
    ap.add_argument("--keep-done", type=int, default=10)
    ap.add_argument("--archived-at", dest="archived_at", default=None, help="Data determinística YYYY-MM-DD para archived_at (apply).")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.keep_done < 0:
        msg = "--keep-done deve ser >= 0"
        result = {"ok": False, "dry_run": not args.apply, "issues": [{"code": "USAGE", "msg": msg}]}
        _emit(result, args.json)
        return 2

    if args.archived_at is not None and not DATE_RE.match(args.archived_at):
        msg = "--archived-at deve ser YYYY-MM-DD"
        result = {"ok": False, "dry_run": not args.apply, "issues": [{"code": "USAGE", "msg": msg}]}
        _emit(result, args.json)
        return 2

    input_path = Path(args.input)
    archive_dir = Path(args.archive_dir)
    plans_dir = Path(args.plans_dir)
    plans_archive_dir = Path(args.plans_archive_dir)
    repo_root = Path(".")

    issues: list[dict[str, Any]] = []
    try:
        obj = _load_json(input_path)
    except Exception as e:
        msg = f"falha ao ler/parsear JSON: {e}"
        result = {"ok": False, "dry_run": not args.apply, "issues": [{"code": "PARSE", "msg": msg}]}
        _emit(result, args.json)
        return 2

    # A2: validar contrato antes de calcular/mutar/arquivar
    validate_tasks = _load_validate_tasks()
    if validate_tasks is None:
        # fallback mínimo local (não silencioso)
        if not isinstance(obj, dict) or obj.get("schema_version") != SCHEMA_ACTIVE or not isinstance(obj.get("tasks"), list):
            result = {"ok": False, "dry_run": not args.apply, "issues": [{"code": "INVALID_INPUT", "msg": "input inválido e validador project-tasks indisponível"}]}
            _emit(result, args.json)
            return 2
        contract_issues = []
    else:
        try:
            contract_issues = validate_tasks(obj, input_path=input_path)
        except TypeError:
            contract_issues = validate_tasks(obj, input_path)  # compat
    # Reconciliação conhecida: PLAN_REF_MISSING é tolerado quando basename existe em plans_archive_dir.
    reconciled_plan_ref_issues: list[dict[str, Any]] = []
    blocking_contract_issues: list[dict[str, Any]] = []
    for it in contract_issues:
        code = it.get("code") if isinstance(it, dict) else None
        msg = it.get("msg", "") if isinstance(it, dict) else str(it)
        reconciled = False
        if code == "PLAN_REF_MISSING":
            # extrai path do final da mensagem
            m = re.search(r"plan_ref aponta para path inexistente: (.+)$", msg)
            if m:
                ref = m.group(1).strip()
                ref_p = Path(ref)
                if ref_p.name and "plans/archive" not in ref_p.as_posix():
                    if (plans_archive_dir / ref_p.name).exists():
                        reconciled = True
        if reconciled:
            reconciled_plan_ref_issues.append({"code": "PLAN_REF_RECONCILABLE", "msg": f"plan_ref reconciliável (destino existe em archive): {msg}"})
        else:
            blocking_contract_issues.append(it)
    if blocking_contract_issues:
        result = {
            "ok": False,
            "dry_run": not args.apply,
            "moved_tasks": [],
            "kept_done": [],
            "archive_file": None,
            "moved_plans": [],
            "issues": _normalize_contract_issues(blocking_contract_issues) + reconciled_plan_ref_issues,
        }
        _emit(result, args.json)
        return 2
    if reconciled_plan_ref_issues:
        issues.extend(reconciled_plan_ref_issues)

    # contrato mínimo estrutural (defensivo, mesmo após validador)
    if not isinstance(obj, dict) or obj.get("schema_version") != SCHEMA_ACTIVE or not isinstance(obj.get("tasks"), list):
        msg = "input inválido: esperado objeto com schema_version=project-tasks.v1 e tasks[]"
        result = {"ok": False, "dry_run": not args.apply, "issues": [{"code": "INVALID_INPUT", "msg": msg}]}
        _emit(result, args.json)
        return 2

    tasks = obj["tasks"]
    done = [t for t in tasks if isinstance(t, dict) and t.get("status") == "concluido"]

    # keep most recent N done
    done_sorted_desc = sorted([t for t in done if isinstance(t, dict)], key=_task_date_key, reverse=True)
    keep = done_sorted_desc[: args.keep_done]
    keep_ids = {t.get("id") for t in keep if isinstance(t.get("id"), str)}
    # preserve original order for kept tasks in active file
    moved = [t for t in tasks if isinstance(t, dict) and t.get("status") == "concluido" and t.get("id") not in keep_ids]
    kept_active = [t for t in tasks if not (isinstance(t, dict) and t.get("status") == "concluido" and t.get("id") not in keep_ids)]

    archived_at = _resolve_archived_at(args.archived_at, moved, args.apply)

    # Reconciliação: IDs já presentes em archives existentes não devem ser duplicados.
    already_archived_ids = _load_archived_task_ids(archive_dir)
    to_archive: list[dict[str, Any]] = []
    reconcile_only: list[dict[str, Any]] = []
    for t in moved:
        tid = t.get("id")
        if isinstance(tid, str) and tid in already_archived_ids:
            reconcile_only.append(t)
        else:
            to_archive.append(t)

    moved_plans: list[dict[str, Any]] = []
    archive_tasks: list[dict[str, Any]] = []
    # Processa todas as movidas (inclui reconcile_only) para reconciliar plan_ref/planos.
    for t in moved:
        t2 = json.loads(json.dumps(t, ensure_ascii=False))  # deep copy
        pm = compute_plan_move(t2.get("plan_ref"), plans_dir, plans_archive_dir, repo_root)
        if pm.get("warning"):
            issues.append({"code": "PLAN_MOVE_WARNING", "msg": pm["warning"], "task_id": t2.get("id")})
        if pm.get("moved"):
            t2["plan_ref"] = pm["new_plan_ref"]
            moved_plans.append({"task_id": t2.get("id"), "from": pm["src"], "to": pm["dest"]})
        else:
            if _is_nonempty_str(t2.get("plan_ref")) and pm.get("new_plan_ref") != t2.get("plan_ref"):
                t2["plan_ref"] = pm["new_plan_ref"]
        # Só entra no novo arquivo de archive se não estava arquivado antes.
        tid = t.get("id")
        if not (isinstance(tid, str) and tid in already_archived_ids):
            archive_tasks.append(t2)

    archive_file = None
    if to_archive:
        month = _month_for_archive(to_archive, archived_at)
        archive_file = _pick_archive_path(archive_dir, month).as_posix()

    # Reconciliação de planos órfãos: tasks já arquivadas cujo plan_ref aponta para plans/archive
    # mas o arquivo físico ficou no plans_dir (falha após JSONs persistidos). Não reescreve archives.
    orphan_plan_moves: list[dict[str, Any]] = []
    if args.apply and not moved and archive_dir.exists():
        for p in sorted(archive_dir.glob("project-tasks-*.json")):
            if not p.is_file():
                continue
            try:
                aobj = _load_json(p)
            except Exception:
                continue
            atasks = aobj.get("tasks") if isinstance(aobj, dict) else None
            if not isinstance(atasks, list):
                continue
            for t in atasks:
                if not isinstance(t, dict):
                    continue
                pm = compute_plan_move(t.get("plan_ref"), plans_dir, plans_archive_dir, repo_root)
                if pm.get("warning"):
                    issues.append({"code": "PLAN_MOVE_WARNING", "msg": pm["warning"], "task_id": t.get("id")})
                if pm.get("moved"):
                    orphan_plan_moves.append({"task_id": t.get("id"), "from": pm["src"], "to": pm["dest"]})

    result = {
        "ok": True,
        "dry_run": (not args.apply),
        "moved_tasks": [t.get("id") for t in moved if isinstance(t, dict)],
        "kept_done": [t.get("id") for t in tasks if isinstance(t, dict) and t.get("status") == "concluido" and t.get("id") in keep_ids],
        "archive_file": archive_file,
        "moved_plans": moved_plans,
        "reconciled_tasks": [t.get("id") for t in reconcile_only if isinstance(t, dict)],
        "issues": issues,
    }
    if archived_at is not None:
        result["archived_at"] = archived_at

    needs_apply = bool(to_archive) or bool(reconcile_only) or bool(orphan_plan_moves)
    if args.apply and needs_apply:
        archive_dir.mkdir(parents=True, exist_ok=True)
        plans_archive_dir.mkdir(parents=True, exist_ok=True)

        # Ordem de escrita segura (A1 residual): escrever temps de ambos antes de promover.
        # Promoção: archive primeiro, depois active. Se active falhar após archive promovido,
        # rerun reconcilia por IDs já arquivados (não duplica) e remove do active.
        new_active = dict(obj)
        new_active["tasks"] = kept_active
        archive_tmp: Path | None = None
        active_tmp = input_path.with_name(input_path.name + ".tmp")
        archive_target: Path | None = Path(archive_file) if archive_file else None

        try:
            if to_archive and archive_target is not None:
                archive_obj = {
                    "schema_version": SCHEMA_ARCHIVE,
                    "project": obj.get("project"),
                    "archived_at": archived_at,
                    "source": _relpath(input_path, repo_root),
                    "tasks": archive_tasks,
                }
                archive_target.parent.mkdir(parents=True, exist_ok=True)
                archive_tmp = archive_target.with_name(archive_target.name + ".tmp")
                archive_tmp.write_text(json.dumps(archive_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            # escreve temp do active (sempre que houver reconciliação/mudança de active)
            if to_archive or reconcile_only:
                active_tmp.write_text(json.dumps(new_active, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except Exception as e:
            # limpa temps; nenhum promote ocorreu
            for p in [archive_tmp, active_tmp]:
                try:
                    if p and p.exists():
                        p.unlink()
                except Exception:
                    pass
            issues.append({"code": "WRITE_TEMP_ERROR", "msg": f"falha ao escrever arquivos temporários: {e}"})
            result["ok"] = False
            result["issues"] = issues
            _emit(result, args.json)
            return 1

        # Ambos temps prontos (quando aplicável): promover. Archive primeiro (proteção por reconciliação no rerun).
        try:
            if archive_tmp is not None and archive_target is not None:
                os.replace(archive_tmp, archive_target)
        except Exception as e:
            # limpa temps residuais (active tmp não promovido)
            for p in [archive_tmp, active_tmp]:
                try:
                    if p and p.exists():
                        p.unlink()
                except Exception:
                    pass
            issues.append({"code": "WRITE_ARCHIVE_ERROR", "msg": f"falha ao promover archive: {e}"})
            result["ok"] = False
            result["issues"] = issues
            _emit(result, args.json)
            return 1
        try:
            if to_archive or reconcile_only:
                os.replace(active_tmp, input_path)
        except Exception as e:
            # active tmp pode ter sobrado se replace falhou
            try:
                if active_tmp.exists():
                    active_tmp.unlink()
            except Exception:
                pass
            issues.append({"code": "WRITE_ACTIVE_ERROR", "msg": f"falha ao promover active (archive já promovido; rerun reconcilia sem duplicar): {e}"})
            result["ok"] = False
            result["issues"] = issues
            _emit(result, args.json)
            return 1

        # mover planos somente após JSONs promovidos
        for mp in moved_plans:
            src = repo_root / mp["from"]
            dest = repo_root / mp["to"]
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                if src.exists():
                    os.replace(src, dest)
                elif not dest.exists():
                    issues.append({"code": "PLAN_MOVE_ERROR", "msg": f"plano ausente no source e no destino: {mp['from']} -> {mp['to']}", "task_id": mp.get("task_id")})
                    result["ok"] = False
            except Exception as e:
                issues.append({"code": "PLAN_MOVE_ERROR", "msg": f"falha ao mover plano {mp['from']} -> {mp['to']}: {e}", "task_id": mp.get("task_id")})
                result["ok"] = False

        # Aplica reconciliação de planos órfãos (sem reescrever archives)
        for mp in orphan_plan_moves:
            src = repo_root / mp["from"]
            dest = repo_root / mp["to"]
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                if src.exists():
                    os.replace(src, dest)
            except Exception as e:
                issues.append({"code": "PLAN_MOVE_ERROR", "msg": f"falha ao reconciliar plano órfão {mp['from']} -> {mp['to']}: {e}", "task_id": mp.get("task_id")})
                result["ok"] = False

        if orphan_plan_moves:
            result["moved_plans"] = moved_plans + orphan_plan_moves
        result["issues"] = issues
        result["archive_file"] = archive_file
        if not result["ok"]:
            _emit(result, args.json)
            return 1

    # dry-run: no writes
    _emit(result, args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
