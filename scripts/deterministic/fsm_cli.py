#!/usr/bin/env python3
"""CLI fina do executor determinístico — Fase 5.

Uso (a partir do repo instalado, scripts via $OPENCODE_HOME/scripts):
  python3 $OPENCODE_HOME/scripts/deterministic/fsm_cli.py \
      --event classify --state F_IN \
      --ctx '{"evidence_status": "current", "proposed_work_status": ""}' \
      --episode-id ep-001 --goal-key g1 --scope-key s1

Saída JSON em stdout: {"ok": bool, "state": str, "from": str, "to": str,
"log": [...], "event_log": {...}|null, "contract_source": str,
"fallback": bool, "guards_applied": [], "counters": {...},
"episode_events": int, "counters_source": str}
Exit 0 transição aceita; 1 transição bloqueada/inválida; 2 uso/parse
(guarda desconhecida incluída); 3 contrato presente mas inválido
(fail-closed, sem fallback silencioso).

O prompt (orchestrator-agent.md §3.9) consulta este CLI antes de
mudar de estado. Se o CLI não existir / falhar por erro interno,
o prompt registra [LACUNA] e segue o SoT em texto, sem afirmar
validação determinística.

Decisão D4 (issue #49, persistência entre invocações):
- Fonte canônica de contadores D4 entre invocações do fsm_cli = `ctx.counters`
  + `ctx.episode_events` passados pelo chamador via `--ctx` (round-trip). O CLI
  emite o estado pós-transição para round-trip explícito.
- `event-log.v1` é trilha de auditoria de transições, NÃO fonte de contadores D4.
- `counter-store-v1` (S14/F4, contracts/counter-store-v1.json +
  scripts/counter-store-f4.py) é store canônico de auditoria/replay de contadores,
  mas integração direta de leitura no fsm_cli é [LACUNA] declarada (mapeamento da
  chave composta episode/scope/counter -> ctx plano requer contrato). Não inventar
  integração mágica com counter-store.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orchestrator_fsm import (FSM, Ctx, DEFAULT_GUARDS, GUARD_NAMES,
                              CONTRACT_SOURCE, CONTRACT_FALLBACK, CONTRACT_LOAD_ERROR)
from event_log import EventLogWriter, resume_seq_from_log

CTX_FIELDS = {"classe_autonomia", "evidence_status", "proposed_work_status",
              "conflicting_sources", "silent_choice", "conflict_owner",
              "action_binary", "decision_key_reuse", "skill_trigger_verifiable",
              "summary_valid", "summary_present", "summary_text", "d4_counter",
              "irreversible_action", "gate_confirmed", "gate_options",
              "gate_impact", "gate_rollback", "gate_evidence", "counters",
              "episode_events", "critical_security"}

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Executor determinístico da FSM (CLI).")
    ap.add_argument("--event", required=True)
    ap.add_argument("--state", default="F_IN")
    ap.add_argument("--ctx", default="{}", help="JSON com campos de Ctx")
    ap.add_argument("--guards", default="",
                    help="Guardas separadas por vírgula; substitui o default")
    ap.add_argument("--skip-guards", action="store_true",
                    help="Opt-out explícito: não aplica as guardas default")
    ap.add_argument("--episode-id", default="")
    ap.add_argument("--goal-key", default="")
    ap.add_argument("--scope-key", default="")
    ap.add_argument("--log", default="", help="Caminho do JSONL do event-log (opcional)")
    ap.add_argument("--run-id", default="")
    ap.add_argument("--trace-id", default="")
    args = ap.parse_args(argv)
    # S1.4: contrato presente mas inválido é fail-closed (não usa fallback silencioso).
    if CONTRACT_LOAD_ERROR:
        print(json.dumps({"ok": False, "error": f"contract_invalido:{CONTRACT_LOAD_ERROR}",
                          "contract_source": CONTRACT_SOURCE}, ensure_ascii=False))
        return 3
    # S1.1/S1.2: default seguro + rejeição de nomes desconhecidos.
    if args.skip_guards:
        guards: list[str] = []
    elif args.guards.strip():
        guards = [g.strip() for g in args.guards.split(",") if g.strip()]
    else:
        guards = list(DEFAULT_GUARDS)
    unknown_guards = sorted(set(guards) - GUARD_NAMES)
    if unknown_guards:
        print(json.dumps({"ok": False, "error": f"guards_desconhecidas:{unknown_guards}"},
                         ensure_ascii=False))
        return 2
    try:
        ctx_data = json.loads(args.ctx)
    except json.JSONDecodeError as e:
        print(json.dumps({"ok": False, "error": f"ctx_json_invalido:{e}"}, ensure_ascii=False))
        return 2
    if not isinstance(ctx_data, dict):
        print(json.dumps({"ok": False, "error": "ctx deve ser objeto JSON"}, ensure_ascii=False))
        return 2
    unknown = set(ctx_data) - CTX_FIELDS
    if unknown:
        print(json.dumps({"ok": False, "error": f"campos_ctx_desconhecidos:{sorted(unknown)}"}, ensure_ascii=False))
        return 2
    writer = None
    if args.log:
        kwargs = {"episode_id": args.episode_id, "goal_key": args.goal_key,
                  "scope_key": args.scope_key, "log_path": args.log}
        if args.run_id:
            kwargs["run_id"] = args.run_id
        if args.trace_id:
            kwargs["trace_id"] = args.trace_id
        # Issue #49: ao reutilizar --run-id sobre log existente, retomar seq
        # para continuar a sequência (ou falhar fail-closed).
        if args.run_id:
            try:
                kwargs["seq"] = resume_seq_from_log(args.log, args.run_id)
            except ValueError as e:
                print(json.dumps({
                    "ok": False, "error": f"resume_seq_falhou:{e}",
                    "contract_source": CONTRACT_SOURCE, "fallback": CONTRACT_FALLBACK,
                    "event_log": None,
                }, ensure_ascii=False))
                return 1
        writer = EventLogWriter(**kwargs)
    fsm = FSM(state=args.state, event_writer=writer, episode_id=args.episode_id,
              goal_key=args.goal_key, scope_key=args.scope_key)
    ctx = Ctx(**ctx_data)
    before = fsm.state
    ok = fsm.event(args.event, ctx, guards=guards)
    out = {"ok": ok, "state": fsm.state, "from": before, "to": fsm.state,
           "log": fsm.log, "event_log": writer.last_result if writer else None,
           "contract_source": CONTRACT_SOURCE, "fallback": CONTRACT_FALLBACK,
           "guards_applied": guards,
           "counters": ctx.counters, "episode_events": ctx.episode_events,
           "counters_source": (
               "ctx_round_trip (--ctx counters+episode_events); "
               "event-log.v1=audit_only (nao fonte D4); "
               "counter-store-v1 S14/F4=canonical_audit_replay mas integracao direta no fsm_cli=[LACUNA] "
               "(mapeamento chave composta requer contrato)"
           )}
    # Issue #49: falha de append NUNCA pode resultar em ok:true.
    if writer is not None:
        lr = writer.last_result
        if not (isinstance(lr, dict) and lr.get("ok") is True):
            out["ok"] = False
            out["event_log_error"] = lr if lr is not None else {"ok": False, "error": "event_log_ausente"}
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
