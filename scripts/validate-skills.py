#!/usr/bin/env python3
"""Validador estático de skills empacotadas (P1-B Skills gate).

Valida estrutura/frontmatter de skills/*/SKILL.md e mapeamento em
README.md, AGENTS.md, orchestrator-agent.md e skills/README.md.

Saída: "R13 arquivo:linha [SEVERIDADE] mensagem". Exit 0 sem ERRO, 1 com ERRO.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ERRO = "ERRO"
AVISO = "AVISO"
RULE = "R13"

REQUIRED_FRONTMATTER = ("name", "description")
MAPPING_TARGETS = ("README.md", "AGENTS.md", "orchestrator-agent.md", "skills/README.md")


@dataclass(frozen=True)
class Finding:
    rule: str
    arquivo: str
    linha: int
    severidade: str
    msg: str


def format_finding(f: Finding) -> str:
    return f"{f.rule} {f.arquivo}:{f.linha} [{f.severidade}] {f.msg}"


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _iter_skill_dirs(root: Path) -> list[Path]:
    skills_root = root / "skills"
    if not skills_root.is_dir():
        return []
    dirs = []
    for p in sorted(skills_root.iterdir()):
        if not p.is_dir():
            continue
        name = p.name
        if name.startswith(".") or name == "__pycache__":
            continue
        dirs.append(p)
    return dirs


def _parse_frontmatter(text: str) -> tuple[dict[str, object] | None, int, int]:
    """Retorna (data|None, start_line, end_line). Linhas 1-based."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, 1, 1
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return None, 1, len(lines)
    fm_lines = lines[1:end_idx]
    data = _parse_simple_yaml(fm_lines)
    return data, 1, end_idx + 1


def _parse_simple_yaml(lines: list[str]) -> dict[str, object]:
    """Parser YAML mínimo para frontmatter simples (chaves top-level)."""
    data: dict[str, object] = {}
    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        # top-level key
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key = m.group(1)
        rest = m.group(2)
        if rest in ("|", ">", "|-", ">-", "|+", ">+"):
            i += 1
            block: list[str] = []
            while i < len(lines):
                nxt = lines[i]
                if nxt.strip() == "":
                    block.append("")
                    i += 1
                    continue
                if re.match(r"^[A-Za-z0-9_-]+:\s*", nxt):
                    break
                if nxt.startswith(" ") or nxt.startswith("\t"):
                    block.append(nxt.strip())
                    i += 1
                    continue
                break
            # trim trailing empty
            while block and block[-1] == "":
                block.pop()
            data[key] = "\n".join(block).strip()
            continue
        if rest == "":
            # could be list or empty
            i += 1
            items: list[str] = []
            saw_item = False
            while i < len(lines):
                nxt = lines[i]
                if nxt.strip() == "":
                    i += 1
                    continue
                if re.match(r"^[A-Za-z0-9_-]+:\s*", nxt):
                    break
                lm = re.match(r"^\s*-\s+(.*)$", nxt)
                if lm:
                    saw_item = True
                    items.append(lm.group(1).strip().strip('"').strip("'"))
                    i += 1
                    continue
                if nxt.startswith(" ") or nxt.startswith("\t"):
                    # continuation/multiline plain scalar; treat as string content
                    if not saw_item:
                        items.append(nxt.strip())
                    i += 1
                    continue
                break
            if saw_item:
                data[key] = items
            else:
                data[key] = "\n".join(items).strip()
            continue
        # plain scalar
        val = rest.strip()
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        data[key] = val
        i += 1
    return data


def _is_nonempty(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return len(value) > 0
    return True


def _frontmatter_field_line(text: str, field: str) -> int:
    lines = text.splitlines()
    for i, line in enumerate(lines, start=1):
        if re.match(rf"^{re.escape(field)}\s*:", line):
            return i
    return 1


def collect_skill_findings(root: Path) -> list[Finding]:
    root = root.resolve()
    findings: list[Finding] = []
    skill_dirs = _iter_skill_dirs(root)

    # Skills existentes sem SKILL.md
    skills_root = root / "skills"
    if skills_root.is_dir():
        for p in sorted(skills_root.iterdir()):
            if not p.is_dir() or p.name.startswith(".") or p.name == "__pycache__":
                continue
            if not (p / "SKILL.md").is_file():
                rel = f"skills/{p.name}/SKILL.md"
                findings.append(Finding(RULE, rel, 1, ERRO,
                                        f"SKILL.md ausente no diretório de skill: skills/{p.name}/"))

    packaged: list[tuple[str, Path]] = []  # (skill_name, skill_md_path)
    for d in skill_dirs:
        skill_md = d / "SKILL.md"
        rel = f"skills/{d.name}/SKILL.md"
        if not skill_md.is_file():
            continue
        packaged.append((d.name, skill_md))
        text = _read_text(skill_md)
        fm, fm_start, fm_end = _parse_frontmatter(text)
        if fm is None:
            findings.append(Finding(RULE, rel, 1, ERRO,
                                    "frontmatter YAML ausente ou inválido (esperado bloco delimitado por ---)"))
            continue

        # required fields
        for field in REQUIRED_FRONTMATTER:
            if field not in fm or not _is_nonempty(fm.get(field)):
                line = _frontmatter_field_line(text, field) if field in fm else 1
                findings.append(Finding(RULE, rel, line, ERRO,
                                        f"campo obrigatório ausente ou vazio no frontmatter: {field}"))

        # name matches dir
        name_val = fm.get("name")
        if isinstance(name_val, str) and name_val.strip():
            if name_val.strip() != d.name:
                line = _frontmatter_field_line(text, "name")
                findings.append(Finding(RULE, rel, line, ERRO,
                                        f"name no frontmatter ('{name_val.strip()}') diverge do diretório ('{d.name}')"))

        # type
        if "type" not in fm:
            findings.append(Finding(RULE, rel, 1, AVISO,
                                    "campo 'type' ausente no frontmatter (recomendado: skill)"))
        else:
            type_val = fm.get("type")
            if isinstance(type_val, str) and type_val.strip() != "skill":
                line = _frontmatter_field_line(text, "type")
                findings.append(Finding(RULE, rel, line, ERRO,
                                        f"campo 'type' deve ser 'skill' quando presente (encontrado: '{type_val.strip()}')"))
            elif not isinstance(type_val, str):
                line = _frontmatter_field_line(text, "type")
                findings.append(Finding(RULE, rel, line, ERRO,
                                        "campo 'type' deve ser string 'skill' quando presente"))

        # version/tags warnings
        if "version" not in fm or not _is_nonempty(fm.get("version")):
            findings.append(Finding(RULE, rel, 1, AVISO,
                                    "campo 'version' ausente ou vazio no frontmatter (recomendado)"))
        if "tags" not in fm or not _is_nonempty(fm.get("tags")):
            findings.append(Finding(RULE, rel, 1, AVISO,
                                    "campo 'tags' ausente ou vazio no frontmatter (recomendado)"))

    # mapping checks
    target_texts: dict[str, str] = {}
    for target in MAPPING_TARGETS:
        p = root / target
        if p.is_file():
            target_texts[target] = _read_text(p)
        else:
            target_texts[target] = ""

    for skill_name, skill_md in packaged:
        for target in MAPPING_TARGETS:
            text = target_texts.get(target, "")
            if not text:
                # missing target file itself is a mapping error
                findings.append(Finding(RULE, target, 1, ERRO,
                                        f"arquivo de mapeamento ausente; skill '{skill_name}' não pode ser verificada"))
                continue
            # robust simple name match
            if skill_name not in text:
                findings.append(Finding(RULE, target, 1, ERRO,
                                        f"skill '{skill_name}' não mapeada em {target}"))

    return sorted(findings, key=lambda f: (f.rule, f.arquivo, f.linha, f.severidade, f.msg))


def main() -> int:
    ap = argparse.ArgumentParser(description="Validador estático de skills empacotadas.")
    ap.add_argument("--root", type=Path, default=Path.cwd(), help="raiz do repo (default: cwd)")
    ap.add_argument("--verbose", action="store_true", help="imprime resumo")
    args = ap.parse_args()

    root = args.root.resolve()
    if not root.is_dir():
        print(f"ERRO   raiz inexistente: {root}", file=sys.stderr)
        return 1

    findings = collect_skill_findings(root)
    for f in findings:
        print(format_finding(f))

    erros = sum(1 for f in findings if f.severidade == ERRO)
    avisos = sum(1 for f in findings if f.severidade == AVISO)
    if args.verbose:
        packaged = [p.name for p in _iter_skill_dirs(root) if (p / "SKILL.md").is_file()]
        print(f"RESUMO skills={len(packaged)} erros={erros} avisos={avisos}")
    return 1 if erros else 0


if __name__ == "__main__":
    raise SystemExit(main())
