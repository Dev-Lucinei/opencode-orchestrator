#!/usr/bin/env python3
"""functional-map-audit.py -- check externo do loop `mapeamento-funcionalidades`.

Read-only. Cruza `docs/FUNCTIONAL_MAP.md` contra o inventário canônico real do
repositório e calcula `open_gaps`:

    open_gaps = itens_nao_mapeados      # item canônico ausente do mapa
              + itens_nao_verificados   # linha com status nao-verificado/nao-mapeado
              + evidencias_invalidas   # linha verificado/lacuna-runtime sem evidência válida

Códigos de saída: 0 se open_gaps == 0; 2 se open_gaps > 0; 1 em erro de execução.
Erro nunca é sucesso.
"""

import argparse
import datetime as _dt
import json
import os
import re
import sys

ALLOWED_STATUS = {"verificado", "lacuna-runtime", "nao-verificado", "nao-mapeado"}
GAP_STATUS = {"nao-verificado", "nao-mapeado"}
RUNTIME_CATEGORIES = {"tools", "subagentes"}
FSM_STATES = ["F_IN", "F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"]
GUARDS = ["G-H%d" % i for i in range(1, 11)]
ROOT_DOC_DENYLIST = {"README.md", "CONTRIBUTING.md", "CHANGELOG.md", "AGENTS.md"}
ROW_RE = re.compile(r"^\|\s*(FM-[^|]+)\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]+)\|")
FILE_EVIDENCE_RE = re.compile(r"^file:([^\s#]+?)(?::\d+|#L?\d+)?(?:\s+.*)?$")


def _strip(cell):
    return cell.strip().strip("`").strip()


def _canonical(root):
    """Inventário canônico derivado do filesystem: [(categoria, item)]."""
    items = []

    scripts_dir = os.path.join(root, "scripts")
    if os.path.isdir(scripts_dir):
        for name in sorted(os.listdir(scripts_dir)):
            if name.endswith(".py") and os.path.isfile(os.path.join(scripts_dir, name)):
                items.append(("validadores", name))

    skills_dir = os.path.join(root, "skills")
    if os.path.isdir(skills_dir):
        for name in sorted(os.listdir(skills_dir)):
            if os.path.isfile(os.path.join(skills_dir, name, "SKILL.md")):
                items.append(("skills", name))

    if os.path.isdir(root):
        for name in sorted(os.listdir(root)):
            if name.endswith(".md") and name not in ROOT_DOC_DENYLIST and os.path.isfile(os.path.join(root, name)):
                items.append(("subagentes", name))

    wf_dir = os.path.join(root, ".github", "workflows")
    if os.path.isdir(wf_dir):
        for name in sorted(os.listdir(wf_dir)):
            if name.endswith((".yml", ".yaml")):
                items.append(("workflows", name))

    for state in FSM_STATES:
        items.append(("fsm", state))
    for guard in GUARDS:
        items.append(("fsm", guard))

    makefile = os.path.join(root, "Makefile")
    if os.path.isfile(makefile):
        target_re = re.compile(r"^([A-Za-z0-9_.-]+):.*?##")
        with open(makefile, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                match = target_re.match(line)
                if match:
                    items.append(("comandos", match.group(1)))
    return items


def _parse_map(path):
    entries = []
    with open(path, encoding="utf-8") as fh:
        for number, line in enumerate(fh, 1):
            match = ROW_RE.match(line.strip())
            if not match:
                continue
            entry_id, category, item, evidence, status = (_strip(g) for g in match.groups())
            entries.append(
                {
                    "id": entry_id,
                    "categoria": category,
                    "item": item,
                    "evidencia": evidence,
                    "status": status,
                    "linha": number,
                }
            )
    return entries


def _cmd_evidence_ok(root, cmd):
    tokens = cmd.split()
    if not tokens:
        return False
    head = tokens[0]
    if head == "make":
        if len(tokens) < 2:
            return False
        makefile = os.path.join(root, "Makefile")
        if not os.path.isfile(makefile):
            return False
        targets = {cat_item for cat, cat_item in _canonical(root) if cat == "comandos"}
        return tokens[1] in targets
    if head in ("python3", "python"):
        if len(tokens) < 2:
            return False
        candidate = tokens[1]
        return os.path.exists(os.path.join(root, candidate)) or candidate.startswith("-m")
    if head in ("shellcheck", "pytest", "git", "bash", "grep", "test"):
        return True
    return False


def _evidence_ok(root, entry):
    evidence = entry["evidencia"]
    if entry["status"] == "lacuna-runtime" and entry["categoria"] not in RUNTIME_CATEGORIES:
        return False, "lacuna-runtime fora das categorias permitidas (%s)" % entry["categoria"]
    if evidence.startswith("file:"):
        match = FILE_EVIDENCE_RE.match(evidence)
        if not match:
            return False, "formato file: inválido"
        rel = match.group(1)
        candidate = rel if os.path.isabs(rel) else os.path.join(root, rel)
        if not os.path.exists(candidate):
            return False, "arquivo inexistente: %s" % rel
        return True, ""
    if evidence.startswith("cmd:"):
        cmd = evidence[len("cmd:"):].strip()
        if _cmd_evidence_ok(root, cmd):
            return True, ""
        return False, "comando não verificável: %s" % cmd
    return False, "evidência deve começar com file: ou cmd:"


def _arch_section4(text):
    """Extrai a seção §4 (## 4...) do ARCHITECTURE.md; fallback: texto inteiro."""
    start = re.search(r"^##\s+4\.", text, flags=re.MULTILINE)
    if not start:
        return text
    end = re.search(r"^##\s+5\.", text[start.end():], flags=re.MULTILINE)
    if end:
        return text[start.start(): start.end() + end.start()]
    return text[start.start():]


def _check_architecture_agent_mapping(root, canonical):
    """Detecta agentes canônicos da raiz não mapeados em docs/ARCHITECTURE.md §4.

    Usa o inventário canônico (categoria 'subagentes', mesma denylist de
    _canonical). Exceções explícitas de runtime (não são arquivos raiz):
    @explore e @general.
    """
    arch_path = os.path.join(root, "docs", "ARCHITECTURE.md")
    subagents = [(cat, item) for cat, item in canonical if cat == "subagentes"]
    if not os.path.isfile(arch_path):
        if subagents:
            return ["docs/ARCHITECTURE.md ausente (não foi possível checar mapeamento de subagentes da raiz)"], ""
        return [], ""

    with open(arch_path, encoding="utf-8", errors="replace") as fh:
        arch_text = fh.read()
    section = _arch_section4(arch_text)

    runtime_exceptions = {"@explore", "@general"}
    missing = []
    for category, item in subagents:
        stem = item[:-3] if item.endswith(".md") else item
        if stem in runtime_exceptions:
            continue
        # Presença robusta/simples por token/id (basename stem) na seção §4.
        if stem not in section:
            missing.append("%s (id=%s ausente em docs/ARCHITECTURE.md §4)" % (item, stem))
    return missing, ""


def audit(root):
    map_path = os.path.join(root, "docs", "FUNCTIONAL_MAP.md")
    if not os.path.isfile(map_path):
        raise FileNotFoundError("mapa ausente: docs/FUNCTIONAL_MAP.md")

    entries = _parse_map(map_path)
    canonical = _canonical(root)
    present = {(entry["categoria"], entry["item"]): entry for entry in entries}

    missing = []
    for category, item in canonical:
        entry = present.get((category, item))
        if entry is None:
            missing.append("%s:%s" % (category, item))
        elif entry["status"] != "verificado":
            missing.append("%s:%s (status %s; artefato do repo exige verificado)" % (category, item, entry["status"]))

    unverified = []
    invalid = []
    by_status = {}
    by_category = {}
    for entry in entries:
        by_status[entry["status"]] = by_status.get(entry["status"], 0) + 1
        by_category[entry["categoria"]] = by_category.get(entry["categoria"], 0) + 1
        if entry["status"] not in ALLOWED_STATUS:
            invalid.append("%s: status inválido %s" % (entry["id"], entry["status"]))
            continue
        if entry["status"] in GAP_STATUS:
            unverified.append("%s (%s)" % (entry["id"], entry["status"]))
            continue
        ok, reason = _evidence_ok(root, entry)
        if not ok:
            invalid.append("%s: %s" % (entry["id"], reason))

    # Canonical items with a wrong status are already in `missing`; avoid double
    # counting them in `unverified` by counting only non-canonical rows there.
    canonical_keys = set(canonical)
    unverified = [u for u in unverified if u.split(" ")[0] not in {e["id"] for e in entries if (e["categoria"], e["item"]) in canonical_keys}]

    architecture_missing, architecture_note = _check_architecture_agent_mapping(root, canonical)

    open_gaps = len(missing) + len(unverified) + len(invalid) + len(architecture_missing)
    return {
        "open_gaps": open_gaps,
        "entries": len(entries),
        "canonical_items": len(canonical),
        "by_status": dict(sorted(by_status.items())),
        "by_category": dict(sorted(by_category.items())),
        "missing_canonical": missing,
        "unverified_entries": unverified,
        "invalid_evidence": invalid,
        "architecture_missing_mapping": architecture_missing,
        "architecture_note": architecture_note,
        "checked_at": _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat(),
        "resumo": "open_gaps=%d (nao_mapeados=%d, nao_verificados=%d, evidencias_invalidas=%d, arquitetura_nao_mapeados=%d)"
        % (open_gaps, len(missing), len(unverified), len(invalid), len(architecture_missing)),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Audit read-only do mapeamento funcional (docs/FUNCTIONAL_MAP.md).",
    )
    parser.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        help="raiz do repositório (default: diretório pai de scripts/).")
    parser.add_argument("--json", action="store_true", help="saída JSON.")
    args = parser.parse_args(argv)

    try:
        report = audit(os.path.abspath(args.root))
    except Exception as exc:  # erro de execução nunca é sucesso
        print("functional-map-audit: erro: %s" % exc, file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("functional-map-audit: %s" % report["resumo"])
        if report["missing_canonical"]:
            print("nao mapeados:")
            for item in report["missing_canonical"]:
                print("  - %s" % item)
        if report["unverified_entries"]:
            print("nao verificados:")
            for item in report["unverified_entries"]:
                print("  - %s" % item)
        if report["invalid_evidence"]:
            print("evidencias invalidas:")
            for item in report["invalid_evidence"]:
                print("  - %s" % item)
        if report.get("architecture_missing_mapping"):
            print("arquitetura nao mapeados (docs/ARCHITECTURE.md §4):")
            for item in report["architecture_missing_mapping"]:
                print("  - %s" % item)
        if report.get("architecture_note"):
            print("nota arquitetura: %s" % report["architecture_note"])
    return 0 if report["open_gaps"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
