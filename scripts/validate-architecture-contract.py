#!/usr/bin/env python3
"""Validador estático de contratos de arquitetura do Orchestrator.

Verifica invariantes estruturados/âncoras estáveis acordados na Fase 4:
inventário de prompts raiz, roteamento de prompt-architect, nomenclatura
de destino vs autonomia, presença de SoTs/matrizes canônicas e referências
cruzadas mínimas. Sem dependências externas.

Manifesto declarativo: contracts/architecture-anchors.v1.json (fonte canônica
dos dados de âncoras/inventário/checks; o validador interpreta o manifesto).

Saída: "Rxx arquivo:linha [SEVERIDADE] mensagem". Exit 0 sem ERRO, 1 com ERRO.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ERRO = "ERRO"
AVISO = "AVISO"
RULE = "R12"
DEFAULT_MANIFEST_REL = "contracts/architecture-anchors.v1.json"

# Defaults preservados para compatibilidade de API (testes/importadores).
# A fonte declarativa canônica é o manifesto em contracts/architecture-anchors.v1.json.
ROOT_DOCS_DENYLIST = {"README.md", "CONTRIBUTING.md", "CHANGELOG.md", "AGENTS.md"}
EXPECTED_PROMPTS = {
    "arch-analyst.md",
    "arbiter.md",
    "code-implementer.md",
    "core-analyst.md",
    "data-analyst.md",
    "gerente-produto.md",
    "gerente-projeto.md",
    "governance-analyst.md",
    "orchestrator-agent.md",
    "planner.md",
    "prompt-architect.md",
    "quality-analyst.md",
    "quality-gate-scaffold.md",
    "session-commit.md",
    "skill-library-manager.md",
    "skillhub-invoker.md",
    "tech-lead.md",
}
FORBIDDEN_RUNTIME_PROMPTS = {"explore.md", "general.md"}
ROUTING_FILES = ("orchestrator-agent.md", "README.md", "docs/ARCHITECTURE.md")

_FLAG_MAP = {
    "IGNORECASE": re.IGNORECASE,
    "MULTILINE": re.MULTILINE,
    "DOTALL": re.DOTALL,
}


@dataclass(frozen=True)
class Finding:
    rule: str
    arquivo: str
    linha: int
    severidade: str
    msg: str


def _flags(flag_names: list[str] | None) -> int:
    flags = 0
    for name in flag_names or []:
        flags |= _FLAG_MAP.get(name, 0)
    return flags


def _read(root: Path, rel: str) -> str:
    p = root / rel
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def _has_heading(text: str, pattern: str, flags: int = re.MULTILINE) -> bool:
    return re.search(pattern, text, flags) is not None


def _manifest_candidates(root: Path) -> list[Path]:
    here = Path(__file__).resolve()
    return [
        root / DEFAULT_MANIFEST_REL,
        here.parents[1] / DEFAULT_MANIFEST_REL,
        here.with_name("architecture-anchors.v1.json"),
    ]


_MANIFEST_REQUIRED_TYPES: dict[str, tuple[type, ...] | str] = {
    "schema": str,
    "manifest_version": str,
    "rule": str,
    "root_docs_denylist": list,
    "expected_prompts": list,
    "forbidden_runtime_prompts": list,
    "routing_files": list,
    "inventory": dict,
    "prompt_architect_routing": dict,
    "naming": dict,
    "canonical_anchors": list,
    "cross_references": dict,
}

_MANIFEST_STRING_LIST_FIELDS = (
    "root_docs_denylist",
    "expected_prompts",
    "forbidden_runtime_prompts",
    "routing_files",
)


def validate_manifest_shape(manifest: Any) -> None:
    """Validação estrutural leve (stdlib-only) do manifesto R12.

    Levanta ValueError com mensagem identificável ("shape inválido") em caso de
    shape/tipo/campo inválido. Mantém forward compat via additionalProperties
    conceitual: campos extras não são rejeitados.
    """
    if not isinstance(manifest, dict):
        raise ValueError(
            f"shape inválido: manifesto deve ser object/dict, recebido {type(manifest).__name__}"
        )

    missing = [k for k in _MANIFEST_REQUIRED_TYPES if k not in manifest]
    if missing:
        raise ValueError(
            f"shape inválido: campos obrigatórios ausentes: {', '.join(sorted(missing))}"
        )

    for key, expected in _MANIFEST_REQUIRED_TYPES.items():
        val = manifest.get(key)
        if expected is str:
            if not isinstance(val, str):
                raise ValueError(
                    f"shape inválido: campo '{key}' deve ser string, recebido {type(val).__name__}"
                )
        elif expected is list:
            if not isinstance(val, list):
                raise ValueError(
                    f"shape inválido: campo '{key}' deve ser array/list, recebido {type(val).__name__}"
                )
        elif expected is dict:
            if not isinstance(val, dict):
                raise ValueError(
                    f"shape inválido: campo '{key}' deve ser object/dict, recebido {type(val).__name__}"
                )

    for key in _MANIFEST_STRING_LIST_FIELDS:
        val = manifest[key]
        bad = [i for i, item in enumerate(val) if not isinstance(item, str)]
        if bad:
            raise ValueError(
                f"shape inválido: campo '{key}' deve conter apenas strings (índices inválidos: {bad[:5]})"
            )

    if not manifest.get("expected_prompts"):
        raise ValueError("shape inválido: campo 'expected_prompts' deve ter minItems >= 1")

    for const_key, const_val in (("schema", "architecture-anchors"), ("rule", "R12")):
        if manifest.get(const_key) != const_val:
            raise ValueError(
                f"shape inválido: campo '{const_key}' deve ser {const_val!r}, recebido {manifest.get(const_key)!r}"
            )

    for i, anchor in enumerate(manifest.get("canonical_anchors", [])):
        if not isinstance(anchor, dict):
            raise ValueError(
                f"shape inválido: canonical_anchors[{i}] deve ser object/dict, recebido {type(anchor).__name__}"
            )


def load_manifest(root: Path, manifest_path: Path | None = None) -> dict[str, Any]:
    if manifest_path is not None:
        p = manifest_path if manifest_path.is_absolute() else (root / manifest_path)
        if not p.is_file():
            raise FileNotFoundError(
                f"manifesto de âncoras de arquitetura não encontrado: {p}"
            )
        manifest = json.loads(p.read_text(encoding="utf-8"))
        validate_manifest_shape(manifest)
        return manifest
    for cand in _manifest_candidates(root):
        if cand.is_file():
            manifest = json.loads(cand.read_text(encoding="utf-8"))
            validate_manifest_shape(manifest)
            return manifest
    raise FileNotFoundError(
        f"manifesto de âncoras de arquitetura não encontrado; esperado em {root / DEFAULT_MANIFEST_REL}"
    )


def _msg(template: str, **kwargs: Any) -> str:
    try:
        return template.format(**kwargs)
    except Exception:  # noqa: BLE001 - preserva robustez do validador
        return template


def _findings_inventory(root: Path, manifest: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    rule = manifest.get("rule", RULE)
    denylist = set(manifest.get("root_docs_denylist", sorted(ROOT_DOCS_DENYLIST)))
    expected_prompts = set(manifest.get("expected_prompts", sorted(EXPECTED_PROMPTS)))
    forbidden_runtime = manifest.get("forbidden_runtime_prompts", sorted(FORBIDDEN_RUNTIME_PROMPTS))
    inv = manifest.get("inventory", {})
    orch_file = inv.get("orchestrator_file", "orchestrator-agent.md")

    actual = {
        p.name
        for p in root.glob("*.md")
        if p.is_file() and p.name not in denylist
    }
    missing = sorted(expected_prompts - actual)
    extra = sorted(actual - expected_prompts)
    if missing:
        findings.append(Finding(rule, "README.md", 1, ERRO,
                                _msg(inv.get("missing_message_template", "inventário raiz: prompts ausentes: {items}"),
                                     items=", ".join(missing))))
    if extra:
        findings.append(Finding(rule, "README.md", 1, ERRO,
                                _msg(inv.get("extra_message_template", "inventário raiz: prompts inesperados: {items}"),
                                     items=", ".join(extra))))
    expected_total = len(expected_prompts)
    expected_subagents = expected_total - 1
    if len(actual) != expected_total:
        findings.append(Finding(rule, "README.md", 1, ERRO,
                                _msg(inv.get("count_mismatch_message_template",
                                             "inventário raiz: esperado {expected} prompts, encontrado {actual}"),
                                     expected=expected_total, actual=len(actual))))
    if orch_file not in actual:
        findings.append(Finding(rule, orch_file, 1, ERRO,
                                inv.get("orchestrator_missing_message", f"inventário raiz: {orch_file} ausente")))
    subagents = actual - {orch_file}
    if orch_file in actual and len(subagents) != expected_subagents:
        findings.append(Finding(rule, "README.md", 1, ERRO,
                                _msg(inv.get("subagent_count_message_template",
                                             "inventário raiz: esperado {expected} subagentes, encontrado {actual}"),
                                     expected=expected_subagents, actual=len(subagents))))
    for forbidden in sorted(forbidden_runtime):
        if (root / forbidden).exists():
            findings.append(Finding(rule, forbidden, 1, ERRO,
                                    _msg(inv.get("forbidden_message_template",
                                                 "inventário raiz: {forbidden} não deve existir na raiz (destino runtime)"),
                                         forbidden=forbidden)))
    return findings


def _findings_prompt_architect_routed(root: Path, manifest: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    rule = manifest.get("rule", RULE)
    cfg = manifest.get("prompt_architect_routing", {})
    token = cfg.get("token", "prompt-architect")
    routing_files = cfg.get("routing_files", list(ROUTING_FILES))
    file_missing_tpl = cfg.get("file_missing_message_template",
                               "prompt-architect: arquivo ausente para verificação de roteamento: {file}")
    not_found_tpl = cfg.get("not_found_message_template",
                            "prompt-architect não encontrado; deve estar roteado/listado")

    for rel in routing_files:
        text = _read(root, rel)
        if not text:
            findings.append(Finding(rule, rel, 1, ERRO, _msg(file_missing_tpl, file=rel)))
            continue
        if token not in text:
            findings.append(Finding(rule, rel, 1, ERRO, not_found_tpl))

    sec_cfg = cfg.get("orchestrator_section_check", {})
    orch_file = sec_cfg.get("file", "orchestrator-agent.md")
    orch = _read(root, orch_file)
    if orch and token in orch:
        section_pattern = sec_cfg.get("section_pattern", r"(?ms)^## 4\..*?(?=^## |\Z)")
        specialist_marker = sec_cfg.get("specialist_marker", "Especialistas de repositório")
        sec4 = re.search(section_pattern, orch)
        sec4_text = sec4.group(0) if sec4 else ""
        in_specialists = specialist_marker in orch and token in orch
        in_sec4 = token in sec4_text
        if not (in_sec4 or in_specialists):
            findings.append(Finding(rule, orch_file, 1, ERRO,
                                    sec_cfg.get("not_in_section_message",
                                                "prompt-architect presente, mas não localizado em §4/domínios nem na lista de especialistas")))
    return findings


def _findings_naming(root: Path, manifest: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    rule = manifest.get("rule", RULE)
    cfg = manifest.get("naming", {})
    pat = re.compile(cfg.get("forbidden_pattern", r"\bCategoria\s+[BC]\b"))
    files = cfg.get("files", list(ROUTING_FILES))
    msg = cfg.get("message",
                  "nomenclatura ambígua: use destino especialista/leitura pura/fallback geral; reserve Classe A/B/C para autonomia")
    for rel in files:
        text = _read(root, rel)
        for i, line in enumerate(text.splitlines(), start=1):
            if pat.search(line):
                findings.append(Finding(rule, rel, i, ERRO, msg))
    return findings


def _findings_canonical_anchors(root: Path, manifest: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    rule = manifest.get("rule", RULE)
    for anchor in manifest.get("canonical_anchors", []):
        rel = anchor["file"]
        text = _read(root, rel)
        if not text:
            findings.append(Finding(rule, rel, 1, ERRO,
                                    anchor.get("missing_file_message", f"SoT canônico ausente: {rel}")))
            continue
        for check in anchor.get("heading_checks", []):
            flags = _flags(check.get("flags"))
            if not re.search(check["pattern"], text, flags):
                findings.append(Finding(rule, rel, 1, ERRO, check["message"]))
        for check in anchor.get("term_checks", []):
            flags = _flags(check.get("flags"))
            if not re.search(check["pattern"], text, flags):
                findings.append(Finding(rule, rel, 1, ERRO, check["message"]))
    return findings


def _check_required_all(text: str, check: dict[str, Any], label: str) -> bool:
    kind = check.get("kind")
    if kind == "contains_all":
        tokens = check.get("tokens", [])
        return all(tok in text for tok in tokens)
    if kind == "regex_all":
        for spec in check.get("patterns", []):
            if not re.search(spec["pattern"], text, _flags(spec.get("flags"))):
                return False
        return True
    if kind == "regex_any":
        patterns = check.get("patterns", [])
        if not patterns:
            return True
        return any(re.search(spec["pattern"], text, _flags(spec.get("flags"))) for spec in patterns)
    return True


def _findings_cross_references(root: Path, manifest: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    rule = manifest.get("rule", RULE)
    cfg = manifest.get("cross_references", {})

    orch_file = cfg.get("orchestrator_file", "orchestrator-agent.md")
    orch = _read(root, orch_file)
    if orch:
        for check in cfg.get("orchestrator_checks", []):
            patterns = check.get("patterns", [])
            flags = _flags(check.get("flags"))
            ok = any(re.search(pat, orch, flags) for pat in patterns) if patterns else True
            if not ok:
                findings.append(Finding(rule, orch_file, 1, ERRO, check["message"]))
    else:
        findings.append(Finding(rule, orch_file, 1, ERRO,
                                cfg.get("orchestrator_missing_message",
                                        "arquivo ausente para verificação de referências cruzadas")))

    for fc in cfg.get("file_checks", []):
        rel = fc["file"]
        label = fc.get("label", rel)
        text = _read(root, rel)
        if not text:
            findings.append(Finding(rule, rel, 1, ERRO,
                                    _msg(fc.get("missing_file_message", f"arquivo ausente: {rel}"), label=label, file=rel)))
            continue
        for req in fc.get("required_all", []):
            if not _check_required_all(text, req, label):
                findings.append(Finding(rule, rel, 1, ERRO, _msg(req["message"], label=label, file=rel)))
    return findings


def collect_architecture_findings(
    root: Path,
    manifest_path: Path | None = None,
) -> list[Finding]:
    root = root.resolve()
    try:
        manifest = load_manifest(root, manifest_path=manifest_path)
    except Exception as exc:  # noqa: BLE001 - falha de manifesto deve ser reportada como ERRO R12
        return [Finding(RULE, DEFAULT_MANIFEST_REL, 1, ERRO,
                        f"falha ao carregar manifesto de arquitetura: {exc}")]

    findings: list[Finding] = []
    findings.extend(_findings_inventory(root, manifest))
    findings.extend(_findings_prompt_architect_routed(root, manifest))
    findings.extend(_findings_naming(root, manifest))
    findings.extend(_findings_canonical_anchors(root, manifest))
    findings.extend(_findings_cross_references(root, manifest))
    # Ordenação estável para saída determinística.
    return sorted(findings, key=lambda f: (f.rule, f.arquivo, f.linha, f.severidade, f.msg))


def format_finding(f: Finding) -> str:
    return f"{f.rule} {f.arquivo}:{f.linha} [{f.severidade}] {f.msg}"


def main() -> int:
    ap = argparse.ArgumentParser(description="Validador estático de contrato de arquitetura.")
    ap.add_argument("--root", type=Path, default=Path.cwd(), help="raiz do repo (default: cwd)")
    ap.add_argument("--verbose", action="store_true", help="imprime resumo")
    ap.add_argument("--manifest", type=Path, default=None,
                    help=f"caminho do manifesto (default: {DEFAULT_MANIFEST_REL} sob --root)")
    args = ap.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        print(f"ERRO   raiz inexistente: {root}", file=sys.stderr)
        return 1
    findings = collect_architecture_findings(root, manifest_path=args.manifest)
    for f in findings:
        print(format_finding(f))
    erros = sum(1 for f in findings if f.severidade == ERRO)
    avisos = sum(1 for f in findings if f.severidade == AVISO)
    if args.verbose:
        print(f"RESUMO erros={erros} avisos={avisos} regra={RULE} root={root}")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
