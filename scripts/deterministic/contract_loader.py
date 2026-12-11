"""Carregador do contrato executável da FSM — Fase 2.

Fonte canônica: contracts/fsm.v1.json (schema: schemas/fsm.v1.schema.json).
SoT normativo continua sendo references/fsm-orchestrator.md em texto;
em conflito, o SoT prevalece e registra-se [LACUNA].

Regras de carregamento (fail-closed para caminho explícito):
- caminho explícito inexistente -> FileNotFoundError
- JSON inválido / contrato incompleto -> ValueError
- caminho automático não encontrado -> None (o executor usa os
  literais de fallback e marca contract_source="fallback_hardcoded")
- ``load_fsm_contract_detailed`` distingue ausente (fallback permitido)
  de presente-mas-inválido (fail-closed, erro estruturado em S1.4).
"""
from __future__ import annotations
import json, os
from pathlib import Path

CONTRACT_FILENAME = "fsm.v1.json"
REQUIRED_TOP = {"schema_version", "states", "transitions", "guards",
                "precedence", "counters_d4", "episode_budget_p9",
                "context_classes", "effective_cap_tokens"}
REQUIRED_GUARDS = {f"G-H{i}" for i in range(1, 11)}
REQUIRED_PRECEDENCE = ["P0", "P1", "P2", "P3", "P4", "P5"]
REQUIRED_CLASSES = {f"C{i}" for i in range(7)}
REQUIRED_D4 = {"retry_flaky_ambiente", "falha_logica_correcao", "psio_ativacao",
               "skill_ativacao", "redelegacao_resumo_invalido", "reconciliacao_gestores"}

def resolve_fsm_contract_path(explicit: str | Path | None = None) -> Path | None:
    if explicit:
        return Path(explicit)
    env = os.environ.get("FSM_CONTRACT_PATH")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    # scripts/deterministic/ -> repo root = parents[2]
    # também funciona se o pacote estiver em outro lugar do repo
    for parent in here.parents:
        cand = parent / "contracts" / CONTRACT_FILENAME
        if cand.is_file():
            return cand
    return None

def validate_fsm_contract(data: dict) -> list[str]:
    errs = []
    if not isinstance(data, dict):
        return ["contrato deve ser objeto JSON"]
    if data.get("schema_version") != "fsm.v1":
        errs.append(f"schema_version deve ser 'fsm.v1', recebido {data.get('schema_version')!r}")
    missing = REQUIRED_TOP - set(data)
    if missing:
        errs.append(f"campos ausentes: {sorted(missing)}")
        return errs
    states = data["states"]
    if not isinstance(states, list) or set(states) != {"F_IN", "F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"}:
        errs.append(f"states devem ser exatamente os 7 estados F_IN..F_SYN, recebido {states!r}")
    seen = set()
    for i, t in enumerate(data["transitions"]):
        if not isinstance(t, dict) or not {"from", "event", "to"} <= set(t):
            errs.append(f"transitions[{i}] incompleta: {t!r}"); continue
        if t["from"] not in states or t["to"] not in states:
            errs.append(f"transitions[{i}] usa estado desconhecido: {t!r}")
        key = (t["from"], t["event"])
        if key in seen:
            errs.append(f"transitions duplicada: {key}")
        seen.add(key)
    guards = data["guards"]
    if set(guards) != REQUIRED_GUARDS:
        errs.append(f"guards devem ser G-H1..G-H10, recebido {sorted(guards)}")
    prec = [p["id"] for p in data["precedence"]] if isinstance(data["precedence"], list) else []
    if prec != REQUIRED_PRECEDENCE:
        errs.append(f"precedence deve ser {REQUIRED_PRECEDENCE}, recebido {prec}")
    if set(data["counters_d4"]) != REQUIRED_D4:
        errs.append(f"counters_d4 incompletos: {sorted(data['counters_d4'])}")
    p9 = data["episode_budget_p9"]
    if not isinstance(p9.get("max"), int) or p9["max"] < 1:
        errs.append("episode_budget_p9.max deve ser inteiro >= 1")
    if not (0 < float(p9.get("warning_threshold", 0)) < 1):
        errs.append("episode_budget_p9.warning_threshold deve estar entre 0 e 1")
    if set(data["context_classes"]) != REQUIRED_CLASSES:
        errs.append(f"context_classes devem ser C0..C6, recebido {sorted(data['context_classes'])}")
    for cls, v in data["context_classes"].items():
        if not isinstance(v.get("max_input_tokens_est"), int) or v["max_input_tokens_est"] < 0:
            errs.append(f"context_classes.{cls}.max_input_tokens_est invalido")
        if not isinstance(v.get("max_output_tokens_est"), int) or v["max_output_tokens_est"] < 0:
            errs.append(f"context_classes.{cls}.max_output_tokens_est invalido")
    if not isinstance(data["effective_cap_tokens"], int) or data["effective_cap_tokens"] < 1:
        errs.append("effective_cap_tokens deve ser inteiro >= 1")
    return errs

LAST_LOAD_ERROR: str | None = None

def load_fsm_contract_detailed(path: str | Path | None = None) -> tuple[dict | None, str | None]:
    """Carrega o contrato expondo a distinção fail-closed (S1.4).

    Retorna (data, erro):
    - (dict, None): contrato presente e válido.
    - (None, None): contrato ausente -> fallback hardcoded é permitido.
    - (None, str): contrato presente mas inválido (JSON quebrado ou falha
      de validação estrutural) -> quem chama deve fail-closed, sem fallback
      silencioso.

    Também atualiza ``LAST_LOAD_ERROR`` para chamadores que só querem o
    último erro.
    """
    global LAST_LOAD_ERROR
    p = resolve_fsm_contract_path(path)
    if p is None or not p.is_file():
        LAST_LOAD_ERROR = None
        return None, None
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError as e:
        LAST_LOAD_ERROR = f"contrato FSM ilegivel em {p}: {e}"
        return None, LAST_LOAD_ERROR
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        LAST_LOAD_ERROR = f"contrato FSM com JSON invalido em {p}: {e}"
        return None, LAST_LOAD_ERROR
    try:
        errs = validate_fsm_contract(data)
    except Exception as e:  # noqa: BLE001 - validação inesperada é fail-closed
        LAST_LOAD_ERROR = f"contrato FSM falha de validacao em {p}: {e}"
        return None, LAST_LOAD_ERROR
    if errs:
        LAST_LOAD_ERROR = f"contrato FSM invalido em {p}: " + "; ".join(errs)
        return None, LAST_LOAD_ERROR
    data["_contract_path"] = str(p)
    LAST_LOAD_ERROR = None
    return data, None

def load_fsm_contract(path: str | Path | None = None) -> dict:
    """Carrega e valida. Caminho explícito ausente -> FileNotFoundError.
    Caminho automático ausente -> FileNotFoundError também; quem chama
    decide se usa fallback (ver load_fsm_contract_or_none)."""
    data, err = load_fsm_contract_detailed(path)
    if data is not None:
        return data
    p = resolve_fsm_contract_path(path)
    if p is None:
        raise FileNotFoundError("contracts/fsm.v1.json nao encontrado (defina FSM_CONTRACT_PATH ou passe o caminho)")
    if not p.is_file():
        raise FileNotFoundError(f"contrato FSM nao encontrado: {p}")
    raise ValueError(err or f"contrato FSM invalido em {p}")

def load_fsm_contract_or_none(path: str | Path | None = None) -> dict | None:
    try:
        return load_fsm_contract(path)
    except (FileNotFoundError, ValueError):
        return None
