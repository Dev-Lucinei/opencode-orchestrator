"""Orçamento de contexto C0-C6 — references/orcamento-contexto-adaptativo.md §3-§5.

Budgets (tokens estimados, [PREMISSA] ~4 chars/token):
  C0<=1500, C1<=3000, C2<=6000, C3<=8000, C4<=8000, C5<=2500/pacote, C6<=3000 sanitizado
Teto efetivo conservador: min(teto_classe, 8192, contexto_disponivel_runtime)
  [LACUNA L-BL008-01: 8192 vs 16384 não confirmado]
Prioridades de contexto (namespace distinto da precedência P0-P5 da FSM):
  P0 sistema/segurança/gate, P1 pedido/aceite, P2 evidência crítica — intocáveis.
  Truncar P5->P4 primeiro; nunca P0-P2 silenciosamente.
Proxy: tokens_est = ceil(chars/4)
"""
from __future__ import annotations
import math

try:
    from contract_loader import load_fsm_contract_or_none
except ImportError:
    from scripts.deterministic.contract_loader import load_fsm_contract_or_none  # type: ignore

_FALLBACK_BUDGETS = {"C0": 1500, "C1": 3000, "C2": 6000, "C3": 8000, "C4": 8000, "C5": 2500, "C6": 3000}
_FALLBACK_OUTPUT = {"C0": 400, "C1": 800, "C2": 1200, "C3": 1500, "C4": 1500, "C5": 600, "C6": 800}
_FALLBACK_CAP = 8192

_CONTRACT = load_fsm_contract_or_none()
CONTRACT_SOURCE = _CONTRACT["_contract_path"] if _CONTRACT else "fallback_hardcoded"

def _budgets_from(data):
    return {k: v["max_input_tokens_est"] for k, v in data["context_classes"].items()}

def _outputs_from(data):
    return {k: v["max_output_tokens_est"] for k, v in data["context_classes"].items()}

BUDGETS = _budgets_from(_CONTRACT) if _CONTRACT else dict(_FALLBACK_BUDGETS)
OUTPUT_BUDGETS = _outputs_from(_CONTRACT) if _CONTRACT else dict(_FALLBACK_OUTPUT)
EFFECTIVE_CAP = int(_CONTRACT["effective_cap_tokens"]) if _CONTRACT else _FALLBACK_CAP  # conservador, L-BL008-01

def apply_contract(data: dict):
    global BUDGETS, OUTPUT_BUDGETS, EFFECTIVE_CAP, CONTRACT_SOURCE
    BUDGETS = _budgets_from(data)
    OUTPUT_BUDGETS = _outputs_from(data)
    EFFECTIVE_CAP = int(data["effective_cap_tokens"])
    CONTRACT_SOURCE = data.get("_contract_path", "contract_dict")

def tokens_est(chars: int) -> int:
    return math.ceil(chars / 4)

def budget_for(classe: str, contexto_disponivel: int | None = None) -> int:
    if classe not in BUDGETS:
        raise ValueError(f"classe invalida: {classe!r}")
    cap = EFFECTIVE_CAP
    if contexto_disponivel is not None:
        cap = min(cap, contexto_disponivel)
    return min(BUDGETS[classe], cap)

def output_budget_for(classe: str) -> int:
    if classe not in OUTPUT_BUDGETS:
        raise ValueError(f"classe invalida: {classe!r}")
    return OUTPUT_BUDGETS[classe]

def truncation_order(priorities: list[str]) -> list[str]:
    """Ordem de truncamento: P5 primeiro, depois P4; P0-P2 nunca."""
    order = {"P5": 0, "P4": 1, "P3": 2}
    return sorted([p for p in priorities if p in order], key=lambda p: order[p])

def check_truncation(truncamento: str, evidencia_critica_preservada: str, itens_omitidos: str) -> list[str]:
    errs = []
    if truncamento == "aplicado":
        if not itens_omitidos:
            errs.append("truncamento=aplicado exige itens_omitidos_resumo")
        if evidencia_critica_preservada == "nao":
            errs.append("evidencia_critica_preservada=nao invalida truncamento (P0-P2)")
    return errs

def fast_path_eligible(classe: str, gate_classe_c: bool, ambiguidade_critica: bool,
                       conflito_gh4: bool, envio_externo: bool,
                       mudanca_estado_formal: bool, evidencia_verificavel: bool) -> bool:
    """§3.1: fast-path só se TODOS os critérios forem verdadeiros."""
    return (classe in ("C0", "C1", "C2") and not gate_classe_c and not ambiguidade_critica
            and not conflito_gh4 and not envio_externo and not mudanca_estado_formal
            and evidencia_verificavel)
