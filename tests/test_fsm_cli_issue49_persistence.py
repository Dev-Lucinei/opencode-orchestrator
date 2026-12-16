"""Regressão issue #49: persistência entre invocações do fsm_cli.

Cobre:
- (1a) reutilizar --run-id sobre log existente continua sequência (sem duplicate)
- (1b) log malformado/ilegível => fail-closed (exit != 0, ok:false)
- (1c) falha de append => ok:false e exit != 0 (nunca aceita transição não persistida)
- (2) output inclui counters/episode_events e counters_source (decisão D4 registrada)
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "deterministic" / "fsm_cli.py"


def _run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )


def _read_lines(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


class TestFsmCliIssue49Persistence(unittest.TestCase):
    def test_issue49_1a_reuse_run_id_continua_sequencia_no_log_existente(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "events.jsonl"
            ctx = '{"evidence_status":"current"}'

            r1 = _run("--event", "classify", "--state", "F_IN", "--ctx", ctx,
                      "--log", str(log), "--run-id", "runA", "--episode-id", "ep1")
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            p1 = json.loads(r1.stdout)
            self.assertTrue(p1["ok"])
            self.assertEqual(p1["to"], "F_CTX")
            self.assertTrue(p1["event_log"]["ok"])

            # Segunda invocação reutiliza o MESMO run-id e o MESMO log.
            r2 = _run("--event", "plan", "--state", "F_CTX", "--ctx", ctx,
                      "--log", str(log), "--run-id", "runA", "--episode-id", "ep1")
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            p2 = json.loads(r2.stdout)
            self.assertTrue(p2["ok"])
            self.assertEqual(p2["to"], "F_PLAN")
            self.assertTrue(p2["event_log"]["ok"])

            lines = _read_lines(log)
            self.assertEqual(len(lines), 2)
            self.assertEqual(lines[0]["event_id"], "fsm-runA-0001")
            self.assertEqual(lines[1]["event_id"], "fsm-runA-0002")
            self.assertEqual([e["payload"]["event"] for e in lines], ["classify", "plan"])
            self.assertEqual([e["payload"]["to"] for e in lines], ["F_CTX", "F_PLAN"])

    def test_issue49_1b_log_malformado_falha_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "events.jsonl"
            log.write_text('{"ok":1}\n{NOT VALID JSON\n', encoding="utf-8")

            r = _run("--event", "classify", "--state", "F_IN",
                     "--ctx", '{"evidence_status":"current"}',
                     "--log", str(log), "--run-id", "runB", "--episode-id", "ep1")
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            p = json.loads(r.stdout)
            self.assertFalse(p["ok"])
            self.assertIn("resume_seq_falhou", p["error"])
            self.assertIn("log_malformado", p["error"])

    def test_issue49_1b_log_ilegivel_falha_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            # Diretório como log_path: leitura falha (ilegível) => fail-closed no resume.
            log_dir = Path(d) / "events_dir"
            log_dir.mkdir()

            r = _run("--event", "classify", "--state", "F_IN",
                     "--ctx", '{"evidence_status":"current"}',
                     "--log", str(log_dir), "--run-id", "runB2", "--episode-id", "ep1")
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            p = json.loads(r.stdout)
            self.assertFalse(p["ok"])
            self.assertIn("resume_seq_falhou", p["error"])

    def test_issue49_1c_falha_de_append_reflete_ok_false_e_exit_nao_zero(self):
        with tempfile.TemporaryDirectory() as d:
            # Sem --run-id: não há resume; append falha ao escrever em diretório.
            log_dir = Path(d) / "events_dir"
            log_dir.mkdir()

            r = _run("--event", "classify", "--state", "F_IN",
                     "--ctx", '{"evidence_status":"current"}',
                     "--log", str(log_dir), "--episode-id", "ep1")
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            p = json.loads(r.stdout)
            # Nunca aceitar transição com evento não persistido.
            self.assertFalse(p["ok"])
            # Evidência da falha de persistência exposta.
            self.assertTrue(
                p.get("event_log_error") is not None
                or (isinstance(p.get("event_log"), dict) and p["event_log"].get("ok") is False)
            )
            ev = p.get("event_log")
            self.assertIsInstance(ev, dict)
            self.assertFalse(ev.get("ok"))

    def test_issue49_2_output_inclui_counters_episode_events_e_counters_source(self):
        r = _run("--event", "classify", "--state", "F_IN",
                 "--ctx", '{"evidence_status":"current","counters":{"redelegacao_resumo_invalido":0},"episode_events":0}')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        p = json.loads(r.stdout)
        self.assertTrue(p["ok"])
        self.assertIn("counters", p)
        self.assertIn("episode_events", p)
        self.assertIsInstance(p["counters"], dict)
        self.assertIsInstance(p["episode_events"], int)
        # Decisão D4 registrada explicitamente.
        self.assertIn("counters_source", p)
        cs = p["counters_source"]
        self.assertIn("ctx_round_trip", cs)
        self.assertIn("event-log.v1", cs)
        self.assertIn("audit", cs.lower())
        self.assertTrue("counter-store-v1" in cs or "S14" in cs)
        self.assertIn("LACUNA", cs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
