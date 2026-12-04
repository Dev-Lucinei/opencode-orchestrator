#!/usr/bin/env python3
"""Avaliador/validador determinístico mínimo de guardas e contadores FSM (S4).

Camada executável mínima subordinada ao SoT textual:
- `references/fsm-orchestrator.md` (§1.1, §3, §3.1, §3.2, §4.3, §4.4)
- `references/contrato-resumo-subagentes.md` (R11, A-015)

Não é engine runtime completa nem dupla fonte de verdade. Em caso de divergência,
prevalece o SoT textual e deve-se registrar `[LACUNA]`.

Uso:
  python3 scripts/validate-fsm-guards.py --input caso.json
  python3 scripts/validate-fsm-guards.py --input - < caso.json

Entrada JSON (objeto) com campo `guard`:
  R11, D4, G-H3, G-H4, G-H10, FAST_PATH, A-015

Saída: JSON determinístico com `ok`, `guard`, `decision`, `findings`, `sot_ref`.
Exit 0 quando ok=true; 1 quando ok=false; 2 em erro de uso/parse.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SOT_FSM = "references/fsm-orchestrator.md"
SOT_DP4 = "references/contrato-resumo-subagentes.md"

D4_COUNTERS: dict[str, dict[str, Any]] = {
    # SoT: fsm-orchestrator.md §3.1
    "retry_flaky_ambiente": {
        "initial": 1,
        "max_total": 4,  # 3 retries além da inicial
        "exhaustion": "blocked_or_partial_with_diagnosis",
        "sot": f"{SOT_FSM} §3.1",
    },
    "falha_logica_correcao": {
        "initial": 0,
        "max_corrections_before_psio": 1,
        "psio_on_second_similar_or_blind_retry": True,
        "exhaustion": "psio_then_decision",
        "sot": f"{SOT_FSM} §3.1,§3.2,§4.4/P3",
    },
    "psio_ativacao": {
        "initial": 0,
        "max_per_episode": 1,
        "exhaustion": "blocked_lacuna_or_escalate",
        "sot": f"{SOT_FSM} §3.1,§4.4/P3",
    },
    "skill_ativacao": {
        "initial": 0,
        "max_per_episode": 1,
        "exhaustion": "block_repetition_require_new_episode_or_escalate",
        "sot": f"{SOT_FSM} §3.1,§4.3/G-H8",
    },
    "redelegacao_resumo_invalido": {
        "initial": 0,
        "max": 1,
        "exhaustion": "escalate_user_with_contract_evidence",
        "sot": f"{SOT_FSM} §3.1,§4.3/G-H9; {SOT_DP4} R11",
    },
    "reconciliacao_gestores": {
        "initial": 0,
        "max_cycles_before_escalation": 1,
        "exhaustion": "follow_p4_p5_or_escalate",
        "sot": f"{SOT_FSM} §3.1,§4.4/P4-P5",
    },
}

FAST_PATH_PRECONDITIONS = [
    "class_c0_c2",
    "no_gate_class_c",
    "no_critical_semantic_ambiguity",
    "no_gh4_conflict",
    "no_external_send_or_web_bridge",
    "no_formal_state_change",
    "evidence_verifiable_or_obtainable_locally",
]


def _finding(code: str, msg: str, severity: str = "ERROR") -> dict[str, str]:
    return {"code": code, "severity": severity, "message": msg}


def _result(
    ok: bool,
    guard: str,
    decision: str,
    findings: list[dict[str, str]],
    sot_ref: str,
    **extra: Any,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "ok": ok,
        "guard": guard,
        "decision": decision,
        "findings": findings,
        "sot_ref": sot_ref,
    }
    out.update(extra)
    return out


def _is_nonempty_str(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _has_evidence_ref(ev: Any) -> bool:
    if not _is_nonempty_str(ev):
        return False
    s = str(ev)
    return bool(re.search(r"\b(file:|cmd:|event:|mcp:|test:)", s))


def eval_gh3(payload: dict[str, Any]) -> dict[str, Any]:
    """G-H3: evidência missing/stale/conflicting bloqueia done."""
    sot = f"{SOT_FSM} §4.3/G-H3"
    evidence_status = str(payload.get("evidence_status", "")).strip().lower()
    proposed = str(payload.get("proposed_work_status", "")).strip().lower()
    allowed = {"missing", "current", "stale", "conflicting"}
    findings: list[dict[str, str]] = []
    if evidence_status not in allowed:
        findings.append(_finding("G-H3-INPUT", f"evidence_status inválido: {evidence_status!r}"))
        return _result(False, "G-H3", "invalid_input", findings, sot)
    if evidence_status in {"missing", "stale", "conflicting"} and proposed == "done":
        findings.append(
            _finding(
                "G-H3-BLOCK",
                f"evidence_status={evidence_status} bloqueia work_status=done; usar blocked/partial/reconciling conforme caso",
            )
        )
        return _result(False, "G-H3", "block_done", findings, sot, evidence_status=evidence_status)
    return _result(True, "G-H3", "allow", findings, sot, evidence_status=evidence_status)


def eval_gh4(payload: dict[str, Any]) -> dict[str, Any]:
    """G-H4: conflito material => reconciling, sem escolha silenciosa."""
    sot = f"{SOT_FSM} §4.3/G-H4"
    conflicting = bool(payload.get("conflicting_sources"))
    proposed = str(payload.get("proposed_work_status", "")).strip().lower()
    silent_choice = bool(payload.get("silent_choice", False))
    has_conflict_owner = _is_nonempty_str(payload.get("conflict_owner"))
    has_action_binary = _is_nonempty_str(payload.get("action_binary"))
    findings: list[dict[str, str]] = []
    if not conflicting:
        return _result(True, "G-H4", "not_applicable", findings, sot)
    if silent_choice:
        findings.append(_finding("G-H4-SILENT", "escolha silenciosa proibida em conflito material"))
    if proposed and proposed != "reconciling":
        findings.append(
            _finding(
                "G-H4-STATUS",
                f"conflito material exige work_status=reconciling (recebido: {proposed!r})",
            )
        )
    if not has_conflict_owner:
        findings.append(_finding("G-H4-OWNER", "conflict_owner ausente; usar responsável ou [LACUNA]"))
    if not has_action_binary:
        findings.append(_finding("G-H4-ACTION", "ação binária de resolução ausente"))
    ok = not any(f["severity"] == "ERROR" and f["code"] in {"G-H4-SILENT", "G-H4-STATUS"} for f in findings)
    # owner/action ausentes são lacunas operacionais graves; tratamos como inválido para decisão determinística.
    if not has_conflict_owner or not has_action_binary:
        ok = False
    decision = "reconciling_required" if ok else "invalid_or_blocked"
    if silent_choice or (proposed and proposed != "reconciling"):
        decision = "block_silent_choice"
    return _result(ok, "G-H4", decision, findings, sot, evidence_status="conflicting")


def eval_gh10(payload: dict[str, Any]) -> dict[str, Any]:
    """G-H10: Classe C para antes de ação irreversível sem gate."""
    sot = f"{SOT_FSM} §4.3/G-H10"
    cls = str(payload.get("classe_autonomia", "")).strip().upper()
    irreversible = bool(payload.get("irreversible_action", False))
    gate_confirmed = bool(payload.get("gate_confirmed", False))
    has_options = bool(payload.get("options"))
    has_impact = _is_nonempty_str(payload.get("impact"))
    has_rollback = _is_nonempty_str(payload.get("rollback"))
    has_evidence = _is_nonempty_str(payload.get("evidence")) or bool(payload.get("evidence_refs"))
    findings: list[dict[str, str]] = []
    if cls != "C":
        return _result(True, "G-H10", "not_applicable", findings, sot, classe_autonomia=cls)
    if not irreversible:
        return _result(True, "G-H10", "allow_non_irreversible", findings, sot, classe_autonomia=cls)
    missing = []
    if not has_options:
        missing.append("options")
    if not has_impact:
        missing.append("impact")
    if not has_rollback:
        missing.append("rollback")
    if not has_evidence:
        missing.append("evidence")
    if not gate_confirmed:
        missing.append("gate_confirmed")
    if missing:
        findings.append(
            _finding(
                "G-H10-BLOCK",
                "Classe C com ação irreversível requer parada/gate: faltam " + ", ".join(missing),
            )
        )
        return _result(False, "G-H10", "block_pending_gate", findings, sot, missing=missing)
    return _result(True, "G-H10", "allow_with_confirmed_gate", findings, sot)


def eval_r11(payload: dict[str, Any]) -> dict[str, Any]:
    """R11: resumo ausente/inválido => redelegar 1x; persistindo => escalar."""
    sot = f"{SOT_DP4} R11; {SOT_FSM} §3.1,§4.3/G-H9"
    findings: list[dict[str, str]] = []
    summary_present = bool(payload.get("summary_present", False))
    summary_valid = bool(payload.get("summary_valid", False))
    if not summary_present:
        summary_valid = False
    try:
        redelegacoes = int(payload.get("redelegacao_resumo_invalido", 0))
    except (TypeError, ValueError):
        findings.append(_finding("R11-INPUT", "redelegacao_resumo_invalido deve ser inteiro >= 0"))
        return _result(False, "R11", "invalid_input", findings, sot)
    if redelegacoes < 0:
        findings.append(_finding("R11-INPUT", "redelegacao_resumo_invalido deve ser >= 0"))
        return _result(False, "R11", "invalid_input", findings, sot)

    if summary_present and summary_valid:
        return _result(True, "R11", "accept", findings, sot, redelegacao_resumo_invalido=redelegacoes)

    # resumo ausente/inválido
    if redelegacoes >= 1:
        findings.append(
            _finding(
                "R11-ESCALATE",
                "resumo ausente/inválido após 1 re-delegação; escalar ao usuário com evidência da falha de contrato",
            )
        )
        return _result(False, "R11", "escalate", findings, sot, redelegacao_resumo_invalido=redelegacoes)
    findings.append(
        _finding(
            "R11-REDELEGATE",
            "resumo ausente/inválido; re-delegar 1x pedindo correção (R11, separado de retry técnico/skill/PSIO)",
        )
    )
    return _result(True, "R11", "redelegate_once", findings, sot, redelegacao_resumo_invalido=redelegacoes)


def eval_d4(payload: dict[str, Any]) -> dict[str, Any]:
    """D4: contadores/retry/PSIO/redelegação - decisão determinística por contador."""
    sot = f"{SOT_FSM} §3.1"
    findings: list[dict[str, str]] = []
    counter = str(payload.get("counter", "")).strip()
    if counter not in D4_COUNTERS:
        findings.append(_finding("D4-INPUT", f"counter desconhecido: {counter!r}"))
        return _result(False, "D4", "invalid_input", findings, sot, allowed=sorted(D4_COUNTERS.keys()))

    spec = D4_COUNTERS[counter]
    # current = valor atual do contador antes do evento avaliado
    try:
        current = int(payload.get("current", spec.get("initial", 0)))
    except (TypeError, ValueError):
        findings.append(_finding("D4-INPUT", "current deve ser inteiro"))
        return _result(False, "D4", "invalid_input", findings, sot, counter=counter)
    episode_same = bool(payload.get("same_episode", True))
    new_episode = bool(payload.get("new_episode", False))
    effective_same_episode = episode_same and not new_episode

    if counter == "retry_flaky_ambiente":
        max_total = spec["max_total"]
        # current is total attempts so far including initial; next attempt would be current+1
        next_attempt = int(payload.get("next_attempt", current + 1))
        if next_attempt > max_total:
            findings.append(
                _finding(
                    "D4-RETRY-EXHAUSTED",
                    f"retry_flaky_ambiente excede máximo: next_attempt={next_attempt} > max_total={max_total}",
                )
            )
            return _result(False, "D4", "blocked_or_partial_with_diagnosis", findings, sot, counter=counter)
        return _result(True, "D4", "allow_retry_with_diagnosis", findings, sot, counter=counter, next_attempt=next_attempt)

    if counter == "falha_logica_correcao":
        similar = bool(payload.get("similar_logic_failure", False))
        blind_retry = bool(payload.get("blind_retry", False))
        correction_count = current
        if correction_count >= 1 and (similar or blind_retry):
            findings.append(_finding("D4-PSIO", "2ª falha lógica similar/retry cego: acionar PSIO em F_VAL antes de §3.8"))
            return _result(True, "D4", "require_psio", findings, sot, counter=counter)
        if correction_count >= 2:
            findings.append(_finding("D4-PSIO", "contador de correções lógicas excede limite sem PSIO"))
            return _result(False, "D4", "require_psio", findings, sot, counter=counter)
        return _result(True, "D4", "allow_directed_correction", findings, sot, counter=counter)

    if counter in {"psio_ativacao", "skill_ativacao"}:
        max_per_episode = spec["max_per_episode"]
        if effective_same_episode and current >= max_per_episode:
            findings.append(
                _finding(
                    "D4-SKILL-EPISODE",
                    f"{counter}: máximo {max_per_episode}/episódio atingido no mesmo episode_id; exigir novo episódio ou escalar",
                )
            )
            return _result(False, "D4", "block_repeat_same_episode", findings, sot, counter=counter)
        return _result(True, "D4", "allow_activation", findings, sot, counter=counter)

    if counter == "redelegacao_resumo_invalido":
        if current >= spec["max"]:
            findings.append(_finding("D4-R11-EXHAUSTED", "redelegação R11 já esgotada; escalar ao usuário"))
            return _result(False, "D4", "escalate", findings, sot, counter=counter)
        return _result(True, "D4", "allow_redelegate_once", findings, sot, counter=counter)

    if counter == "reconciliacao_gestores":
        if current >= spec["max_cycles_before_escalation"]:
            findings.append(_finding("D4-RECON", "ciclo de reconciliação esgotado; seguir P4/P5/escalonamento"))
            return _result(True, "D4", "escalate_per_p4_p5", findings, sot, counter=counter)
        return _result(True, "D4", "allow_reconciliation_cycle", findings, sot, counter=counter)

    findings.append(_finding("D4-UNHANDLED", f"contador sem avaliador específico: {counter}"))
    return _result(False, "D4", "unhandled", findings, sot, counter=counter)


def eval_fast_path(payload: dict[str, Any]) -> dict[str, Any]:
    """Fast-path inválido quando qualquer pré-condição obrigatória falha (FSM §1.1)."""
    sot = f"{SOT_FSM} §1.1; references/orcamento-contexto-adaptativo.md §3.1"
    findings: list[dict[str, str]] = []
    requested = bool(payload.get("fast_path_requested", True))
    if not requested:
        return _result(True, "FAST_PATH", "not_requested", findings, sot)

    # Coletar precondições: aceitar booleans explícitos; default conservador = False/unknown.
    pre = payload.get("preconditions", {}) if isinstance(payload.get("preconditions"), dict) else {}
    def get_bool(name: str, default: Any = None) -> Any:
        if name in payload:
            return payload[name]
        if name in pre:
            return pre[name]
        return default

    ctx_class = str(get_bool("context_class", "UNKNOWN")).strip().upper()
    class_ok = ctx_class in {"C0", "C1", "C2"}
    checks = {
        "class_c0_c2": class_ok,
        "no_gate_class_c": bool(get_bool("no_gate_class_c", False)),
        "no_critical_semantic_ambiguity": bool(get_bool("no_critical_semantic_ambiguity", False)),
        "no_gh4_conflict": bool(get_bool("no_gh4_conflict", False)),
        "no_external_send_or_web_bridge": bool(get_bool("no_external_send_or_web_bridge", False)),
        "no_formal_state_change": bool(get_bool("no_formal_state_change", False)),
        "evidence_verifiable_or_obtainable_locally": bool(
            get_bool("evidence_verifiable_or_obtainable_locally", False)
        ),
    }

    failed = [k for k in FAST_PATH_PRECONDITIONS if not checks.get(k, False)]
    if not class_ok:
        findings.append(_finding("FAST-PATH-CLASS", f"context_class={ctx_class!r} não elegível para fast-path (requer C0-C2)"))
    for name in failed:
        if name == "class_c0_c2":
            continue
        findings.append(_finding("FAST-PATH-PRE", f"pré-condição fast-path falhou: {name}"))

    if failed:
        findings.append(
            _finding(
                "FAST-PATH-FALLBACK",
                "fast-path inválido: usar fluxo completo ou bloqueio apropriado; fast-path não dispensa A/B/C, restrições, gates e evidência",
            )
        )
        return _result(
            False,
            "FAST_PATH",
            "fallback_full_flow",
            findings,
            sot,
            failed_preconditions=failed,
            context_class=ctx_class,
        )
    return _result(True, "FAST_PATH", "allow_fast_path", findings, sot, context_class=ctx_class)


def eval_a015(payload: dict[str, Any]) -> dict[str, Any]:
    """A-015: evidência externa não validada não sustenta done sem confirmação local."""
    sot = f"{SOT_DP4} A-015; {SOT_FSM} §4.4/P5"
    findings: list[dict[str, str]] = []
    status = str(payload.get("status", "")).strip().lower()
    text = payload.get("summary_text")
    if isinstance(text, str):
        has_externa_nv = bool(re.search(r"externa_nao_validada", text, re.I))
        has_confirmada = bool(
            re.search(r"confirmada_localmente|validad[ao](?:_|\s+)localmente", text, re.I)
        )
    else:
        has_externa_nv = bool(payload.get("has_externa_nao_validada", False))
        has_confirmada = bool(payload.get("has_confirmada_localmente", False))

    if has_externa_nv and status == "done" and not has_confirmada:
        findings.append(
            _finding(
                "A-015",
                "evidência externa marcada como externa_nao_validada não pode sustentar status=done sem confirmada_localmente/validação local registrada (heurístico; [LACUNA processual])",
            )
        )
        return _result(False, "A-015", "block_done_unvalidated_external", findings, sot)
    return _result(True, "A-015", "allow", findings, sot)


EVALUATORS = {
    "R11": eval_r11,
    "D4": eval_d4,
    "G-H3": eval_gh3,
    "G-H4": eval_gh4,
    "G-H10": eval_gh10,
    "FAST_PATH": eval_fast_path,
    "A-015": eval_a015,
}


def evaluate(payload: dict[str, Any]) -> dict[str, Any]:
    guard = str(payload.get("guard", "")).strip().upper()
    # normalize aliases
    alias = {
        "GH3": "G-H3",
        "GH4": "G-H4",
        "GH10": "G-H10",
        "FAST-PATH": "FAST_PATH",
        "FASTPATH": "FAST_PATH",
        "A015": "A-015",
    }
    guard = alias.get(guard, guard)
    fn = EVALUATORS.get(guard)
    if not fn:
        return _result(
            False,
            guard or "<missing>",
            "invalid_input",
            [_finding("GUARD-INPUT", f"guard desconhecido: {guard!r}")],
            f"{SOT_FSM}; {SOT_DP4}",
            allowed_guards=sorted(EVALUATORS.keys()),
        )
    return fn(payload)


def _load_input(path: str) -> dict[str, Any]:
    raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("entrada JSON deve ser objeto")
    return data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Valida guardas/contadores FSM mínimos (S4).")
    ap.add_argument("--input", required=True, help="Arquivo JSON ou '-' para stdin")
    ap.add_argument("--pretty", action="store_true", help="JSON indentado")
    args = ap.parse_args(argv)
    try:
        payload = _load_input(args.input)
    except Exception as e:  # deterministic usage/parse error
        print(json.dumps({"ok": False, "error": f"input_error: {e}"}, ensure_ascii=False))
        return 2
    res = evaluate(payload)
    print(json.dumps(res, ensure_ascii=False, indent=2 if args.pretty else None, sort_keys=True))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
