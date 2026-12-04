#!/usr/bin/env python3
"""Validador anti-drift matriz §5.3 vs Makefile/CI/pre-commit (B1, report-only/local).

Fonte de verdade: tabela "Matriz canônica de gates P0 (W5-min)" em
docs/ARCHITECTURE.md §5.3. Compara comandos/gates canônicos com artefatos
reais: Makefile, .github/workflows/ci.yml, scripts/githooks/pre-commit.

Tolerante a formatação markdown, determinístico. Sem dependências externas.
Saída: "DRIFT arquivo:linha [SEVERIDADE] mensagem". Exit 0 consistente, 1 com drift.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ERRO = "ERRO"
AVISO = "AVISO"
RULE = "GATES-MATRIX"
SECTION_RE = re.compile(r"^###\s+5\.3\b.*$", re.M)
NEXT_H2_RE = re.compile(r"^##\s+", re.M)


@dataclass(frozen=True)
class Finding:
    arquivo: str
    linha: int
    severidade: str
    msg: str

    def format(self) -> str:
        return f"{RULE} {self.arquivo}:{self.linha} [{self.severidade}] {self.msg}"


def _read(root: Path, rel: str) -> str:
    p = root / rel
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def _line_of(text: str, needle: str, start: int = 0) -> int:
    idx = text.find(needle, start)
    if idx < 0:
        return 1
    return text.count("\n", 0, idx) + 1


def _line_of_re(text: str, pattern: str, flags: int = 0) -> int:
    m = re.search(pattern, text, flags)
    if not m:
        return 1
    return text.count("\n", 0, m.start()) + 1


def extract_section_53(arch_text: str) -> str:
    m = SECTION_RE.search(arch_text)
    if not m:
        return ""
    rest = arch_text[m.end() :]
    n = NEXT_H2_RE.search(rest)
    return rest[: n.start()] if n else rest


def _split_md_row(line: str) -> list[str]:
    """Split a markdown table row by '|' while respecting backticks and escaped pipes."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    cells: list[str] = []
    cur: list[str] = []
    in_backtick = False
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if ch == "`":
            in_backtick = not in_backtick
            cur.append(ch)
            i += 1
            continue
        if ch == "|" and not in_backtick:
            cells.append("".join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    cells.append("".join(cur).strip())
    return cells


def parse_markdown_table(section: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    headers: list[str] | None = None
    for raw in section.splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            if headers and rows:
                # allow blank lines inside? stop only when we've seen table and hit non-table content after rows
                continue
            continue
        cells = _split_md_row(line)
        if not cells:
            continue
        if headers is None:
            headers = [h.strip().lower() for h in cells]
            continue
        # separator row
        if all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells if c):
            continue
        if len(cells) < len(headers):
            cells = cells + [""] * (len(headers) - len(cells))
        row = {headers[i]: cells[i] for i in range(len(headers))}
        rows.append(row)
    return rows


def find_row(rows: list[dict[str, str]], gate_key: str) -> dict[str, str] | None:
    gk = gate_key.lower()
    for r in rows:
        gate = r.get("gate", "").lower()
        if gk in gate:
            return r
    return None


def has_all(text: str, tokens: list[str]) -> bool:
    return all(t in text for t in tokens)


def check_contains(
    findings: list[Finding],
    *,
    rel: str,
    text: str,
    tokens: list[str],
    label: str,
    severity: str = ERRO,
) -> None:
    missing = [t for t in tokens if t not in text]
    if missing:
        findings.append(
            Finding(
                rel,
                1,
                severity,
                f"{label}: esperado(s) ausente(s) em {rel}: {missing!r}",
            )
        )


def check_not_contains(
    findings: list[Finding],
    *,
    rel: str,
    text: str,
    tokens: list[str],
    label: str,
    severity: str = ERRO,
) -> None:
    present = [t for t in tokens if t in text]
    if present:
        line = min(_line_of(text, t) for t in present)
        findings.append(
            Finding(
                rel,
                line,
                severity,
                f"{label}: token(s) inesperado(s) presente(s): {present!r}",
            )
        )


def collect_findings(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    arch_rel = "docs/ARCHITECTURE.md"
    arch = _read(root, arch_rel)
    if not arch:
        return [Finding(arch_rel, 1, ERRO, "arquivo ausente ou vazio; não é possível extrair matriz §5.3")]

    section = extract_section_53(arch)
    if not section:
        return [Finding(arch_rel, 1, ERRO, "seção §5.3 não encontrada na matriz canônica")]

    rows = parse_markdown_table(section)
    if not rows:
        return [Finding(arch_rel, _line_of(arch, "5.3"), ERRO, "tabela da matriz §5.3 não encontrada ou vazia")]

    make_rel = "Makefile"
    ci_rel = ".github/workflows/ci.yml"
    pre_rel = "scripts/githooks/pre-commit"
    make = _read(root, make_rel)
    ci = _read(root, ci_rel)
    pre = _read(root, pre_rel)
    for rel, text in ((make_rel, make), (ci_rel, ci), (pre_rel, pre)):
        if not text:
            findings.append(Finding(rel, 1, ERRO, f"arquivo ausente ou vazio: {rel}"))

    # Map required gates
    required = {
        "lint prompts": "lint_prompts",
        "shellcheck": "shellcheck",
        "validate-architecture-contract": "validate-architecture-contract",
        "validate-skills": "validate-skills",
        "validate-sot-manifest": "validate-sot-manifest",
        "pytest": "pytest",
        "secret-scan": "gitleaks",
        "validate-contract-schemas.py": "validate-contracts-schema",
        "validate-subagent-summary.py": "validate-contracts-summary",
    }
    found_keys: set[str] = set()
    for r in rows:
        gate = r.get("gate", "").lower()
        for key, canon in required.items():
            if key in gate:
                found_keys.add(canon)

    missing_gates = set(required.values()) - found_keys
    for canon in sorted(missing_gates):
        findings.append(Finding(arch_rel, _line_of(arch, "5.3"), ERRO, f"gate obrigatório ausente na matriz §5.3: {canon}"))

    # Helper: get row by canonical id
    def row_for(canon: str) -> dict[str, str] | None:
        for key, c in required.items():
            if c == canon:
                return find_row(rows, key)
        return None

    # 1) lint_prompts + skip flags
    lint = row_for("lint_prompts")
    if lint:
        cmd = lint.get("comando canônico", "")
        for tok in ["scripts/lint_prompts.py", "--root .", "--verbose"]:
            if tok not in cmd:
                findings.append(Finding(arch_rel, _line_of(arch, "lint prompts"), ERRO, f"matriz lint_prompts: comando canônico sem token esperado {tok!r}"))
        for tok in ["--portable", "--skip-r12", "--skip-r13", "--skip-sot"]:
            if tok not in cmd:
                findings.append(Finding(arch_rel, _line_of(arch, "lint prompts"), ERRO, f"matriz lint_prompts: comando canônico sem flag esperada {tok!r}"))
        check_contains(findings, rel=make_rel, text=make, tokens=["scripts/lint_prompts.py", "--root .", "--verbose"], label="Makefile lint_prompts")
        check_contains(findings, rel=ci_rel, text=ci, tokens=["scripts/lint_prompts.py", "--root .", "--verbose", "--portable", "--skip-r12", "--skip-r13", "--skip-sot"], label="CI lint_prompts")
        check_contains(findings, rel=pre_rel, text=pre, tokens=["scripts/lint_prompts.py", "--skip-r12", "--skip-r13", "--skip-sot"], label="pre-commit lint_prompts")

    # 2) shellcheck escopo
    sc = row_for("shellcheck")
    scope = "install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh"
    if sc:
        if scope not in sc.get("comando canônico", ""):
            findings.append(Finding(arch_rel, _line_of(arch, "shellcheck (escopo canônico A-009)"), ERRO, "matriz shellcheck: escopo canônico ausente no comando"))
        check_contains(findings, rel=make_rel, text=make, tokens=[scope, "shellcheck -x"], label="Makefile shellcheck")
        check_contains(findings, rel=ci_rel, text=ci, tokens=[scope, "shellcheck -x"], label="CI shellcheck")
        check_contains(findings, rel=pre_rel, text=pre, tokens=[scope, "shellcheck -x"], label="pre-commit shellcheck")

    # 3) validate-architecture-contract
    vac = row_for("validate-architecture-contract")
    if vac:
        cmd = vac.get("comando canônico", "")
        for tok in ["scripts/validate-architecture-contract.py", "--root .", "--verbose"]:
            if tok not in cmd:
                findings.append(Finding(arch_rel, _line_of(arch, "validate-architecture-contract"), ERRO, f"matriz validate-architecture-contract sem token {tok!r}"))
        check_contains(findings, rel=ci_rel, text=ci, tokens=["scripts/validate-architecture-contract.py", "--root .", "--verbose"], label="CI validate-architecture-contract")
        check_contains(findings, rel=pre_rel, text=pre, tokens=["scripts/validate-architecture-contract.py"], label="pre-commit validate-architecture-contract")

    # 4) validate-skills
    vs = row_for("validate-skills")
    if vs:
        for tok in ["scripts/validate-skills.py", "--root .", "--verbose"]:
            if tok not in vs.get("comando canônico", ""):
                findings.append(Finding(arch_rel, _line_of(arch, "validate-skills"), ERRO, f"matriz validate-skills sem token {tok!r}"))
        check_contains(findings, rel=ci_rel, text=ci, tokens=["scripts/validate-skills.py", "--root .", "--verbose"], label="CI validate-skills")
        check_contains(findings, rel=pre_rel, text=pre, tokens=["scripts/validate-skills.py"], label="pre-commit validate-skills")

    # 5) validate-sot-manifest
    sot = row_for("validate-sot-manifest")
    if sot:
        for tok in ["scripts/validate-sot-manifest.py", "--manifest references/sot-manifest.json"]:
            if tok not in sot.get("comando canônico", ""):
                findings.append(Finding(arch_rel, _line_of(arch, "validate-sot-manifest"), ERRO, f"matriz validate-sot-manifest sem token {tok!r}"))
        check_contains(findings, rel=make_rel, text=make, tokens=["scripts/validate-sot-manifest.py", "references/sot-manifest.json"], label="Makefile validate-sot-manifest")
        check_contains(findings, rel=ci_rel, text=ci, tokens=["scripts/validate-sot-manifest.py", "--manifest references/sot-manifest.json"], label="CI validate-sot-manifest")
        check_contains(findings, rel=pre_rel, text=pre, tokens=["scripts/validate-sot-manifest.py", "--manifest references/sot-manifest.json"], label="pre-commit validate-sot-manifest")

    # 6) pytest
    pt = row_for("pytest")
    if pt:
        if "python3 -m pytest -q" not in pt.get("comando canônico", ""):
            findings.append(Finding(arch_rel, _line_of(arch, "| pytest |"), ERRO, "matriz pytest sem comando canônico esperado"))
        check_contains(findings, rel=ci_rel, text=ci, tokens=["python3 -m pytest -q"], label="CI pytest")
        # pre-commit should have pytest gate (optional via PRECOMMIT_FULL)
        check_contains(findings, rel=pre_rel, text=pre, tokens=["pytest", "PRECOMMIT_FULL"], label="pre-commit pytest optional")

    # 7) gitleaks detect/protect
    gl = row_for("gitleaks")
    if gl:
        if "gitleaks detect --source . --redact --exit-code 1" not in gl.get("comando canônico", ""):
            findings.append(Finding(arch_rel, _line_of(arch, "secret-scan"), ERRO, "matriz secret-scan sem comando detect esperado"))
        check_contains(findings, rel=ci_rel, text=ci, tokens=["gitleaks detect --source . --redact --exit-code 1"], label="CI gitleaks detect")
        check_contains(findings, rel=pre_rel, text=pre, tokens=["protect --staged --redact --exit-code 1"], label="pre-commit gitleaks protect")
        # Makefile secrets uses detect
        check_contains(findings, rel=make_rel, text=make, tokens=["gitleaks detect --source . --redact --exit-code 1"], label="Makefile gitleaks detect")

    # 8) validate-contracts report-only (Makefile + CI continue-on-error)
    vcs = row_for("validate-contracts-schema")
    vss = row_for("validate-contracts-summary")
    for name, row in (("validate-contract-schemas.py", vcs), ("validate-subagent-summary.py", vss)):
        if not row:
            continue
        cmd = row.get("comando canônico", "")
        script_name = "validate-contract-schemas.py" if "schemas" in name else "validate-subagent-summary.py"
        if script_name not in cmd:
            findings.append(Finding(arch_rel, _line_of(arch, name), ERRO, f"matriz {name} sem comando/script esperado"))
        if "report-only" not in row.get("makefile", "").lower():
            findings.append(Finding(arch_rel, _line_of(arch, name), ERRO, f"matriz {name}: coluna Makefile deve indicar report-only"))
        if "não (não bloqueante)" not in row.get("pre-commit", "").lower() and "nao (nao bloqueante)" not in row.get("pre-commit", "").lower():
            findings.append(Finding(arch_rel, _line_of(arch, name), ERRO, f"matriz {name}: coluna pre-commit deve indicar não bloqueante"))
        if "continue-on-error: true" not in row.get("ci", "").lower():
            findings.append(Finding(arch_rel, _line_of(arch, name), ERRO, f"matriz {name}: coluna CI deve indicar continue-on-error: true"))

    # Real artifacts for report-only contract validators
    check_contains(findings, rel=make_rel, text=make, tokens=["validate-contracts:"], label="Makefile validate-contracts target")
    check_contains(findings, rel=make_rel, text=make, tokens=["report-only"], label="Makefile validate-contracts report-only")
    # CI must have continue-on-error true near contract validators step
    if "continue-on-error: true" not in ci:
        findings.append(Finding(ci_rel, 1, ERRO, "CI: continue-on-error: true ausente (necessário para contract validators report-only)"))
    else:
        # stronger check: step name/pytest contract validators with continue-on-error
        if "Contract validators (report-only)" not in ci:
            findings.append(Finding(ci_rel, 1, ERRO, "CI: step 'Contract validators (report-only)' ausente"))
        # Ensure the continue-on-error applies to contract validators step - heuristic: the step contains continue-on-error and the pytest command
        cv_idx = ci.find("Contract validators (report-only)")
        if cv_idx >= 0:
            window = ci[cv_idx: cv_idx + 300]
            if "continue-on-error: true" not in window:
                findings.append(Finding(ci_rel, _line_of(ci, "Contract validators (report-only)"), ERRO, "CI: step Contract validators (report-only) sem continue-on-error: true próximo"))
            if "test_validate_contract_schemas.py" not in window or "test_validate_subagent_summary.py" not in window:
                findings.append(Finding(ci_rel, _line_of(ci, "Contract validators (report-only)"), ERRO, "CI: step Contract validators (report-only) sem pytest dos validadores esperados"))
    # pre-commit must NOT run validate-contracts as blocking gate
    if "validate-contract-schemas.py" in pre or "validate-subagent-summary.py" in pre or "validate-contracts" in pre:
        line = _line_of_re(pre, r"validate-contract-schemas\.py|validate-subagent-summary\.py|validate-contracts")
        findings.append(Finding(pre_rel, line, ERRO, "pre-commit: contract validators devem permanecer report-only/não wired como gate bloqueante"))

    # Ensure matrix claims match reality for report-only in Makefile/CI cols
    if vcs and "make validate-contracts" not in vcs.get("makefile", "").lower():
        findings.append(Finding(arch_rel, _line_of(arch, "validate-contract-schemas.py"), ERRO, "matriz validate-contract-schemas.py: coluna Makefile deve referenciar make validate-contracts"))
    if vss and "make validate-contracts" not in vss.get("makefile", "").lower():
        findings.append(Finding(arch_rel, _line_of(arch, "validate-subagent-summary.py"), ERRO, "matriz validate-subagent-summary.py: coluna Makefile deve referenciar make validate-contracts"))

    return findings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Valida drift entre matriz §5.3 e Makefile/CI/pre-commit.")
    ap.add_argument("--root", default=".", help="Raiz do repositório")
    ap.add_argument("--verbose", action="store_true", help="Imprime OK quando consistente")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    findings = collect_findings(root)
    for f in findings:
        print(f.format())
    erros = [f for f in findings if f.severidade == ERRO]
    if erros:
        print(f"FAIL: {len(erros)} drift(s)/erro(s) detectado(s) na matriz de gates.", file=sys.stderr)
        return 1
    if args.verbose:
        print("OK: matriz §5.3 consistente com Makefile/CI/pre-commit (checks B1).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
