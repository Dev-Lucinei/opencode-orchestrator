#!/usr/bin/env python3
"""Valida bloco '## Resumo do Subagente' contra R1-R11 (subset checkável, A-007).

Checkável: R0/R1/R3/R4/R8(shape)/R9/R10(shape), A-014 (R8-R10 exigidos quando
truncamento=aplicado; P0-P2 não truncados silenciosamente, heurístico), A-015
(externa_nao_validada + done sem confirmada_localmente/validação local, heurístico).
Processual/não-checkável: R2 semântico completo, R5 condicional semântico, R6/R7/R11
processuais, semântica fina de P0-P2/validação externa - [LACUNA processual].
"""
import argparse, re, sys, unicodedata
from pathlib import Path

STATUS = {"done", "blocked", "partial"}
REQ_BASE = ["objetivo", "acao executada", "resultado/artefato", "evidencia", "status"]
CONTEXTO_CLASSES = {"C0", "C1", "C2", "C3", "C4", "C5", "C6"}
TRUNCAMENTO_VALUES = {"none", "aplicado", "[LACUNA]"}
ECP_VALUES = {"sim", "nao", "[N/A]", "[LACUNA]"}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.replace("_", " ").strip().lower())


def norm_value(v: str) -> str:
    # Preserve [LACUNA]/[N/A]/[PREMISSA] markers, normalize rest lightly
    v = v.strip()
    if v.upper() in {"[LACUNA]", "[N/A]"}:
        return v.upper()
    if norm(v) in {"[n/a]", "n/a", "na"}:
        return "[N/A]"
    return norm(v)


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
            out[norm(mm.group(1))] = mm.group(2).strip()
    return out


def _get(f: dict, *keys: str) -> str:
    for k in keys:
        v = f.get(k)
        if v is not None:
            return v
    return ""


def _has(f: dict, *keys: str) -> bool:
    return any(k in f for k in keys)


# Aliases v1 (A-013/DP-4): aceitar chaves canônicas e variantes normalizadas.
REQ_ALIASES = {
    "objetivo": ["objetivo"],
    "acao executada": ["acao executada"],
    "resultado/artefato": ["resultado/artefato", "resultado artefato"],
    "evidencia": ["evidencia"],
    "status": ["status"],
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Caminho do arquivo ou '-' para stdin")
    args = ap.parse_args()
    text = sys.stdin.read() if args.input == "-" else Path(args.input).expanduser().read_text(encoding="utf-8")
    f = parse(text)
    errs = []
    if not f:
        print("INVALID R0: missing '## Resumo do Subagente'"); return 1

    for k, aliases in REQ_ALIASES.items():
        if not _get(f, *aliases):
            errs.append(f"R1-R4: missing required field '{k}'")

    st = _get(f, "status")
    if st not in STATUS:
        errs.append(f"R1: status '{st}' not in {sorted(STATUS)}")

    ev = _get(f, "evidencia")
    if st == "done" and (not ev or ev == "[LACUNA]"):
        errs.append("R3: done requires verifiable evidence")

    br = _get(f, "bloqueios/riscos", "bloqueios riscos")
    pa = _get(f, "proxima acao recomendada", "proxima acao")
    if st in {"blocked", "partial"} and (not br or not pa):
        errs.append("R4: blocked/partial require bloqueios/riscos and proxima acao recomendada")

    # R8: conditional fields shape
    cc = _get(f, "contexto classe", "contexto_classe")
    if cc and cc not in CONTEXTO_CLASSES and cc != "[LACUNA]":
        errs.append(f"R8: contexto_classe '{cc}' must be in {sorted(CONTEXTO_CLASSES)} or [LACUNA]")

    tr_raw = _get(f, "truncamento")
    tr = norm_value(tr_raw) if tr_raw else "none"
    # normalize "none" variants
    if tr in {"none", "nenhum", "nao", "no"}:
        tr = "none"
    if tr_raw and tr not in TRUNCAMENTO_VALUES:
        errs.append(f"R8: truncamento '{tr_raw}' must be one of {sorted(TRUNCAMENTO_VALUES)}")

    ecp_raw = _get(f, "evidencia critica preservada", "evidencia_critica_preservada")
    ecp_norm = norm_value(ecp_raw) if ecp_raw else ""
    if ecp_raw and ecp_norm not in ECP_VALUES:
        errs.append(f"R8: evidencia_critica_preservada '{ecp_raw}' must be in {sorted(ECP_VALUES)}")

    io = _get(f, "itens omitidos resumo", "itens_omitidos_resumo")
    be = _get(f, "budget estimado", "budget_estimado")
    be_key_present = _has(f, "budget estimado", "budget_estimado")
    if be_key_present and not be:
        errs.append("R10: budget_estimado present but empty; use [PREMISSA] or [LACUNA] when unavailable")
    if tr == "aplicado":
        # A-014: R8-R10 exigidos/consistentes quando truncamento=aplicado
        if not cc:
            errs.append("R8/A-014: truncamento=aplicado requires contexto_classe")
        if not be:
            errs.append("R10/A-014: truncamento=aplicado requires budget_estimado")
        if not ecp_raw:
            errs.append("R8/A-014: truncamento=aplicado requires evidencia_critica_preservada")
        if not io or io == "[]":
            errs.append("R9: truncamento=aplicado requires itens_omitidos_resumo")
        # A-014: P0-P2 não podem ser truncados silenciosamente (heurístico checkável)
        if ecp_norm == "nao":
            errs.append("R9/A-014: evidencia_critica_preservada=nao is incompatible with truncamento=aplicado (P0-P2 must not be silently truncated)")
        if io and re.search(r"\bP[012]\b", io):
            errs.append("R9/A-014: itens_omitidos_resumo indicates P0/P1/P2 omission; P0-P2 must not be truncated silently (heuristic; document [LACUNA processual] if false positive)")
    if tr == "[LACUNA]" and st == "done":
        errs.append("R9: truncamento=[LACUNA] incompatible with status=done without explicit justification")

    # A-015: gate segurança externa — evidência externa não pode sustentar done sem validação local.
    summary_text = "\n".join(str(v) for v in f.values())
    has_externa_nv = bool(re.search(r"externa_nao_validada", summary_text, re.I))
    has_confirmada = bool(re.search(r"confirmada_localmente|validad[ao](?:_|\s+)localmente", summary_text, re.I))
    if has_externa_nv and st == "done" and not has_confirmada:
        errs.append(
            "A-015: evidencia externa marcada como externa_nao_validada nao pode sustentar status=done sem confirmada_localmente/validacao local registrada (heuristico; [LACUNA processual])"
        )

    print("INVALID" if errs else "OK")
    for e in errs:
        print(f"- {e}")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
