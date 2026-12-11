"""Executor determinístico da FSM — alinhado a references/fsm-orchestrator.md.

Estados reais (§1/§2): F_IN, F_CTX, F_PLAN, F_ROUTE, F_EXEC, F_VAL, F_SYN
Transições reais (§2):
  F_IN -> F_CTX | F_SYN (Classe C / lacuna) | F_IN (socrático, ambígua)
  F_CTX -> F_PLAN | F_SYN
  F_PLAN -> F_ROUTE | F_EXEC
  F_ROUTE -> F_EXEC -> F_VAL
  F_VAL -> F_ROUTE (R11 redelegar 1x) | F_PLAN (replanejar) | F_SYN
Guardas G-H1..G-H10 (§4.3), precedência P0..P5 (§4.4),
contadores D4 (§3.1), teto P9 (§3.4, max=12, warning>=80%).
Fase 2: estados, transições, D4 e P9 são lidos de contracts/fsm.v1.json
via contract_loader.py. Os literais abaixo são fallback, usados só
quando o contrato não é encontrado; contract_source registra a origem.
Código próprio, sem importar scripts do repo (só o contrato JSON).
"""
from __future__ import annotations
import json
from dataclasses import dataclass, field

try:
    from contract_loader import load_fsm_contract_detailed
except ImportError:  # execução como script solto fora do pacote
    from scripts.deterministic.contract_loader import load_fsm_contract_detailed  # type: ignore

_FALLBACK_STATES = ["F_IN", "F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"]
_FALLBACK_TRANSITIONS = {
    ("F_IN", "classify"): "F_CTX",
    ("F_IN", "block_class_c"): "F_SYN",
    ("F_IN", "clarify"): "F_IN",
    ("F_CTX", "plan"): "F_PLAN",
    ("F_CTX", "block_lacuna"): "F_SYN",
    ("F_PLAN", "route"): "F_ROUTE",
    ("F_PLAN", "execute_local"): "F_EXEC",
    ("F_ROUTE", "dispatch"): "F_EXEC",
    ("F_EXEC", "validate"): "F_VAL",
    ("F_VAL", "redelegate_r11"): "F_ROUTE",
    ("F_VAL", "replan"): "F_PLAN",
    ("F_VAL", "synthesize"): "F_SYN",
    ("F_VAL", "accept"): "F_SYN",
}
_FALLBACK_D4 = {
    "retry_flaky_ambiente": {"initial": 1, "max_total": 4},
    "falha_logica_correcao": {"initial": 0, "max_before_psio": 1},
    "psio_ativacao": {"initial": 0, "max_per_episode": 1},
    "skill_ativacao": {"initial": 0, "max_per_episode": 1},
    "redelegacao_resumo_invalido": {"initial": 0, "max": 1},
    "reconciliacao_gestores": {"initial": 0, "max_cycles": 1},
}
_FALLBACK_P9_MAX = 12
_FALLBACK_GUARDS = {f"G-H{i}" for i in range(1, 11)}

# S1.1: guardas "checkable" aplicadas por default pelo CLI. G-H9/R11 fica
# fora do bloqueio default (é decisão de F_VAL/decide_fval). --guards
# explícito substitui este conjunto; --skip-guards faz opt-out explícito.
DEFAULT_GUARDS = ["G-H3", "G-H4", "G-H7", "G-H8", "G-H10"]
# Guardas dimensionais conhecidas: não bloqueiam a transição neste executor.
_DIMENSIONAL_GUARDS = {"G-H1", "G-H2", "G-H5", "G-H6"}

_CONTRACT, CONTRACT_LOAD_ERROR = load_fsm_contract_detailed()
CONTRACT_SOURCE = _CONTRACT["_contract_path"] if _CONTRACT else "fallback_hardcoded"
CONTRACT_FALLBACK = _CONTRACT is None
# Nomes canônicos de guarda (S1.2): chaves de guards do contrato ou fallback.
GUARD_NAMES = set(_CONTRACT["guards"]) if _CONTRACT else set(_FALLBACK_GUARDS)

def _transitions_from(data):
    return {(t["from"], t["event"]): t["to"] for t in data["transitions"]}

def _d4_from(data):
    out = {}
    for k, v in data["counters_d4"].items():
        out[k] = dict(v)
        # normalizar chaves de máximo para o uso interno
        if "max_total" not in out[k] and "max" in v:
            out[k]["max_total"] = v["max"]
        if "max_before_psio" not in out[k]:
            out[k]["max_before_psio"] = v.get("max_before_psio", 1)
        if "max_per_episode" not in out[k] and "max" in v:
            out[k]["max_per_episode"] = v["max"]
        if "max_cycles" not in out[k] and "max" in v:
            out[k]["max_cycles"] = v["max"]
    return out

STATES = list(_CONTRACT["states"]) if _CONTRACT else list(_FALLBACK_STATES)
TRANSITIONS = _transitions_from(_CONTRACT) if _CONTRACT else dict(_FALLBACK_TRANSITIONS)
D4 = _d4_from(_CONTRACT) if _CONTRACT else dict(_FALLBACK_D4)
P9_MAX = int(_CONTRACT["episode_budget_p9"]["max"]) if _CONTRACT else _FALLBACK_P9_MAX
P9_WARNING = float(_CONTRACT["episode_budget_p9"]["warning_threshold"]) if _CONTRACT else 0.8
PRECEDENCE = [p["id"] for p in _CONTRACT["precedence"]] if _CONTRACT else ["P0", "P1", "P2", "P3", "P4", "P5"]
# S1.5: eventos que contam para P9. None -> fallback "tudo exceto synthesize/accept".
P9_COUNTED_EVENTS = (set(_CONTRACT["episode_budget_p9"].get("counted_events", []))
                     if _CONTRACT and "counted_events" in _CONTRACT.get("episode_budget_p9", {})
                     else None)

def apply_contract(data: dict):
    """Substitui os globais por um contrato já validado (uso em testes)."""
    global STATES, TRANSITIONS, D4, P9_MAX, P9_WARNING, PRECEDENCE, CONTRACT_SOURCE
    global CONTRACT_FALLBACK, CONTRACT_LOAD_ERROR, GUARD_NAMES, P9_COUNTED_EVENTS
    STATES = list(data["states"])
    TRANSITIONS = _transitions_from(data)
    D4 = _d4_from(data)
    P9_MAX = int(data["episode_budget_p9"]["max"])
    P9_WARNING = float(data["episode_budget_p9"]["warning_threshold"])
    PRECEDENCE = [p["id"] for p in data["precedence"]]
    CONTRACT_SOURCE = data.get("_contract_path", "contract_dict")
    CONTRACT_FALLBACK = False
    CONTRACT_LOAD_ERROR = None
    GUARD_NAMES = set(data["guards"])
    P9_COUNTED_EVENTS = (set(data["episode_budget_p9"]["counted_events"])
                         if "counted_events" in data.get("episode_budget_p9", {}) else None)

@dataclass
class Ctx:
    classe_autonomia: str = "B"  # A | B | C
    evidence_status: str = "current"  # missing|current|stale|conflicting
    proposed_work_status: str = ""
    conflicting_sources: bool = False
    silent_choice: bool = False
    conflict_owner: str = ""
    action_binary: str = ""
    decision_key_reuse: bool = False  # G-H5: mesma decision_key válida
    skill_trigger_verifiable: bool = True  # G-H7
    summary_valid: bool = True  # G-H9 / R11
    summary_present: bool = True  # R11: resumo presente vs ausente
    summary_text: str = ""  # A-015: texto do resumo, se houver
    d4_counter: str = "redelegacao_resumo_invalido"
    irreversible_action: bool = False  # G-H10
    gate_confirmed: bool = False  # G-H10: options/impact/rollback/evidence
    gate_options: bool = False
    gate_impact: str = ""
    gate_rollback: str = ""
    gate_evidence: str = ""
    # contadores D4, por episode_id
    counters: dict = field(default_factory=lambda: {k: v["initial"] for k, v in D4.items()})
    # P9: eventos efetivados no episódio
    episode_events: int = 0
    # P0: segurança / dado sensível
    critical_security: bool = False

def _eval_guard_local(name: str, ctx: Ctx) -> tuple[bool, str]:
    """Fallback local, usado só se o validador do repo não estiver
    disponível. Mantido para portabilidade do protótipo fora do repo."""
    if name == "G-H3":
        if ctx.evidence_status in ("missing", "stale", "conflicting") and ctx.proposed_work_status == "done":
            return False, f"evidence_status={ctx.evidence_status} bloqueia done"
        return True, ""
    if name == "G-H4":
        if not ctx.conflicting_sources:
            return True, "not_applicable"
        if ctx.silent_choice:
            return False, "escolha silenciosa proibida em conflito material"
        if ctx.proposed_work_status and ctx.proposed_work_status != "reconciling":
            return False, "conflito exige work_status=reconciling"
        if not ctx.conflict_owner or not ctx.action_binary:
            return False, "conflict_owner ou acao binaria ausente"
        return True, ""
    if name == "G-H7":
        return (ctx.skill_trigger_verifiable, "" if ctx.skill_trigger_verifiable else "skill sem gatilho verificavel")
    if name == "G-H8":
        if ctx.counters.get("skill_ativacao", 0) >= 1:
            return False, "repeticao de skill no mesmo episode_id"
        return True, ""
    if name == "G-H9":
        return (ctx.summary_valid, "" if ctx.summary_valid else "resumo invalido -> R11")
    if name == "G-H10":
        if ctx.classe_autonomia != "C" or not ctx.irreversible_action:
            return True, "not_applicable"
        missing = []
        if not ctx.gate_options: missing.append("options")
        if not ctx.gate_impact: missing.append("impact")
        if not ctx.gate_rollback: missing.append("rollback")
        if not ctx.gate_evidence: missing.append("evidence")
        if not ctx.gate_confirmed: missing.append("gate_confirmed")
        return (not missing, f"faltam {missing}" if missing else "")
    # G-H1, G-H2, G-H5, G-H6: dimensionais, não bloqueiam transição neste executor mínimo
    if name in _DIMENSIONAL_GUARDS:
        return True, "dimensional"
    # S1.2: nome fora das guardas conhecidas nunca passa silenciosamente.
    return False, f"guarda_desconhecida:{name}"

# Guardas delegadas ao validador do repo (Fase 3). G-H7/G-H8 não estão
# em EVALUATORS do repo (G-H8 só via D4 skill_ativacao); G-H9/R11 é
# decisão de F_VAL, não bloqueio simples — ver eval_r11_repo().
_REPO_GUARDS = {"G-H3", "G-H4", "G-H10"}

def eval_guard(name: str, ctx: Ctx, use_repo: bool = True) -> tuple[bool, str]:
    """Retorna (passou, motivo). Fase 3: G-H3/G-H4/G-H10 delegam a
    scripts/validate-fsm-guards.py via repo_validators; se o repo não
    estiver disponível, usa o fallback local e marca a origem."""
    if use_repo and name in _REPO_GUARDS:
        try:
            from repo_validators import evaluate_repo_guard, ctx_to_payload
            res = evaluate_repo_guard(name, ctx_to_payload(ctx, name))
            if res.get("ok"):
                return True, f"repo:{name}:{res.get('decision', '')}"
            findings = "; ".join(f.get("message", "") for f in res.get("findings", []))
            return False, f"repo:{name}:{res.get('decision', '')}:{findings}"
        except Exception as e:  # repo ausente/inválido -> fallback local, explícito
            ok, why = _eval_guard_local(name, ctx)
            return ok, f"fallback_local:{name}:{why} (repo indisponivel: {e})"
    return _eval_guard_local(name, ctx)

def eval_r11_repo(ctx: Ctx) -> dict:
    """Decisão R11 pelo validador do repo: accept / redelegate_once / escalate.
    Retorna o dict do repo. Fallback local se o repo não estiver disponível."""
    try:
        from repo_validators import evaluate_repo_guard, ctx_to_payload
        return evaluate_repo_guard("R11", ctx_to_payload(ctx, "R11"))
    except Exception as e:
        n = ctx.counters.get("redelegacao_resumo_invalido", 0)
        if ctx.summary_present and ctx.summary_valid:
            return {"ok": True, "guard": "R11", "decision": "accept", "findings": [], "fallback_local": True, "error": str(e)}
        if n >= 1:
            return {"ok": False, "guard": "R11", "decision": "escalate", "findings": [], "fallback_local": True, "error": str(e)}
        return {"ok": True, "guard": "R11", "decision": "redelegate_once", "findings": [], "fallback_local": True, "error": str(e)}

def p9_state(events: int, p9_max: int | None = None, warning: float | None = None) -> str:
    m = P9_MAX if p9_max is None else p9_max
    w = P9_WARNING if warning is None else warning
    if events >= m:
        return "fechado_por_orcamento"
    if events >= w * m:
        return "warning"
    return "ok"

# O contrato usa "redelegacao_r11"; a transição da FSM usa "redelegate_r11".
_P9_EVENT_ALIASES = {"redelegate_r11": "redelegacao_r11"}

def count_p9_event(ctx: Ctx, kind: str, counted_events: set[str] | None = None,
                   p9_max: int | None = None, warning: float | None = None) -> bool:
    """Soma +1 por evento efetivado (§3.4). Retorna False se já fechado.

    S1.5: ``kind`` deixa de ser ignorado. Se ``counted_events`` for dado
    (ex.: ``counted_events`` do contrato), só incrementa quando ``kind``
    está no conjunto. Se for ``None`` (contrato ausente), usa o fallback
    documentado: incrementa tudo exceto ``synthesize``/``accept``.
    """
    if p9_state(ctx.episode_events, p9_max, warning) == "fechado_por_orcamento":
        return False
    counted = (kind not in ("synthesize", "accept")) if counted_events is None else (kind in counted_events)
    if counted:
        ctx.episode_events += 1
    return True

@dataclass
class FSM:
    state: str = "F_IN"
    log: list = field(default_factory=list)
    contract: dict | None = None  # se dado, transições/P9 vêm dele, não do global
    # Fase 4: persistência do event-log (opcional, fail-open)
    event_writer: object | None = None  # EventLogWriter de event_log.py
    episode_id: str = ""
    goal_key: str = ""
    scope_key: str = ""

    def __post_init__(self):
        if self.contract is not None:
            self._transitions = _transitions_from(self.contract)
            self._p9_max = int(self.contract["episode_budget_p9"]["max"])
            self._p9_warning = float(self.contract["episode_budget_p9"]["warning_threshold"])
            p9cfg = self.contract.get("episode_budget_p9", {})
            self._p9_counted = set(p9cfg["counted_events"]) if "counted_events" in p9cfg else None
            self._d4 = _d4_from(self.contract)
        else:
            self._transitions = TRANSITIONS
            self._p9_max = P9_MAX
            self._p9_warning = P9_WARNING
            self._p9_counted = P9_COUNTED_EVENTS
            self._d4 = D4

    def _d4_max(self, counter: str) -> int:
        cfg = self._d4.get(counter, {})
        for key in ("max_total", "max", "max_per_episode", "max_cycles"):
            if key in cfg:
                return int(cfg[key])
        return 1

    def event(self, name: str, ctx: Ctx, guards: list[str] | None = None) -> bool:
        # P0 (§4.4): crítico/segurança vence qualquer transição -> F_SYN bloqueado
        if ctx.critical_security:
            self._record(name, self.state, "F_SYN", "P0", error="P0_critico_seguranca")
            self.state = "F_SYN"
            return False
        # P9: episódio fechado por orçamento -> só F_SYN
        if p9_state(ctx.episode_events, self._p9_max, self._p9_warning) == "fechado_por_orcamento" and name not in ("synthesize", "accept"):
            self._record(name, self.state, self.state, "P9", error="fechado_por_orcamento")
            return False
        key = (self.state, name)
        if key not in self._transitions:
            self._record(name, self.state, self.state, None, error=f"transicao_invalida:{key}")
            return False
        for g in (guards or []):
            # S1.2: nome desconhecido nunca passa (erro estruturado e explícito).
            if g not in GUARD_NAMES:
                self._record(name, self.state, self.state, g, error=f"guarda_desconhecida:{g}")
                return False
            ok, why = eval_guard(g, ctx)
            if not ok:
                self._record(name, self.state, self.state, g, error=f"guarda_bloqueada:{g}:{why}")
                return False
        # D4 (§3.1): limite de redelegação por resumo inválido (max 1).
        if name == "redelegate_r11":
            counter = "redelegacao_resumo_invalido"
            if ctx.counters.get(counter, 0) >= self._d4_max(counter):
                self._record(name, self.state, self.state, "D4",
                             error=f"D4_{counter}_esgotado")
                return False
            ctx.counters[counter] = ctx.counters.get(counter, 0) + 1
        dest = self._transitions[key]
        self._record(name, self.state, dest, None)
        self.state = dest
        # P9 (§3.4): eventos efetivados contam no ctx apenas em transição aceita.
        kind = _P9_EVENT_ALIASES.get(name, name)
        count_p9_event(ctx, kind, counted_events=self._p9_counted,
                       p9_max=self._p9_max, warning=self._p9_warning)
        return True

    def _record(self, event, frm, to, prec, error=None):
        entry = {"event": event, "from": frm, "to": to, "precedence": prec, "error": error}
        self.log.append(entry)
        # Fase 4, fail-open: falha no log não bloqueia a transição
        if self.event_writer is not None:
            try:
                res = self.event_writer.write(event=event, frm=frm, to=to, precedence=prec,
                                              error=error, episode_events=None,
                                              event_type="fsm.guard_blocked" if error else "fsm.transition",
                                              severity="warn" if error else "info")
                if not res.get("ok"):
                    entry["event_log_error"] = res.get("error")
            except Exception as e:  # noqa: BLE001 - observabilidade não bloqueia
                entry["event_log_error"] = str(e)

    def persist_log(self, log_path=None) -> list[dict]:
        """Reescreve o log em memória como eventos event-log.v1.
        Útil para replay: cada entrada ganha event_id determinístico
        fsm-<run_id>-<seq>. Retorna os resultados do append."""
        from event_log import EventLogWriter, fsm_log_to_events, append_event
        writer = self.event_writer
        if writer is None:
            writer = EventLogWriter(episode_id=self.episode_id, goal_key=self.goal_key,
                                    scope_key=self.scope_key, log_path=log_path)
            self.event_writer = writer
        events = fsm_log_to_events(self.log, run_id=writer.run_id, trace_id=writer.trace_id,
                                   episode_id=self.episode_id or writer.episode_id,
                                   goal_key=self.goal_key, scope_key=self.scope_key)
        return [append_event(ev, log_path=log_path or writer.log_path) for ev in events]

    def to_jsonl(self) -> str:
        return "\n".join(json.dumps(x, ensure_ascii=False) for x in self.log)

def decide_fval(ctx: Ctx) -> str:
    """Decisão F_VAL seguindo precedência P0..P5 (§4.4), em ordem."""
    if ctx.critical_security:
        return "P0_bloquear_escalar"
    if ctx.classe_autonomia == "C" and ctx.irreversible_action and not ctx.gate_confirmed:
        return "P1_parar_gate_classe_c"
    if ctx.conflicting_sources:
        return "P4_reconciliar_ou_arbiter"
    if not ctx.summary_valid:
        # R11 / G-H9: redelegar 1x, persistindo escalar
        if ctx.counters.get("redelegacao_resumo_invalido", 0) >= 1:
            return "R11_escalar"
        return "R11_redelegar_1x"
    return "aceitar_ou_sintetizar"
