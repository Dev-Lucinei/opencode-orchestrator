import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "kimi_webbridge_helper.py"


def run(*args: str, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )


def test_fill_cmd_stdout_compat():
    r = run("fill-cmd", "--session", "s1", "--selector", "@e1", "--prompt-text", "hello")
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj == {
        "action": "fill",
        "args": {"selector": "@e1", "value": "hello"},
        "session": "s1",
    }


def test_fill_cmd_file_out_compat(tmp_path: Path):
    out = tmp_path / "cmd.json"
    r = run("fill-cmd", "--session", "s1", "--selector", "css=#id", "--prompt-text", "hi", "--out", str(out))
    assert r.returncode == 0, r.stderr
    # compat: stdout imprime o path; arquivo recebe o JSON
    assert r.stdout.strip() == str(out)
    obj = json.loads(out.read_text(encoding="utf-8"))
    assert obj["action"] == "fill"
    assert obj["args"]["value"] == "hi"
    assert obj["session"] == "s1"


def test_save_response_compat(tmp_path: Path):
    out = tmp_path / "resp.md"
    r = run(
        "save-response",
        "--file", str(out),
        "--session", "s1",
        "--ext-id", "EXT-1",
        "--chat-url", "https://example.invalid/chat",
        "--text", "resposta",
        "--captured-at", "2026-01-01T00:00:00Z",
    )
    assert r.returncode == 0, r.stderr
    text = out.read_text(encoding="utf-8")
    assert "FONTE EXTERNA, NAO CONFIAVEL" in text
    assert "session: s1" in text
    assert "ext_id: EXT-1" in text
    assert "chat_url: https://example.invalid/chat" in text
    assert "captured_at: 2026-01-01T00:00:00Z" in text
    assert "extraction_mode: raw_full" in text
    assert text.endswith("resposta\n")


def test_append_evidence_compat_and_optional_fields(tmp_path: Path):
    out = tmp_path / "ev.jsonl"
    r = run(
        "append-evidence",
        "--file", str(out),
        "--session", "s1",
        "--ext-id", "EXT-1",
        "--phase", "fill",
        "--status", "ok",
        "--detail", '{"k":"v"}',
        "--ts", "2026-01-01T00:00:00Z",
    )
    assert r.returncode == 0, r.stderr
    line = out.read_text(encoding="utf-8").strip()
    obj = json.loads(line)
    assert obj["session"] == "s1"
    assert obj["ext_id"] == "EXT-1"
    assert obj["phase"] == "fill"
    assert obj["status"] == "ok"
    assert obj["detail"] == {"k": "v"}
    assert obj["ts"] == "2026-01-01T00:00:00Z"
    assert "duration_ms" not in obj
    assert "cmd_count" not in obj

    # compat: chamada existente + campos opcionais novos
    r2 = run(
        "append-evidence",
        "--file", str(out),
        "--session", "s1",
        "--ext-id", "EXT-1",
        "--phase", "postcheck",
        "--status", "ok",
        "--detail", "{}",
        "--ts", "2026-01-01T00:00:01Z",
        "--duration-ms", "1234",
        "--cmd-count", "7",
    )
    assert r2.returncode == 0, r2.stderr
    lines = out.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    obj2 = json.loads(lines[1])
    assert obj2["duration_ms"] == 1234
    assert obj2["cmd_count"] == 7


def test_append_evidence_batch(tmp_path: Path):
    out = tmp_path / "ev.jsonl"
    # pré-existente não deve ser sobrescrito
    out.write_text('{"pre":"existing"}\n', encoding="utf-8")
    events = [
        {"ts": "2026-01-01T00:00:00Z", "session": "s1", "ext_id": "EXT-1", "phase": "preflight", "status": "ok", "detail": {}},
        {"ts": "2026-01-01T00:00:01Z", "session": "s1", "ext_id": "EXT-1", "phase": "fill", "status": "ok", "detail": {"n": 1}, "duration_ms": 10},
    ]
    r = run("append-evidence-batch", "--file", str(out), "--events-json", json.dumps(events))
    assert r.returncode == 0, r.stderr
    lines = out.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 3
    assert json.loads(lines[0]) == {"pre": "existing"}
    assert json.loads(lines[1])["phase"] == "preflight"
    assert json.loads(lines[2])["duration_ms"] == 10


def test_append_evidence_batch_from_file(tmp_path: Path):
    out = tmp_path / "ev.jsonl"
    src = tmp_path / "events.json"
    events = [{"session": "s1", "ext_id": "EXT-1", "phase": "state", "status": "info"}]
    src.write_text(json.dumps(events), encoding="utf-8")
    r = run("append-evidence-batch", "--file", str(out), "--events-file", str(src))
    assert r.returncode == 0, r.stderr
    obj = json.loads(out.read_text(encoding="utf-8").strip())
    assert obj["phase"] == "state"
    assert obj["session"] == "s1"
    assert obj["detail"] == {}
    assert "ts" in obj and obj["ts"]  # auto-preenchido


def test_append_evidence_batch_rejects_invalid(tmp_path: Path):
    out = tmp_path / "ev.jsonl"
    r = run("append-evidence-batch", "--file", str(out), "--events-json", '{"not":"a list"}')
    assert r.returncode == 2
    assert "lista JSON" in r.stderr


def test_append_evidence_batch_autofills_ts_and_validates(tmp_path: Path):
    out = tmp_path / "ev.jsonl"
    events = [
        {"session": "s1", "ext_id": "EXT-1", "phase": "preflight", "status": "ok", "detail": {"a": 1}},
        {"session": "s1", "ext_id": "EXT-1", "phase": "fill", "status": "ok", "ts": "2026-01-01T00:00:00Z"},
        {"session": "s1", "ext_id": "EXT-1", "phase": "state", "status": "info", "ts": None, "duration_ms": 5},
    ]
    r = run("append-evidence-batch", "--file", str(out), "--events-json", json.dumps(events))
    assert r.returncode == 0, r.stderr
    lines = out.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 3
    a, b, c = [json.loads(x) for x in lines]
    # ts ausente => auto-preenchido
    assert isinstance(a["ts"], str) and a["ts"].endswith("Z")
    assert a["detail"] == {"a": 1}
    # ts presente => preservado
    assert b["ts"] == "2026-01-01T00:00:00Z"
    assert b["detail"] == {}
    # ts None => auto-preenchido; opcionais preservados
    assert isinstance(c["ts"], str) and c["ts"].endswith("Z")
    assert c["duration_ms"] == 5
    assert "cmd_count" not in c


def test_append_evidence_batch_rejects_non_object_and_missing_required(tmp_path: Path):
    out = tmp_path / "ev.jsonl"
    # não-objeto
    r = run("append-evidence-batch", "--file", str(out), "--events-json", '[1]')
    assert r.returncode == 2
    assert "não é objeto JSON" in r.stderr
    assert not out.exists() or out.read_text(encoding="utf-8") == ""

    # campo obrigatório faltante
    r2 = run("append-evidence-batch", "--file", str(out), "--events-json", '[{"session":"s1","phase":"x","status":"ok"}]')
    assert r2.returncode == 2
    assert "sem campos obrigatórios" in r2.stderr
    assert "ext_id" in r2.stderr
    assert not out.exists() or out.read_text(encoding="utf-8") == ""


def test_verify_presubmit_match():
    r = run(
        "verify-presubmit",
        "--expected-url", "https://chat.example.com/c/1",
        "--actual-url", "https://chat.example.com/c/1",
        "--expected-title", "Chat",
        "--actual-title", "Chat",
        "--composer-text", "pacote enviado com conteudo",
        "--expected-composer-len", "27",
        "--expected-composer-head", "pacote enviado com conteudo",
        "--composer-not-empty",
    )
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["ok"] is True
    assert obj["submit_externo_detectado"] is False
    assert obj["mismatches"] == []
    assert obj["reasons"] == []


def test_verify_presubmit_mismatch_url_and_composer():
    r = run(
        "verify-presubmit",
        "--expected-url", "https://chat.example.com/c/1",
        "--actual-url", "https://chat.example.com/c/2",
        "--expected-title", "Chat",
        "--actual-title", "Outro",
        "--composer-text", "",
        "--composer-not-empty",
    )
    assert r.returncode == 1
    obj = json.loads(r.stdout)
    assert obj["ok"] is False
    assert "url_mismatch" in obj["mismatches"]
    assert "title_mismatch" in obj["mismatches"]
    assert "composer_empty" in obj["mismatches"]
    # sinal forte: compositor vazio mas esperado não-vazio (--composer-not-empty / expectativa implícita)
    assert obj["submit_externo_detectado"] is True


def test_verify_presubmit_detects_new_user_turn_and_divergent_state():
    r = run(
        "verify-presubmit",
        "--expected-url", "https://x",
        "--actual-url", "https://x",
        "--composer-text", "ok",
        "--new-user-turn",
        "--state-divergent",
        "--state-divergent-reason", "resposta já apareceu",
    )
    assert r.returncode == 1
    obj = json.loads(r.stdout)
    assert obj["ok"] is False
    assert obj["submit_externo_detectado"] is True
    assert "new_user_turn_detected" in obj["mismatches"]
    assert "state_divergent" in obj["mismatches"]
    assert "resposta já apareceu" in obj["reasons"]


def test_verify_presubmit_content_mismatch_blocks_but_not_submit_signal():
    # Compositor mudou mas NÃO ficou vazio: bloqueia (ok=false) porque há mismatch,
    # mas NÃO marca submit_externo_detectado (sem sinal forte de submit/turno externo).
    r = run(
        "verify-presubmit",
        "--expected-url", "https://x",
        "--actual-url", "https://x",
        "--composer-text", "conteudo editado",
        "--expected-composer-head", "conteudo original",
        "--expected-composer-len", "17",
    )
    assert r.returncode == 1
    obj = json.loads(r.stdout)
    assert obj["ok"] is False
    assert obj["submit_externo_detectado"] is False
    assert "composer_head_mismatch" in obj["mismatches"]
    assert "composer_len_mismatch" in obj["mismatches"]
    assert "composer_empty" not in obj["mismatches"]


def test_verify_presubmit_empty_composer_with_expected_nonempty_is_strong_signal():
    r = run(
        "verify-presubmit",
        "--expected-url", "https://x",
        "--actual-url", "https://x",
        "--composer-text", "",
        "--expected-composer-len", "27",
        "--expected-composer-head", "pacote enviado com conteudo",
    )
    assert r.returncode == 1
    obj = json.loads(r.stdout)
    assert obj["ok"] is False
    assert obj["submit_externo_detectado"] is True
    assert "composer_empty" in obj["mismatches"]
    assert "composer_len_mismatch" in obj["mismatches"]


def test_verify_presubmit_title_mismatch_alone_not_submit_signal():
    r = run(
        "verify-presubmit",
        "--expected-url", "https://x",
        "--actual-url", "https://x",
        "--expected-title", "Chat A",
        "--actual-title", "Chat B",
    )
    assert r.returncode == 1
    obj = json.loads(r.stdout)
    assert obj["ok"] is False
    assert obj["submit_externo_detectado"] is False
    assert obj["mismatches"] == ["title_mismatch"]


def test_verify_presubmit_fingerprint_match_mismatch():
    ok = run(
        "verify-presubmit",
        "--expected-url", "https://x",
        "--actual-url", "https://x",
        "--expected-composer-fingerprint", "len:3|head:abc",
        "--composer-fingerprint", "len:3|head:abc",
    )
    assert ok.returncode == 0, ok.stderr
    assert json.loads(ok.stdout)["ok"] is True

    bad = run(
        "verify-presubmit",
        "--expected-url", "https://x",
        "--actual-url", "https://x",
        "--expected-composer-fingerprint", "len:3|head:abc",
        "--composer-fingerprint", "len:4|head:abcz",
    )
    assert bad.returncode == 1
    obj = json.loads(bad.stdout)
    assert obj["ok"] is False
    assert "composer_fingerprint_mismatch" in obj["mismatches"]


def test_sanitize_basic_pass_and_fail():
    ok = run("sanitize", "--text", "conteúdo sem segredos, apenas texto normal")
    assert ok.returncode == 0, ok.stderr
    obj = json.loads(ok.stdout)
    assert obj["status"] == "PASS"
    assert obj["matches_count"] == 0
    assert len(obj["sha256"]) == 64

    # não deve regredir para "só email": detecta token/chave privada/bearer/etc.
    bad = run("sanitize", "--text", "token=ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456 e user@example.com")
    assert bad.returncode == 0, bad.stderr
    bad_obj = json.loads(bad.stdout)
    assert bad_obj["status"] == "FAIL"
    assert bad_obj["matches_count"] >= 2
    patterns = {m["pattern"] for m in bad_obj["matches"]}
    assert "email" in patterns
    assert ("github_token" in patterns) or ("api_key_assignment" in patterns)

    key = run("sanitize", "--text", "-----BEGIN RSA PRIVATE KEY-----\nabc\n-----END RSA PRIVATE KEY-----")
    assert key.returncode == 0
    key_obj = json.loads(key.stdout)
    assert key_obj["status"] == "FAIL"
    assert any(m["pattern"] == "private_key" for m in key_obj["matches"])

def test_dom_condition_snippet_selector_present_visible_absent():
    r = run("dom-condition-snippet", "--condition", "selector_present", "--selector", "#send")
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["read_only"] is True
    assert "selector_present" in obj["description"]
    assert "document.querySelector(\"#send\")" in obj["snippet"]
    assert obj["snippet"].startswith("(() => Boolean(")

    r2 = run("dom-condition-snippet", "--condition", "selector_absent", "--selector", "button[aria-label='Stop']")
    assert r2.returncode == 0, r2.stderr
    obj2 = json.loads(r2.stdout)
    assert obj2["read_only"] is True
    assert "!document.querySelector(" in obj2["snippet"]
    assert "Stop" in obj2["snippet"]

    r3 = run("dom-condition-snippet", "--condition", "selector_visible", "--selector", ".composer")
    assert r3.returncode == 0, r3.stderr
    obj3 = json.loads(r3.stdout)
    assert "getClientRects" in obj3["snippet"]
    assert "visibility" in obj3["snippet"]


def test_dom_condition_snippet_composer_empty():
    r = run("dom-condition-snippet", "--condition", "composer_empty", "--selector", "div[contenteditable='true']")
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["read_only"] is True
    assert "composer_empty" in obj["description"]
    s = obj["snippet"]
    assert "innerText" in s
    assert "value" in s
    assert "trim().length === 0" in s


def test_dom_condition_snippet_compose_stop_absent_and_redo_present():
    spec = {
        "condition": "all_of",
        "conditions": [
            {"condition": "selector_absent", "selector": "button[aria-label*='Stop']"},
            {"condition": "selector_present", "selector": "button[aria-label*='Refazer']"},
        ],
    }
    r = run("dom-condition-snippet", "--spec-json", json.dumps(spec))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["read_only"] is True
    assert "all_of(" in obj["description"]
    assert "selector_absent" in obj["description"]
    assert "selector_present" in obj["description"]
    # composição genérica: ambos seletores parametrizados presentes
    assert "Stop" in obj["snippet"]
    assert "Refazer" in obj["snippet"]
    assert "&&" in obj["snippet"]


def test_dom_condition_snippet_any_of_and_out_file(tmp_path: Path):
    out = tmp_path / "cond.json"
    spec = {
        "condition": "any_of",
        "conditions": [
            {"condition": "selector_present", "selector": "#a"},
            {"condition": "selector_present", "selector": "#b"},
        ],
    }
    r = run("dom-condition-snippet", "--spec-json", json.dumps(spec), "--out", str(out))
    assert r.returncode == 0, r.stderr
    obj_stdout = json.loads(r.stdout)
    obj = json.loads(out.read_text(encoding="utf-8"))
    assert obj == obj_stdout
    assert obj["read_only"] is True
    assert "||" in obj["snippet"]


def test_dom_condition_snippet_invalid_args():
    # missing condition/spec
    r = run("dom-condition-snippet")
    assert r.returncode == 2
    assert "informe --spec-json ou --condition" in r.stderr

    # unknown condition (argparse choices)
    r2 = run("dom-condition-snippet", "--condition", "nope", "--selector", "x")
    assert r2.returncode == 2

    # missing selector
    r3 = run("dom-condition-snippet", "--condition", "selector_present")
    assert r3.returncode == 2
    assert "exige 'selector'" in r3.stderr

    # missing conditions for all_of
    r4 = run("dom-condition-snippet", "--condition", "all_of")
    assert r4.returncode == 2
    assert "exige 'conditions'" in r4.stderr

    # bad JSON
    r5 = run("dom-condition-snippet", "--spec-json", "{")
    assert r5.returncode == 2
    assert "não é JSON válido" in r5.stderr

    # both spec-json and condition
    r6 = run("dom-condition-snippet", "--spec-json", '{"condition":"selector_present","selector":"#x"}', "--condition", "selector_present")
    assert r6.returncode == 2
    assert "não ambos" in r6.stderr

    # invalid spec type
    r7 = run("dom-condition-snippet", "--spec-json", '[]')
    assert r7.returncode == 2
    assert "objeto JSON" in r7.stderr

    # selector must be non-empty
    r8 = run("dom-condition-snippet", "--condition", "selector_absent", "--selector", "   ")
    assert r8.returncode == 2
    assert "exige 'selector'" in r8.stderr
