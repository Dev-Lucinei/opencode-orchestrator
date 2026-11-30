#!/usr/bin/env python3
"""Valida bloco '## Resumo do Subagente' contra R1-R11 (subset checkável)."""
import argparse, re, sys, unicodedata
from pathlib import Path

STATUS = {"done", "blocked", "partial"}
REQ_BASE = ["objetivo", "acao executada", "resultado/artefato", "evidencia", "status"]

def norm(s: str) -> str:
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
    tr = f.get("truncamento", "none")
    io = f.get("itens omitidos resumo", "")
    if tr == "aplicado" and (not io or io == "[]"):
        errs.append("R9: truncamento=aplicado requires itens_omitidos_resumo")
    print("INVALID" if errs else "OK")
    for e in errs:
        print(f"- {e}")
    return 1 if errs else 0

if __name__ == "__main__":
    raise SystemExit(main())
