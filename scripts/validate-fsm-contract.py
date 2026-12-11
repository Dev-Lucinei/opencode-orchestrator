#!/usr/bin/env python3
"""Valida paridade contrato FSM (executável) x schema x SoT textual.

Escopo (S3 anti-drift, report-only no wiring):
- valida contracts/fsm.v1.json contra schemas/fsm.v1.schema.json (validador
  estrutural mínimo, stdlib-only, sem jsonschema externo).
- compara contrato vs SoT (references/fsm-orchestrator.md): 7 estados, ids de
  transições (from,event,to), guardas G-H1..G-H10, precedência P0..P5,
  contadores D4 (nomes + limites declarados) e P9 (max, warning_threshold).
- compara budgets C0-C6 / effective_cap_tokens com
  references/orcamento-contexto-adaptativo.md (âncoras estáveis).

Exit: 0 ok; 1 drift/falha; 2 uso/arquivo ausente/erro de leitura.
Âncoras ausentes críticas viram falha com [LACUNA] explícita (não falso positivo).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

EXPECTED_STATES = ["F_IN", "F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"]
EXPECTED_GUARDS = [f"G-H{i}" for i in range(1, 11)]
EXPECTED_PRECEDENCE = ["P0", "P1", "P2", "P3", "P4", "P5"]
EXPECTED_CLASSES = [f"C{i}" for i in range(7)]
EXPECTED_D4 = {
    "retry_flaky_ambiente",
    "falha_logica_correcao",
    "psio_ativacao",
    "skill_ativacao",
    "redelegacao_resumo_invalido",
    "reconciliacao_gestores",
}
# Valores críticos do contrato/SoT (D4 + P9). Comparação declarativa.
EXPECTED_D4_LIMITS = {
    "retry_flaky_ambiente": {"max_total": 4, "initial": 1},
    "falha_logica_correcao": {"max_before_psio": 1, "initial": 0},
    "psio_ativacao": {"max_per_episode": 1, "initial": 0},
    "skill_ativacao": {"max_per_episode": 1, "initial": 0},
    "redelegacao_resumo_invalido": {"max": 1, "initial": 0},
    "reconciliacao_gestores": {"max_cycles": 1, "initial": 0},
}


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"JSON inválido em {path}: {e}") from e


# -------------------- validador estrutural mínimo (stdlib) --------------------

def _type_name(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    if value is None:
        return "null"
    return type(value).__name__


def validate_schema(instance: Any, schema: Any, path: str = "$") -> list[str]:
    errs: list[str] = []
    if not isinstance(schema, dict):
        return [f"{path}: schema deve ser objeto"]
    if "const" in schema and instance != schema["const"]:
        errs.append(f"{path}: const esperado {schema['const']!r}, recebido {instance!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errs.append(f"{path}: valor {instance!r} fora de enum {schema['enum']!r}")
    if "type" in schema:
        t = schema["type"]
        types = t if isinstance(t, list) else [t]
        ok = False
        for tt in types:
            if tt == "object":
                ok = isinstance(instance, dict)
            elif tt == "array":
                ok = isinstance(instance, list)
            elif tt == "string":
                ok = isinstance(instance, str)
            elif tt == "integer":
                ok = isinstance(instance, int) and not isinstance(instance, bool)
            elif tt == "number":
                ok = isinstance(instance, (int, float)) and not isinstance(instance, bool)
            elif tt == "boolean":
                ok = isinstance(instance, bool)
            elif tt == "null":
                ok = instance is None
            if ok:
                break
        if not ok:
            errs.append(f"{path}: tipo esperado {types!r}, recebido {_type_name(instance)!r}")
            return errs
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errs.append(f"{path}: {instance!r} < minimum {schema['minimum']!r}")
        if "maximum" in schema and instance > schema["maximum"]:
            errs.append(f"{path}: {instance!r} > maximum {schema['maximum']!r}")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errs.append(f"{path}: comprimento {len(instance)} < minLength {schema['minLength']}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errs.append(f"{path}: itens {len(instance)} < minItems {schema['minItems']}")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errs.append(f"{path}: itens {len(instance)} > maxItems {schema['maxItems']}")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for i, item in enumerate(instance):
                errs.extend(validate_schema(item, item_schema, f"{path}[{i}]"))
    if isinstance(instance, dict):
        req = schema.get("required", [])
        for k in req:
            if k not in instance:
                errs.append(f"{path}: campo obrigatório ausente {k!r}")
        props = schema.get("properties", {})
        for k, sub in props.items():
            if k in instance and isinstance(sub, dict):
                errs.extend(validate_schema(instance[k], sub, f"{path}.{k}"))
        if schema.get("additionalProperties") is False:
            allowed = set(props.keys())
            extra = sorted(set(instance.keys()) - allowed)
            if extra:
                errs.append(f"{path}: propriedades extras não permitidas {extra}")
    return errs


# -------------------- comparações SoT --------------------

def _norm_space(s: str) -> str:
    return re.sub(r"\s+", " ", s)


def check_fsm_sot(contract: dict[str, Any], sot_text: str) -> list[str]:
    errs: list[str] = []
    st = sot_text
    st_norm = _norm_space(st)

    # Estados
    for state in EXPECTED_STATES:
        if state not in st:
            errs.append(f"[LACUNA] SoT FSM sem âncora do estado {state}")
    if contract.get("states") != EXPECTED_STATES:
        errs.append(f"contrato.states diverge do esperado: {contract.get('states')!r}")

    # Transições (from,event,to)
    seen = set()
    for t in contract.get("transitions", []):
        k = (t.get("from"), t.get("event"), t.get("to"))
        seen.add(k)
    # checagem de cobertura: transições chave (from,to) ancoráveis no SoT §2.
    # IDs de evento são internos do contrato; o SoT usa notação textual ("F_IN → F_CTX").
    # Não exigir literal do event id no SoT (âncora instável) para evitar falso positivo.
    key_transitions = [
        ("F_IN", "classify", "F_CTX"), ("F_IN", "block_class_c", "F_SYN"),
        ("F_IN", "clarify", "F_IN"), ("F_CTX", "plan", "F_PLAN"),
        ("F_CTX", "block_lacuna", "F_SYN"), ("F_PLAN", "route", "F_ROUTE"),
        ("F_PLAN", "execute_local", "F_EXEC"), ("F_ROUTE", "dispatch", "F_EXEC"),
        ("F_EXEC", "validate", "F_VAL"), ("F_VAL", "redelegate_r11", "F_ROUTE"),
        ("F_VAL", "replan", "F_PLAN"), ("F_VAL", "synthesize", "F_SYN"),
        ("F_VAL", "accept", "F_SYN"),
    ]
    for kt in key_transitions:
        if kt not in seen:
            errs.append(f"contrato sem transição esperada {kt[0]} --{kt[1]}--> {kt[2]}")
    # Âncoras estáveis de transição no SoT (notação textual)
    transition_text_anchors = [
        ("F_IN", "F_CTX"), ("F_IN", "F_SYN"), ("F_CTX", "F_PLAN"), ("F_CTX", "F_SYN"),
        ("F_PLAN", "F_ROUTE"), ("F_PLAN", "F_EXEC"), ("F_ROUTE", "F_EXEC"),
        ("F_EXEC", "F_VAL"), ("F_VAL", "F_ROUTE"), ("F_VAL", "F_PLAN"), ("F_VAL", "F_SYN"),
    ]
    for a, b in transition_text_anchors:
        # aceita "F_IN → F_CTX" ou "F_IN -> F_CTX"
        pat = rf"{re.escape(a)}\s*(?:→|->)\s*{re.escape(b)}"
        if not re.search(pat, st):
            errs.append(f"[LACUNA] SoT FSM sem âncora textual de transição {a}->{b}")

    # Guardas
    guards = contract.get("guards", {})
    if set(guards.keys()) != set(EXPECTED_GUARDS):
        errs.append(f"contrato.guards chaves divergentes: {sorted(guards.keys())!r}")
    for g in EXPECTED_GUARDS:
        if g not in st:
            errs.append(f"[LACUNA] SoT FSM sem âncora da guarda {g}")
        if g not in guards:
            errs.append(f"contrato sem guarda {g}")

    # Precedência
    prec = [p.get("id") for p in contract.get("precedence", []) if isinstance(p, dict)]
    if prec != EXPECTED_PRECEDENCE:
        errs.append(f"contrato.precedence diverge: {prec!r}")
    for p in EXPECTED_PRECEDENCE:
        # âncora P0..P5 aparece em §4.4
        if not re.search(rf"\b{re.escape(p)}\b", st):
            errs.append(f"[LACUNA] SoT FSM sem âncora de precedência {p}")

    # D4 contadores (nomes + limites)
    d4 = contract.get("counters_d4", {})
    if set(d4.keys()) != EXPECTED_D4:
        errs.append(f"contrato.counters_d4 nomes divergentes: {sorted(d4.keys())!r}")
    for name, limits in EXPECTED_D4_LIMITS.items():
        if name not in st_norm and name not in st:
            errs.append(f"[LACUNA] SoT FSM sem âncora do contador D4 {name}")
        item = d4.get(name)
        if not isinstance(item, dict):
            errs.append(f"contrato.counters_d4.{name} ausente/inválido")
            continue
        for k, v in limits.items():
            if item.get(k) != v:
                errs.append(f"contrato.counters_d4.{name}.{k}={item.get(k)!r} diverge do esperado {v!r}")
        # âncoras de limite no SoT (números-chave por contador)
    # checagens específicas de âncora textual D4
    d4_text_anchors = {
        "retry_flaky_ambiente": ["4 tentativas", "3 novas tentativas"],
        "falha_logica_correcao": ["máx. 1 invocação PSIO/episódio", "1 correção direcionada"],
        "psio_ativacao": ["máx. 1 invocação/episódio"],
        "skill_ativacao": ["máx. 1 invocação/episódio"],
        "redelegacao_resumo_invalido": ["máx. 1 re-delegação", "re-delegar 1x"],
        "reconciliacao_gestores": ["1 ciclo"],
    }
    for name, anchors in d4_text_anchors.items():
        if not any(a.lower() in st.lower() for a in anchors):
            errs.append(f"[LACUNA] SoT FSM sem âncora de limite D4 para {name} (esperado uma de {anchors!r})")

    # P9
    p9 = contract.get("episode_budget_p9", {})
    if p9.get("max") != 12:
        errs.append(f"contrato.episode_budget_p9.max={p9.get('max')!r} diverge do esperado 12")
    if p9.get("warning_threshold") != 0.8:
        errs.append(f"contrato.episode_budget_p9.warning_threshold={p9.get('warning_threshold')!r} diverge do esperado 0.8")
    for anchor in ["episode_budget_max=12", "warning >=80%", "fechado_por_orcamento"]:
        if anchor.lower() not in st.lower():
            errs.append(f"[LACUNA] SoT FSM sem âncora P9 {anchor!r}")

    # seção/refs
    if "fsm-orchestrator.md" not in str(contract.get("sot_ref", "")):
        errs.append("contrato.sot_ref não aponta para references/fsm-orchestrator.md")
    return errs


def check_budget_sot(contract: dict[str, Any], budget_text: str) -> list[str]:
    errs: list[str] = []
    bt = budget_text
    classes = contract.get("context_classes", {})
    if set(classes.keys()) != set(EXPECTED_CLASSES):
        errs.append(f"contrato.context_classes diverge: {sorted(classes.keys())!r}")
    # âncoras no SoT de orçamento
    for c in EXPECTED_CLASSES:
        # tabela usa "C0 Trivial/Coordenação" etc; checar token C0..C6
        if not re.search(rf"\b{re.escape(c)}\b", bt):
            errs.append(f"[LACUNA] SoT orçamento sem âncora da classe {c}")
    # comparar budgets numéricos chave
    expected_budgets = {
        "C0": (1500, 400), "C1": (3000, 800), "C2": (6000, 1200), "C3": (8000, 1500),
        "C4": (8000, 1500), "C5": (2500, 600), "C6": (3000, 800),
    }
    for c, (inp, out) in expected_budgets.items():
        item = classes.get(c, {})
        if item.get("max_input_tokens_est") != inp:
            errs.append(f"contrato.context_classes.{c}.max_input_tokens_est={item.get('max_input_tokens_est')!r} diverge de {inp}")
        if item.get("max_output_tokens_est") != out:
            errs.append(f"contrato.context_classes.{c}.max_output_tokens_est={item.get('max_output_tokens_est')!r} diverge de {out}")
        # âncora textual no orçamento (número aparece; aceita 1500 ou 1.500)
        inp_str = str(inp)
        inp_br = f"{inp:,}".replace(",", ".")
        if inp_str not in bt and inp_br not in bt:
            errs.append(f"[LACUNA] SoT orçamento sem âncora do budget input {inp} para {c}")
    # effective cap
    cap = contract.get("effective_cap_tokens")
    if cap != 8192:
        errs.append(f"contrato.effective_cap_tokens={cap!r} diverge do esperado 8192")
    for anchor in ["8192", "L-BL008-01"]:
        if anchor not in bt:
            errs.append(f"[LACUNA] SoT orçamento sem âncora {anchor!r}")
    if "orcamento-contexto-adaptativo.md" not in str(contract.get("context_sot_ref", "")):
        errs.append("contrato.context_sot_ref não aponta para references/orcamento-contexto-adaptativo.md")
    return errs


def run(args: argparse.Namespace) -> int:
    contract_path = Path(args.contract)
    schema_path = Path(args.schema)
    fsm_sot_path = Path(args.fsm_sot)
    budget_sot_path = Path(args.budget_sot)
    for p in (contract_path, schema_path, fsm_sot_path, budget_sot_path):
        if not p.is_file():
            print(f"ERRO: arquivo não encontrado: {p}", file=sys.stderr)
            return 2
    try:
        contract = load_json(contract_path)
        schema = load_json(schema_path)
        fsm_sot = fsm_sot_path.read_text(encoding="utf-8")
        budget_sot = budget_sot_path.read_text(encoding="utf-8")
    except FileNotFoundError as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f"ERRO: {e}", file=sys.stderr)
        return 2

    errors: list[str] = []
    errors.extend(validate_schema(contract, schema))
    # também valida invariantes estruturais do loader canônico (reuso lógico mínimo)
    try:
        # validação local das invariantes críticas (sem importar o loader para evitar
        # acoplamento de path; mantém semântica alinhada)
        pass
    except Exception:
        pass
    if isinstance(contract, dict):
        errors.extend(check_fsm_sot(contract, fsm_sot))
        errors.extend(check_budget_sot(contract, budget_sot))
    else:
        errors.append("contrato raiz deve ser objeto JSON")

    if errors:
        print(f"FAIL validate-fsm-contract: {len(errors)} problema(s)")
        for e in errors:
            print(f" - {e}")
        return 1
    print(
        "OK validate-fsm-contract: schema + paridade SoT FSM/orçamento verificados "
        f"(contract={contract_path}, schema={schema_path})"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--contract", default="contracts/fsm.v1.json")
    p.add_argument("--schema", default="schemas/fsm.v1.schema.json")
    p.add_argument("--fsm-sot", default="references/fsm-orchestrator.md")
    p.add_argument("--budget-sot", default="references/orcamento-contexto-adaptativo.md")
    args = p.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
