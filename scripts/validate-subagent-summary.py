#!/usr/bin/env python3
"""Valida bloco '## Resumo do Subagente' contra R1-R11 (subset checkável, A-007).

Checkável: R0/R1/R3/R4/R8(shape)/R9/R10(shape). Processual/não-checkável: R2 semântico
completo, R5 condicional semântico, R6/R7/R11 processuais - documentados como [LACUNA processual].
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Caminho do arquivo ou '-' para stdin")
    args = ap.parse_args()
    text = sys.stdin.read() if args.input == "-" else Path(args.input).expanduser().read_text(encoding="utf-8")
    f = parse(text)
    errs = []
    if not f:
        print("INVALID R0: missing '## Resumo do Subagente'"); return 1

    for k in REQ_BASE:
        if not f.get(k):
            errs.append(f"R1-R4: missing required field '{k}'")

    st = f.get("status", "")
    if st not in STATUS:
        errs.append(f"R1: status '{st}' not in {sorted(STATUS)}")

    ev = f.get("evidencia", "")
    if st == "done" and (not ev or ev == "[LACUNA]"):
        errs.append("R3: done requires verifiable evidence")

    br = f.get("bloqueios/riscos", "")
    pa = f.get("proxima acao recomendada", "") or f.get("proxima acao", "")
    if st in {"blocked", "partial"} and (not br or not pa):
        errs.append("R4: blocked/partial require bloqueios/riscos and proxima acao recomendada")

    # R8: conditional fields shape
    cc = f.get("contexto classe", "")
    if cc and cc not in CONTEXTO_CLASSES and cc != "[LACUNA]":
        errs.append(f"R8: contexto_classe '{cc}' must be in {sorted(CONTEXTO_CLASSES)} or [LACUNA]")

    tr_raw = f.get("truncamento", "")
    tr = norm_value(tr_raw) if tr_raw else "none"
    # normalize "none" variants
    if tr in {"none", "nenhum", "nao", "no"}:
        tr = "none"
    if tr_raw and tr not in TRUNCAMENTO_VALUES:
        errs.append(f"R8: truncamento '{tr_raw}' must be one of {sorted(TRUNCAMENTO_VALUES)}")

    ecp_raw = f.get("evidencia critica preservada", "")
    if ecp_raw:
        ecp = norm_value(ecp_raw)
        if ecp not in ECP_VALUES:
            errs.append(f"R8: evidencia_critica_preservada '{ecp_raw}' must be in {sorted(ECP_VALUES)}")

    io = f.get("itens omitidos resumo", "")
    if tr == "aplicado" and (not io or io == "[]"):
        errs.append("R9: truncamento=aplicado requires itens_omitidos_resumo")
    if tr == "[LACUNA]" and st == "done":
        errs.append("R9: truncamento=[LACUNA] incompatible with status=done without explicit justification")

    # R10: budget_estimado shape - if present, must not be empty; [PREMISSA]/[LACUNA] accepted
    be = f.get("budget estimado", "")
    if "budget estimado" in f and not be:
        errs.append("R10: budget_estimado present but empty; use [PREMISSA] or [LACUNA] when unavailable")

    print("INVALID" if errs else "OK")
    for e in errs:
        print(f"- {e}")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
