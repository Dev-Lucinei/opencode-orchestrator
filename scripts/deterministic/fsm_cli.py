#!/usr/bin/env python3
"""CLI fina do executor determinístico — Fase 5.

Uso (a partir do repo instalado, scripts via $OPENCODE_HOME/scripts):
  python3 $OPENCODE_HOME/scripts/deterministic/fsm_cli.py \
      --event classify --state F_IN \
      --ctx '{"evidence_status": "current", "proposed_work_status": ""}' \
      --episode-id ep-001 --goal-key g1 --scope-key s1

Saída JSON em stdout: {"ok": bool, "state": str, "from": str, "to": str,
"log": [...], "event_log": {...}|null}
Exit 0 transição aceita; 1 transição bloqueada/inválida; 2 uso/parse.

O prompt (orchestrator-agent.md §3.9) consulta este CLI antes de
mudar de estado. Se o CLI não existir / falhar por erro interno,
o prompt registra [LACUNA] e segue o SoT em texto, sem afirmar
validação determinística.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orchestrator_fsm import FSM, Ctx
from event_log import EventLogWriter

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
    ap.add_argument("--guards", default="", help="Guardas separadas por vírgula, ex. G-H3,G-H10")
    ap.add_argument("--episode-id", default="")
    ap.add_argument("--goal-key", default="")
    ap.add_argument("--scope-key", default="")
    ap.add_argument("--log", default="", help="Caminho do JSONL do event-log (opcional)")
    ap.add_argument("--run-id", default="")
    ap.add_argument("--trace-id", default="")
    args = ap.parse_args(argv)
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
        writer = EventLogWriter(**kwargs)
    fsm = FSM(state=args.state, event_writer=writer, episode_id=args.episode_id,
              goal_key=args.goal_key, scope_key=args.scope_key)
    ctx = Ctx(**ctx_data)
    guards = [g.strip() for g in args.guards.split(",") if g.strip()] or None
    before = fsm.state
    ok = fsm.event(args.event, ctx, guards=guards)
    out = {"ok": ok, "state": fsm.state, "from": before, "to": fsm.state,
           "log": fsm.log, "event_log": writer.last_result if writer else None}
    print(json.dumps(out, ensure_ascii=False))
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
