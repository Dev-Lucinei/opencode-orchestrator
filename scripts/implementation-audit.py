#!/usr/bin/env python3
"""implementation-audit.py -- check externo do loop `mapeamento-implementacao-real`.

Read-only. Cruza `docs/FUNCTIONAL_MAP.md` (universo canônico de itens) contra
`docs/IMPLEMENTATION_MAP.md` (nível de implementação por item) e calcula
`open_gaps`:

    open_gaps = itens_nao_classificados   # ausente do mapa ou status fora do enum
              + evidencias_invalidas      # path/linha inexistente, símbolo ausente, campo obrigatório faltando
              + conflitos_nao_resolvidos   # revisor_status=contestado sem decisão registrada

Cada parcela é contada por item. Códigos de saída: 0 se open_gaps == 0;
2 se open_gaps > 0; 3 em erro de dependência/execução (nunca 0).
Erro nunca é sucesso.
"""

import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import sys

# --- Enum de status (rubrica congelada v1) ---------------------------------
VALID_STATUS = {
    "implementado_exercitado",
    "implementado_nao_exercitado",
    "parcial",
    "documentado_sem_codigo",
    "runtime_only",
    "nao_implementado",
}
GAP_STATUS = {"nao_classificado"}
RUNTIME_CATEGORIES = {"tools", "subagentes"}
REVISOR_STATUS = {"confirmado", "contestado", "-"}

# --- Formatos --------------------------------------------------------------
FM_ROW_RE = re.compile(r"^\|\s*(FM-[^|]+)\|\s*([^|]+)\|\s*([^|]+)\|")
EVIDENCE_RE = re.compile(r"^(?P<path>.+?)#L(?P<line>\d+)(?:@(?P<sym>.+))?$")
COLUMNS = [
    "id",
    "categoria",
    "item",
    "status",
    "evidencia",
    "call",
    "test",
    "ausencia",
    "revisor",
    "revisor_status",
    "decisao",
]


class DependencyError(Exception):
    """Falha de pré-condição (check externo dependente indisponível)."""


def _strip(cell):
    return cell.strip().strip("`").strip()


def _now():
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


# --- Leitura do universo canônico ------------------------------------------
def _functional_items(root):
    path = os.path.join(root, "docs", "FUNCTIONAL_MAP.md")
    if not os.path.isfile(path):
        raise DependencyError("mapa funcional ausente: docs/FUNCTIONAL_MAP.md")
    items = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            match = FM_ROW_RE.match(line.strip())
            if not match:
                continue
            entry_id = _strip(match.group(1))
            if not entry_id.startswith("FM-"):
                continue
            items.append((entry_id, _strip(match.group(2)), _strip(match.group(3))))
    return items


def _run_precondition(root):
    script = os.path.join(root, "scripts", "functional-map-audit.py")
    if not os.path.isfile(script):
        raise DependencyError("dependência ausente: scripts/functional-map-audit.py")
    try:
        proc = subprocess.run(
            [sys.executable, script, "--root", root, "--json"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DependencyError("falha ao executar functional-map-audit: %s" % exc)
    if proc.returncode != 0:
        raise DependencyError(
            "functional-map-audit exit=%d (pré-condição não atendida)" % proc.returncode
        )


# --- Leitura do mapa de implementação --------------------------------------
def _parse_impl(path):
    """Retorna (rows, total). rows: id -> {cells|None, duplicate|None}."""
    rows = {}
    total = 0
    if not os.path.isfile(path):
        return rows, total
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped.startswith("|"):
                continue
            raw = [c.strip() for c in stripped.strip("|").split("|")]
            if not raw or not raw[0].startswith("FM-"):
                continue
            entry_id = _strip(raw[0])
            total += 1
            if entry_id in rows:
                rows[entry_id]["duplicate"] = True
                continue
            if len(raw) != len(COLUMNS):
                rows[entry_id] = {"cells": None, "duplicate": False,
                                  "error": "colunas=%d (esperado %d)" % (len(raw), len(COLUMNS))}
                continue
            cells = {name: (val if val else "-") for name, val in zip(COLUMNS, raw)}
            rows[entry_id] = {"cells": cells, "duplicate": False}
    return rows, total


# --- Validação de evidência ------------------------------------------------
def _count_lines(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if not data:
        return 0
    return data.count(b"\n") + (0 if data.endswith(b"\n") else 1)


def _evidence_path(cell):
    match = EVIDENCE_RE.match(cell)
    return match.group("path") if match else None


def _under_tests(cell):
    rel = _evidence_path(cell)
    if not rel:
        return False
    parts = rel.replace(os.sep, "/").split("/")
    return bool(parts) and parts[0] == "tests"


def _validate_evidence(root, cell, label):
    match = EVIDENCE_RE.match(cell)
    if not match:
        return "%s: formato inválido '%s' (esperado path#Lnn[@simbolo])" % (label, cell)
    rel = match.group("path")
    candidate = rel if os.path.isabs(rel) else os.path.join(root, rel)
    if not os.path.isfile(candidate):
        return "%s: arquivo inexistente %s" % (label, rel)
    line = int(match.group("line"))
    total = _count_lines(candidate)
    if line < 1 or line > total:
        return "%s: #L%d fora do arquivo %s (%d linhas)" % (label, line, rel, total)
    symbol = match.group("sym")
    if symbol:
        with open(candidate, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        if symbol not in text:
            return "%s: símbolo '%s' ausente em %s" % (label, symbol, rel)
    return None


def _ausencia_ok(value):
    return value != "-" and (value.startswith("grep") or value.startswith("rg"))


def _entry_problems(root, categoria, cells):
    status = cells["status"]
    if status not in VALID_STATUS:
        return ["status inválido: %s" % status]
    if status in GAP_STATUS:
        return []  # contabilizado como não classificado

    problems = []
    for label in ("evidencia", "call", "test"):
        if cells[label] != "-":
            msg = _validate_evidence(root, cells[label], label)
            if msg:
                problems.append(msg)
    if cells["revisor_status"] not in REVISOR_STATUS:
        problems.append("revisor_status inválido: %s" % cells["revisor_status"])

    revisor = cells["revisor"]
    if status == "implementado_exercitado":
        if cells["evidencia"] == "-":
            problems.append("implementado_exercitado exige evidencia")
        if cells["call"] == "-":
            problems.append("implementado_exercitado exige call")
        elif _under_tests(cells["call"]):
            problems.append("call não pode estar sob tests/")
        if cells["test"] == "-":
            problems.append("implementado_exercitado exige test")
        elif not _under_tests(cells["test"]):
            problems.append("test deve estar sob tests/")
        if revisor == "-":
            problems.append("implementado_exercitado exige revisor")
    elif status == "implementado_nao_exercitado":
        if cells["evidencia"] == "-":
            problems.append("implementado_nao_exercitado exige evidencia")
        if not _ausencia_ok(cells["ausencia"]):
            problems.append("implementado_nao_exercitado exige ausencia (grep/rg)")
        if revisor == "-":
            problems.append("implementado_nao_exercitado exige revisor")
    elif status == "parcial":
        if cells["evidencia"] == "-":
            problems.append("parcial exige evidencia")
        if revisor == "-":
            problems.append("parcial exige revisor")
    elif status in ("documentado_sem_codigo", "nao_implementado"):
        if not _ausencia_ok(cells["ausencia"]):
            problems.append("%s exige ausencia (grep/rg)" % status)
        if revisor == "-":
            problems.append("%s exige revisor" % status)
    elif status == "runtime_only":
        if categoria not in RUNTIME_CATEGORIES:
            problems.append("runtime_only fora das categorias permitidas (%s)" % categoria)
        if cells["evidencia"] == "-":
            problems.append("runtime_only exige evidencia (doc da fronteira)")
        if revisor == "-":
            problems.append("runtime_only exige revisor")
    return problems


# --- Audit ----------------------------------------------------------------
def audit(root, map_path):
    functional = _functional_items(root)
    _run_precondition(root)
    rows, total = _parse_impl(map_path)

    missing = []
    unclassified = []
    invalid = []
    conflicts = []
    by_status = {}

    for entry_id, categoria, _item in functional:
        entry = rows.get(entry_id)
        if entry is None:
            missing.append(entry_id)
            continue
        if entry.get("duplicate"):
            invalid.append("%s: id duplicado no mapa" % entry_id)
            continue
        cells = entry.get("cells")
        if cells is None:
            invalid.append("%s: %s" % (entry_id, entry.get("error", "linha inválida")))
            continue

        status = cells["status"]
        by_status[status] = by_status.get(status, 0) + 1
        if status not in VALID_STATUS or status in GAP_STATUS:
            unclassified.append("%s (%s)" % (entry_id, status))
            continue

        problems = _entry_problems(root, categoria, cells)
        if problems:
            invalid.append("%s: %s" % (entry_id, "; ".join(problems)))
        if cells["revisor_status"] == "contestado" and cells["decisao"] == "-":
            conflicts.append("%s: contestado sem decisao" % entry_id)

    nao_classificados = len(missing) + len(unclassified)
    open_gaps = nao_classificados + len(invalid) + len(conflicts)
    return {
        "open_gaps": open_gaps,
        "entries": total,
        "canonical_items": len(functional),
        "by_status": dict(sorted(by_status.items())),
        "missing_items": missing,
        "unclassified_items": unclassified,
        "invalid_evidence": invalid,
        "unresolved_conflicts": conflicts,
        "checked_at": _now(),
        "resumo": "open_gaps=%d (nao_classificados=%d, evidencias_invalidas=%d, conflitos_nao_resolvidos=%d)"
        % (open_gaps, nao_classificados, len(invalid), len(conflicts)),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Audit read-only do mapeamento de implementação (docs/IMPLEMENTATION_MAP.md).",
    )
    parser.add_argument("--root", default=os.getcwd(), help="raiz do repositório (default: cwd).")
    parser.add_argument("--map", default=None,
                        help="caminho do mapa (default: <root>/docs/IMPLEMENTATION_MAP.md).")
    parser.add_argument("--json", action="store_true", help="saída JSON.")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.root)
    map_path = os.path.abspath(args.map) if args.map else os.path.join(root, "docs", "IMPLEMENTATION_MAP.md")

    try:
        report = audit(root, map_path)
    except DependencyError as exc:
        print("implementation-audit: dependencia: %s" % exc, file=sys.stderr)
        return 3
    except Exception as exc:  # erro de execução nunca é sucesso
        print("implementation-audit: erro: %s" % exc, file=sys.stderr)
        return 3

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("implementation-audit: %s" % report["resumo"])
        for label, key in (
            ("ausentes", "missing_items"),
            ("nao classificados", "unclassified_items"),
            ("evidencias invalidas", "invalid_evidence"),
            ("conflitos nao resolvidos", "unresolved_conflicts"),
        ):
            if report[key]:
                print("%s:" % label)
                for item in report[key]:
                    print("  - %s" % item)
    return 0 if report["open_gaps"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
