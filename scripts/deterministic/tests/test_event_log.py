"""Testes da Fase 4 — event-log JSONL via scripts do repo.

Cobertura:
- build_event gera evento event-log.v1 válido (validate-event-log strict).
- append via append-event-log.py escreve 1 linha, idempotência por
  event_id rejeita duplicata, dry-run não escreve.
- FSM com EventLogWriter persiste as 6 transições do caminho feliz;
  cada linha valida no repo e carrega run_id/trace_id/episode_id.
- FSM sem writer continua funcionando só em memória.
- Fail-open: log_path inválido não bloqueia a transição.
"""
import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from event_log import build_event, validate_event_local, append_event, EventLogWriter, fsm_log_to_events
from orchestrator_fsm import FSM, Ctx

RUN, TRACE, EP = "run1234567890abcd", "trace1234567890ab", "ep-001"

def _read_lines(p):
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]

class TestBuildEvent(unittest.TestCase):
    def test_evento_valido_no_schema_do_repo(self):
        ev = build_event(run_id=RUN, trace_id=TRACE, episode_id=EP, goal_key="g1",
                         scope_key="s1", event="classify", frm="F_IN", to="F_CTX")
        self.assertEqual(validate_event_local(ev), [])
        self.assertEqual(ev["payload"]["run_id"], RUN)
        self.assertEqual(ev["payload"]["trace_id"], TRACE)
        self.assertEqual(ev["payload"]["episode_id"], EP)
        self.assertEqual(ev["payload"]["goal_key"], "g1")
        self.assertEqual(ev["correlation_id"], TRACE)
        self.assertEqual(ev["entity"], {"kind": "fsm", "id": "s1"})

    def test_evento_invalido_rejeitado_pelo_validador(self):
        ev = build_event(run_id=RUN, trace_id=TRACE, episode_id=EP, event="x", frm="F_IN", to="F_CTX")
        del ev["payload"]
        self.assertTrue(validate_event_local(ev))

class TestAppend(unittest.TestCase):
    def test_append_dryrun_e_idempotencia(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "event-log.v1.jsonl"
            ev = build_event(run_id=RUN, trace_id=TRACE, episode_id=EP, event="classify",
                             frm="F_IN", to="F_CTX", event_id="fsm-run1234567890abcd-0001")
            res = append_event(ev, log_path=log, dry_run=True)
            self.assertTrue(res["ok"], res)
            self.assertFalse(log.exists() and log.read_text().strip())
            res2 = append_event(ev, log_path=log)
            self.assertTrue(res2["ok"], res2)
            self.assertEqual(len(_read_lines(log)), 1)
            res3 = append_event(ev, log_path=log)
            self.assertFalse(res3["ok"])
            self.assertEqual(res3["error"], "duplicate_event_id")

class TestFSMWithWriter(unittest.TestCase):
    def test_caminho_feliz_persiste_6_eventos(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "event-log.v1.jsonl"
            writer = EventLogWriter(run_id=RUN, trace_id=TRACE, episode_id=EP,
                                    goal_key="g1", scope_key="s1", log_path=log)
            f, ctx = FSM(event_writer=writer, episode_id=EP, goal_key="g1", scope_key="s1"), Ctx()
            for ev in ["classify", "plan", "route", "dispatch", "validate", "synthesize"]:
                self.assertTrue(f.event(ev, ctx))
            lines = _read_lines(log)
            self.assertEqual(len(lines), 6)
            for ev in lines:
                self.assertEqual(validate_event_local(ev), [])
                self.assertEqual(ev["payload"]["run_id"], RUN)
                self.assertEqual(ev["payload"]["episode_id"], EP)
                self.assertEqual(ev["correlation_id"], TRACE)
            self.assertEqual([e["payload"]["to"] for e in lines],
                             ["F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"])
            self.assertEqual(len({e["event_id"] for e in lines}), 6)

    def test_sem_writer_so_memoria(self):
        f, ctx = FSM(), Ctx()
        self.assertTrue(f.event("classify", ctx))
        self.assertEqual(len(f.log), 1)

    def test_fail_open_log_invalido_nao_bloqueia(self):
        writer = EventLogWriter(run_id=RUN, trace_id=TRACE, episode_id=EP,
                                log_path=Path("/tmp") / "nao-existe-dir-xyz" / "x.jsonl")
        # log_path sob diretório inexistente: append-event-log cria os pais,
        # então usar um caminho que é um diretório para forçar falha
        with tempfile.TemporaryDirectory() as d:
            writer.log_path = Path(d)  # é diretório, append falha
            f, ctx = FSM(event_writer=writer, episode_id=EP), Ctx()
            self.assertTrue(f.event("classify", ctx))
            self.assertEqual(f.state, "F_CTX")
            self.assertIn("event_log_error", f.log[0])

    def test_fsm_log_to_events(self):
        f, ctx = FSM(), Ctx()
        f.event("classify", ctx)
        events = fsm_log_to_events(f.log, run_id=RUN, trace_id=TRACE, episode_id=EP)
        self.assertEqual(len(events), 1)
        self.assertEqual(validate_event_local(events[0]), [])
        self.assertEqual(events[0]["event_id"], f"fsm-{RUN}-0001")

if __name__ == "__main__":
    unittest.main(verbosity=2)
