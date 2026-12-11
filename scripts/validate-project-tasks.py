#!/usr/bin/env python3
"""Validador REPORT-ONLY de project-tasks (project-tasks.v1).

Domínio: acompanhamento operacional curado (docs/status). Stdlib-only, Python 3.8+.
NÃO é gate normativo; não altera SoTs/contratos/FSM.

Uso:
  python3 scripts/validate-project-tasks.py --input docs/status/project-tasks.json [--json] [--strict-exit]

Exit: 0 por padrão (report-only, inclusive com issues); 1 com --strict-exit quando há issues;
2 uso/arquivo ilegível/parse.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "project-tasks.v1"
STATUS_ENUM = {"pendente", "em_andamento", "concluido", "bloqueado"}
REQUIRED_ROOT = ["schema_version", "project", "tasks"]
REQUIRED_TASK = [
    "id",
    "title",
    "status",
    "owner",
    "scope",
    "acceptance",
    "evidence",
    "blocked_by",
    "notes",
    "updated_at",
]
OPTIONAL_TASK = ["plan_ref"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _is_nonempty_str(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _is_str_list(v: Any) -> bool:
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_tasks(obj: Any, *, input_path: Path) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if not isinstance(obj, dict):
        return [{"code": "ROOT_TYPE", "msg": "documento deve ser objeto JSON"}]
    for k in REQUIRED_ROOT:
        if k not in obj:
            issues.append({"code": "MISSING_FIELD", "msg": f"campo obrigatório ausente no root: {k}"})
    if obj.get("schema_version") != SCHEMA_VERSION:
        issues.append({"code": "SCHEMA_VERSION", "msg": f"schema_version deve ser {SCHEMA_VERSION}"})
    if "project" in obj and not _is_nonempty_str(obj.get("project")):
        issues.append({"code": "FIELD_INVALID", "msg": "project deve ser string não vazia"})
    tasks = obj.get("tasks")
    if not isinstance(tasks, list):
        issues.append({"code": "TASKS_TYPE", "msg": "tasks deve ser array"})
        return issues
    seen: set[str] = set()
    for i, task in enumerate(tasks):
        loc = f"tasks[{i}]"
        if not isinstance(task, dict):
            issues.append({"code": "TASK_TYPE", "msg": f"{loc} deve ser objeto"})
            continue
        for k in REQUIRED_TASK:
            if k not in task:
                issues.append({"code": "MISSING_FIELD", "msg": f"{loc}.{k} ausente"})
        tid = task.get("id")
        if "id" in task:
            if not _is_nonempty_str(tid):
                issues.append({"code": "FIELD_INVALID", "msg": f"{loc}.id deve ser string não vazia"})
            elif tid in seen:
                issues.append({"code": "DUPLICATE_ID", "msg": f"id duplicado: {tid}"})
            else:
                seen.add(tid)
        # required string fields
        for k in ["title", "owner", "scope", "notes", "updated_at"]:
            if k in task and not isinstance(task.get(k), str):
                issues.append({"code": "FIELD_INVALID", "msg": f"{loc}.{k} deve ser string"})
        for k in ["title", "owner", "scope"]:
            if k in task and isinstance(task.get(k), str) and not task.get(k).strip():
                issues.append({"code": "FIELD_INVALID", "msg": f"{loc}.{k} deve ser string não vazia"})
        status = task.get("status")
        if "status" in task:
            if status not in STATUS_ENUM:
                issues.append({"code": "STATUS_INVALID", "msg": f"{loc}.status inválido: {status!r}"})
        # lists
        for k in ["acceptance", "evidence", "blocked_by"]:
            if k in task and not _is_str_list(task.get(k)):
                issues.append({"code": "FIELD_INVALID", "msg": f"{loc}.{k} deve ser lista de strings"})
        # blocked_by rule
        blocked_by = task.get("blocked_by")
        if status == "bloqueado":
            if not isinstance(blocked_by, list) or len([x for x in blocked_by if isinstance(x, str) and x.strip()]) == 0:
                issues.append({"code": "BLOCKED_BY_REQUIRED", "msg": f"{loc}.blocked_by deve ser não vazio quando status=bloqueado"})
        # updated_at
        updated_at = task.get("updated_at")
        if isinstance(updated_at, str):
            if not DATE_RE.match(updated_at):
                issues.append({"code": "DATE_INVALID", "msg": f"{loc}.updated_at deve ser YYYY-MM-DD"})
        # plan_ref (optional but accepted)
        if "plan_ref" in task:
            plan_ref = task.get("plan_ref")
            if plan_ref is None or plan_ref == "":
                pass
            elif not isinstance(plan_ref, str):
                issues.append({"code": "FIELD_INVALID", "msg": f"{loc}.plan_ref deve ser string, null ou vazio"})
            else:
                # when non-empty, must be relative path and exist
                if "\\" in plan_ref or plan_ref.startswith("/") or ".." in plan_ref.split("/"):
                    issues.append({"code": "PLAN_REF_PATH", "msg": f"{loc}.plan_ref deve ser path relativo portátil: {plan_ref}"})
                else:
                    # resolve relative to repo root (input_path parent of docs/status/.. heuristic) and also CWD
                    # prefer repo root inferred from input_path (two levels up from docs/status/project-tasks.json) when possible
                    candidates = []
                    # candidate relative to input file's parent -> repo root guess
                    # input is docs/status/project-tasks.json => repo root is parents[2]
                    try:
                        repo_guess = input_path.resolve().parents[2]
                        candidates.append(repo_guess / plan_ref)
                    except Exception:
                        pass
                    candidates.append(Path.cwd() / plan_ref)
                    exists = any(c.exists() for c in candidates)
                    if not exists:
                        issues.append({"code": "PLAN_REF_MISSING", "msg": f"{loc}.plan_ref aponta para path inexistente: {plan_ref}"})
        # unknown fields are tolerated (forward-compatible) but not required; no issue
    return issues


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="docs/status/project-tasks.json", help="Arquivo project-tasks JSON")
    ap.add_argument("--json", action="store_true", help="Saída JSON")
    ap.add_argument(
        "--strict-exit",
        action="store_true",
        help="Retorna exit 1 quando há issues (calibração local); default report-only mantém exit 0.",
    )
    args = ap.parse_args()

    path = Path(args.input)
    if not path.exists() or not path.is_file():
        msg = f"arquivo não encontrado/ilegível: {path}"
        if args.json:
            print(json.dumps({"ok": False, "error": msg, "exit_code": 2}, ensure_ascii=False))
        else:
            print(f"ERRO: {msg}", file=sys.stderr)
        return 2
    try:
        obj = _load_json(path)
    except Exception as e:
        msg = f"falha ao ler/parsear {path}: {e}"
        if args.json:
            print(json.dumps({"ok": False, "error": msg, "exit_code": 2}, ensure_ascii=False))
        else:
            print(f"ERRO: {msg}", file=sys.stderr)
        return 2

    issues = validate_tasks(obj, input_path=path)
    tasks = obj.get("tasks") if isinstance(obj, dict) and isinstance(obj.get("tasks"), list) else []
    report = {
        "kind": "project-tasks-validation-report",
        "schema_version": SCHEMA_VERSION,
        "report_only": True,
        "blocking": False,
        "input": str(path),
        "ok": len(issues) == 0,
        "tasks_total": len(tasks),
        "issues_count": len(issues),
        "issues": issues,
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        status = "OK" if report["ok"] else "ISSUES"
        print(f"[REPORT-ONLY] project-tasks {status}: tasks={report['tasks_total']} issues={report['issues_count']}")
        for it in issues:
            print(f"- {it['code']}: {it['msg']}")
        print("nota: exit 0 por padrão (report-only/fail-open); exit 2 apenas uso/arquivo ilegível/parse.")
    if args.strict_exit and len(issues) > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
