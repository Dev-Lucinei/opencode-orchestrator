#!/usr/bin/env python3
"""Validador estático de contratos de arquitetura do Orchestrator.

Verifica invariantes estruturados/âncoras estáveis acordados na Fase 4:
inventário de prompts raiz, roteamento de prompt-architect, nomenclatura
de destino vs autonomia, presença de SoTs/matrizes canônicas e referências
cruzadas mínimas. Sem dependências externas.

Saída: "Rxx arquivo:linha [SEVERIDADE] mensagem". Exit 0 sem ERRO, 1 com ERRO.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ERRO = "ERRO"
AVISO = "AVISO"
RULE = "R12"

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


@dataclass(frozen=True)
class Finding:
    rule: str
    arquivo: str
    linha: int
    severidade: str
    msg: str


def _read(root: Path, rel: str) -> str:
    p = root / rel
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def _has_heading(text: str, pattern: str) -> bool:
    return re.search(pattern, text, re.MULTILINE) is not None


def _findings_inventory(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    actual = {
        p.name
        for p in root.glob("*.md")
        if p.is_file() and p.name not in ROOT_DOCS_DENYLIST
    }
    expected = set(EXPECTED_PROMPTS)
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    if missing:
        findings.append(Finding(RULE, "README.md", 1, ERRO,
                                f"inventário raiz: prompts ausentes: {', '.join(missing)}"))
    if extra:
        findings.append(Finding(RULE, "README.md", 1, ERRO,
                                f"inventário raiz: prompts inesperados: {', '.join(extra)}"))
    expected_total = len(EXPECTED_PROMPTS)
    expected_subagents = expected_total - 1
    if len(actual) != expected_total:
        findings.append(Finding(RULE, "README.md", 1, ERRO,
                                f"inventário raiz: esperado {expected_total} prompts, encontrado {len(actual)}"))
    if "orchestrator-agent.md" not in actual:
        findings.append(Finding(RULE, "orchestrator-agent.md", 1, ERRO,
                                "inventário raiz: orchestrator-agent.md ausente"))
    subagents = actual - {"orchestrator-agent.md"}
    if "orchestrator-agent.md" in actual and len(subagents) != expected_subagents:
        findings.append(Finding(RULE, "README.md", 1, ERRO,
                                f"inventário raiz: esperado {expected_subagents} subagentes, encontrado {len(subagents)}"))
    for forbidden in sorted(FORBIDDEN_RUNTIME_PROMPTS):
        if (root / forbidden).exists():
            findings.append(Finding(RULE, forbidden, 1, ERRO,
                                    f"inventário raiz: {forbidden} não deve existir na raiz (destino runtime)"))
    return findings


def _findings_prompt_architect_routed(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    for rel in ROUTING_FILES:
        text = _read(root, rel)
        if not text:
            findings.append(Finding(RULE, rel, 1, ERRO,
                                    f"prompt-architect: arquivo ausente para verificação de roteamento: {rel}"))
            continue
        if "prompt-architect" not in text:
            findings.append(Finding(RULE, rel, 1, ERRO,
                                    "prompt-architect não encontrado; deve estar roteado/listado"))
    orch = _read(root, "orchestrator-agent.md")
    if orch and "prompt-architect" in orch:
        # Heurística estruturada: presente na seção de domínios/roteamento (§4) ou lista especialistas.
        sec4 = re.search(r"(?ms)^## 4\..*?(?=^## |\Z)", orch)
        sec4_text = sec4.group(0) if sec4 else ""
        in_specialists = "Especialistas de repositório" in orch and "prompt-architect" in orch
        in_sec4 = "prompt-architect" in sec4_text
        if not (in_sec4 or in_specialists):
            findings.append(Finding(RULE, "orchestrator-agent.md", 1, ERRO,
                                    "prompt-architect presente, mas não localizado em §4/domínios nem na lista de especialistas"))
    return findings


def _findings_naming(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    pat = re.compile(r"\bCategoria\s+[BC]\b")
    for rel in ROUTING_FILES:
        text = _read(root, rel)
        for i, line in enumerate(text.splitlines(), start=1):
            if pat.search(line):
                findings.append(Finding(RULE, rel, i, ERRO,
                                        "nomenclatura ambígua: use destino especialista/leitura pura/fallback geral; reserve Classe A/B/C para autonomia"))
    return findings


def _findings_canonical_anchors(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    fsm = _read(root, "references/fsm-orchestrator.md")
    deleg = _read(root, "references/delegacao-e-board.md")
    if not fsm:
        findings.append(Finding(RULE, "references/fsm-orchestrator.md", 1, ERRO,
                                "SoT canônico ausente: references/fsm-orchestrator.md"))
    else:
        checks = [
            (r"^## 0\. .*canonicidade", re.IGNORECASE, "âncora §0 (Canonicidade) ausente"),
            (r"^### 1\.1 .*Boot completo vs leve", 0, "âncora §1.1 (Boot completo vs leve/fast-path) ausente"),
            (r"^### 1\.2 .*Cadência de Execução por Unidade", 0, "âncora §1.2 (Cadência de Execução por Unidade) ausente"),
            (r"^### 3\.0 .*Distinção de conceitos operacionais \(D3/D4\)", 0, "âncora §3.0 (Distinção D3/D4) ausente"),
            (r"^### 3\.1 .*Tabela de contadores \(D4\)", 0, "âncora §3.1 (Contadores D4) ausente"),
            (r"^### 3\.2 .*Protocolo de Reparo Semântico e Rollback", 0, "âncora §3.2 (Reparo Semântico e Rollback) ausente"),
        ]
        for pat, flags, msg in checks:
            if not re.search(pat, fsm, re.MULTILINE | flags):
                findings.append(Finding(RULE, "references/fsm-orchestrator.md", 1, ERRO, msg))
        term_checks = [
            (r"retry_hipotese|hipótese", "termo crítico ausente em fsm-orchestrator.md: hipótese/retry_hipotese"),
            (r"diferenca_vs_anterior|diferença", "termo crítico ausente em fsm-orchestrator.md: diferença/diferenca_vs_anterior"),
            (r"\brollback\b", "termo crítico ausente em fsm-orchestrator.md: rollback"),
            (r"efeitos\s+(?:já\s+)?persistidos", "termo crítico ausente em fsm-orchestrator.md: efeitos persistidos"),
        ]
        for pat, msg in term_checks:
            if not re.search(pat, fsm, re.IGNORECASE):
                findings.append(Finding(RULE, "references/fsm-orchestrator.md", 1, ERRO, msg))
    if not deleg:
        findings.append(Finding(RULE, "references/delegacao-e-board.md", 1, ERRO,
                                "SoT canônico ausente: references/delegacao-e-board.md"))
    else:
        if not _has_heading(deleg, r"^## 4\. .*Lotes, Paralelismo e WIP \(D3"):
            findings.append(Finding(RULE, "references/delegacao-e-board.md", 1, ERRO,
                                    "âncora §4 D3 (Lotes, Paralelismo e WIP) ausente"))
    return findings


def _findings_cross_references(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    orch = _read(root, "orchestrator-agent.md")
    if orch:
        has_fsm_boot = bool(re.search(r"fsm-orchestrator\.md\D{0,80}§1\.1|§1\.1\D{0,80}fsm-orchestrator\.md|boot.*matrix.*fsm-orchestrator\.md|fsm-orchestrator\.md.*boot.*matrix", orch, re.IGNORECASE))
        if not has_fsm_boot:
            findings.append(Finding(RULE, "orchestrator-agent.md", 1, ERRO,
                                    "referência cruzada ausente: orchestrator-agent.md deve referenciar fsm-orchestrator.md §1.1/matriz de boot"))
        has_deleg_d3 = bool(re.search(r"delegacao-e-board\.md\D{0,40}§4|§4\D{0,40}delegacao-e-board\.md", orch))
        if not has_deleg_d3:
            findings.append(Finding(RULE, "orchestrator-agent.md", 1, ERRO,
                                    "referência cruzada ausente: orchestrator-agent.md deve referenciar delegacao-e-board.md §4"))
        has_fsm_cadence = bool(re.search(r"fsm-orchestrator\.md\D{0,40}§1\.2|§1\.2\D{0,40}fsm-orchestrator\.md", orch))
        if not has_fsm_cadence:
            findings.append(Finding(RULE, "orchestrator-agent.md", 1, ERRO,
                                    "referência cruzada ausente: orchestrator-agent.md deve referenciar fsm-orchestrator.md §1.2"))
        has_fsm_rollback = bool(re.search(r"fsm-orchestrator\.md\D{0,40}§3\.2|§3\.2\D{0,40}fsm-orchestrator\.md", orch))
        if not has_fsm_rollback:
            findings.append(Finding(RULE, "orchestrator-agent.md", 1, ERRO,
                                    "referência cruzada ausente: orchestrator-agent.md deve referenciar fsm-orchestrator.md §3.2"))
    else:
        findings.append(Finding(RULE, "orchestrator-agent.md", 1, ERRO,
                                "arquivo ausente para verificação de referências cruzadas"))

    impl = _read(root, "references/implementer-checklist.md")
    if not impl:
        findings.append(Finding(RULE, "references/implementer-checklist.md", 1, ERRO,
                                "arquivo ausente para verificação de referências cruzadas: references/implementer-checklist.md"))
    else:
        if "fsm-orchestrator.md" not in impl or "§1.2" not in impl or "Ler-Editar-Verificar" not in impl:
            findings.append(Finding(RULE, "references/implementer-checklist.md", 1, ERRO,
                                    "implementer-checklist.md deve referenciar cadência Ler-Editar-Verificar em fsm-orchestrator.md §1.2"))
        if not re.search(r"retry_hipotese|hipótese", impl, re.IGNORECASE) or not re.search(r"diferenca_vs_anterior|diferença", impl, re.IGNORECASE):
            findings.append(Finding(RULE, "references/implementer-checklist.md", 1, ERRO,
                                    "implementer-checklist.md deve exigir hipótese alterada e diferença vs. tentativa anterior em retries"))

    auto = _read(root, "references/autonomia-e-estados.md")
    resumo = _read(root, "references/contrato-resumo-subagentes.md")
    for rel, text, label in [
        ("references/autonomia-e-estados.md", auto, "autonomia-e-estados.md"),
        ("references/contrato-resumo-subagentes.md", resumo, "contrato-resumo-subagentes.md"),
    ]:
        if not text:
            findings.append(Finding(RULE, rel, 1, ERRO, f"arquivo ausente: {rel}"))
            continue
        if "fsm-orchestrator.md" not in text or "§3.1" not in text:
            findings.append(Finding(RULE, rel, 1, ERRO,
                                    f"{label} deve referenciar contadores D4 em fsm-orchestrator.md §3.1"))
        # Separação D4/R11 conforme aplicado: contrato-resumo explicita R11; autonomia referencia contadores D4/R7.
        has_sep = bool(re.search(r"R11|separad|redelegação|contadores?\s+D4|\bD4\b", text, re.IGNORECASE))
        if not has_sep:
            findings.append(Finding(RULE, rel, 1, ERRO,
                                    f"{label} deve referenciar contadores D4/R11 e explicitar separação conforme aplicado"))
    return findings


def collect_architecture_findings(root: Path) -> list[Finding]:
    root = root.resolve()
    findings: list[Finding] = []
    findings.extend(_findings_inventory(root))
    findings.extend(_findings_prompt_architect_routed(root))
    findings.extend(_findings_naming(root))
    findings.extend(_findings_canonical_anchors(root))
    findings.extend(_findings_cross_references(root))
    # Ordenação estável para saída determinística.
    return sorted(findings, key=lambda f: (f.rule, f.arquivo, f.linha, f.severidade, f.msg))


def format_finding(f: Finding) -> str:
    return f"{f.rule} {f.arquivo}:{f.linha} [{f.severidade}] {f.msg}"


def main() -> int:
    ap = argparse.ArgumentParser(description="Validador estático de contrato de arquitetura.")
    ap.add_argument("--root", type=Path, default=Path.cwd(), help="raiz do repo (default: cwd)")
    ap.add_argument("--verbose", action="store_true", help="imprime resumo")
    args = ap.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        print(f"ERRO   raiz inexistente: {root}", file=sys.stderr)
        return 1
    findings = collect_architecture_findings(root)
    for f in findings:
        print(format_finding(f))
    erros = sum(1 for f in findings if f.severidade == ERRO)
    avisos = sum(1 for f in findings if f.severidade == AVISO)
    if args.verbose:
        print(f"RESUMO erros={erros} avisos={avisos} regra={RULE} root={root}")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
