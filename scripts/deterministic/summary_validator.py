"""Validador R1-R11 — alinhado a references/contrato-resumo-subagentes.md.

Template markdown obrigatório (campos, não R1..R11 como campos):
  objetivo, ação executada, resultado/artefato, evidência, status,
  bloqueios/riscos, decisão pendente, próxima ação recomendada,
  contexto_classe, budget_estimado, truncamento,
  evidencia_critica_preservada, itens_omitidos_resumo
Regras checkáveis: R1, R3, R4, R8 (shape), R9, R10 (shape), A-014, A-015.
Processual / não-checkável: R2 semântico, R5 condicional semântico,
R6/R7/R11 processuais — [LACUNA processual], como no validador do repo.
Fase 3: validate() local continua intacto; validate_with_repo() e
compare_with_repo() delegam ao validador do repo via repo_validators.
"""
from __future__ import annotations
import re, unicodedata

STATUS = {"done", "blocked", "partial"}
CONTEXTO_CLASSES = {"C0", "C1", "C2", "C3", "C4", "C5", "C6"}
TRUNCAMENTO_VALUES = {"none", "aplicado", "[LACUNA]"}
ECP_VALUES = {"sim", "nao", "[N/A]", "[LACUNA]"}
REQ_BASE = ["objetivo", "acao executada", "resultado/artefato", "evidencia", "status"]

def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.replace("_", " ").strip().lower())

def parse(text: str) -> dict:
    m = re.search(r"^## Resumo do Subagente\s*$", text, re.M)
    if not m:
        return {}
    block = text[m.end():]
    n = re.search(r"^## ", block, re.M)
    if n:
        block = block[:n.start()]
    out = {}
    for line in block.splitlines():
        mm = re.match(r"^\s*-\s*([^:]+):\s*(.*)$", line)
        if mm:
            out[_norm(mm.group(1))] = mm.group(2).strip()
    return out

def validate(text: str, attempt_n: int = 1) -> list[str]:
    f = parse(text)
    errs = []
    if not f:
        return ["R0: missing '## Resumo do Subagente'"]
    for k in REQ_BASE:
        if not f.get(k):
            errs.append(f"R1-R4: missing required field '{k}'")
    st = f.get("status", "")
    if st not in STATUS:
        errs.append(f"R1: status '{st}' not in {sorted(STATUS)}")
    ev = f.get("evidencia", "")
    # R3: done exige evidência verificável
    if st == "done" and (not ev or ev == "[LACUNA]"):
        errs.append("R3: done requires verifiable evidence")
    # R4: blocked/partial exigem bloqueios/riscos + próxima ação
    br = f.get("bloqueios/riscos", f.get("bloqueios riscos", ""))
    pa = f.get("proxima acao recomendada", f.get("proxima acao", ""))
    if st in {"blocked", "partial"} and (not br or not pa):
        errs.append("R4: blocked/partial require bloqueios/riscos and proxima acao recomendada")
    # R8 shape
    cc = f.get("contexto classe", f.get("contexto_classe", ""))
    if cc and cc not in CONTEXTO_CLASSES and cc != "[LACUNA]":
        errs.append(f"R8: contexto_classe '{cc}' must be in {sorted(CONTEXTO_CLASSES)} or [LACUNA]")
    tr = f.get("truncamento", "")
    if tr and tr not in TRUNCAMENTO_VALUES:
        errs.append(f"R8: truncamento '{tr}' must be one of {sorted(TRUNCAMENTO_VALUES)}")
    ecp = f.get("evidencia critica preservada", f.get("evidencia_critica_preservada", ""))
    if ecp and ecp not in ECP_VALUES:
        errs.append(f"R8: evidencia_critica_preservada '{ecp}' must be in {sorted(ECP_VALUES)}")
    io = f.get("itens omitidos resumo", f.get("itens_omitidos_resumo", ""))
    be = f.get("budget estimado", f.get("budget_estimado", ""))
    if "budget estimado" in f and not be:
        errs.append("R10: budget_estimado present but empty; use [PREMISSA] or [LACUNA]")
    # A-014 / R9: truncamento=aplicado exige R8-R10
    if tr == "aplicado":
        if not cc: errs.append("R8/A-014: truncamento=aplicado requires contexto_classe")
        if not be: errs.append("R10/A-014: truncamento=aplicado requires budget_estimado")
        if not ecp: errs.append("R8/A-014: truncamento=aplicado requires evidencia_critica_preservada")
        if not io or io == "[]": errs.append("R9: truncamento=aplicado requires itens_omitidos_resumo")
        if ecp == "nao": errs.append("R9/A-014: evidencia_critica_preservada=nao incompatible with truncamento=aplicado")
        if io and re.search(r"\bP[012]\b", io):
            errs.append("R9/A-014: itens_omitidos_resumo indicates P0/P1/P2 omission")
    if tr == "[LACUNA]" and st == "done":
        errs.append("R9: truncamento=[LACUNA] incompatible with status=done without explicit justification")
    # A-015: externa_nao_validada + done sem confirmada_localmente
    summary_text = "\n".join(f.values())
    if re.search(r"externa_nao_validada", summary_text, re.I) and st == "done" and not re.search(r"confirmada_localmente|validad[ao](?:_|\s+)localmente", summary_text, re.I):
        errs.append("A-015: externa_nao_validada nao pode sustentar done sem confirmada_localmente")
    # attempt_n >= 2: retry_hipotese + diferenca_vs_anterior obrigatórios (metadados)
    if attempt_n >= 2:
        if not f.get("retry hipotese", f.get("retry_hipotese", "")):
            errs.append("attempt_n>=2: retry_hipotese obrigatorio")
        if not f.get("diferenca vs anterior", f.get("diferenca_vs_anterior", "")):
            errs.append("attempt_n>=2: diferenca_vs_anterior obrigatorio")
    return errs

def validate_with_repo(text: str) -> dict:
    """Valida o resumo pelo validador do repo (CLI). Ver repo_validators."""
    from repo_validators import validate_summary_repo
    return validate_summary_repo(text)

def compare_with_repo(text: str, attempt_n: int = 1) -> dict:
    """Compara validador local com o do repo. Ver repo_validators."""
    from repo_validators import compare_summary_validators
    return compare_summary_validators(text, attempt_n=attempt_n)
