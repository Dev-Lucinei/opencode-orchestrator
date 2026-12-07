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


def test_evidence_summary_counts_duration_and_invalid_lines(tmp_path: Path):
    p = tmp_path / "events.jsonl"
    p.write_text(
        "\n".join(
            [
                '{"ts":"2026-01-01T00:00:00Z","session":"s1","ext_id":"EXT-1","phase":"preflight","status":"ok","detail":{}}',
                '{invalid json line',
                '{"ts":"2026-01-01T00:00:02Z","session":"s1","ext_id":"EXT-1","phase":"fill","status":"ok","detail":{}}',
                '{"ts":"2026-01-01T00:00:05Z","session":"s1","ext_id":"EXT-1","phase":"fill","status":"fail","detail":{}}',
                '',
            ]
        ),
        encoding="utf-8",
    )
    r = run("evidence-summary", "--file", str(p))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["file"] == str(p)
    assert obj["total_events"] == 3
    assert obj["by_phase"] == {"preflight": 1, "fill": 2}
    assert obj["by_status"] == {"ok": 2, "fail": 1}
    assert obj["first_ts"] == "2026-01-01T00:00:00Z"
    assert obj["last_ts"] == "2026-01-01T00:00:05Z"
    assert obj["duration_ms_observed"] == 5000
    assert obj["invalid_lines"] == 1
    assert len(obj["parse_errors"]) == 1
    assert obj["parse_errors"][0]["line"] == 2


def test_capture_summary_closed_fence_low_and_open_or_truncated_high_medium(tmp_path: Path):
    ok = tmp_path / "ok.md"
    ok.write_text("# Titulo\n\n```py\nprint('hi')\n```\n\nTexto final.\n", encoding="utf-8")
    r_ok = run("capture-summary", "--file", str(ok))
    assert r_ok.returncode == 0, r_ok.stderr
    o = json.loads(r_ok.stdout)
    assert o["path"] == str(ok)
    assert o["truncated_risk"] == "low"
    assert "unbalanced_code_fences" not in o["signals"]
    assert "truncation_marker" not in o["signals"]
    assert o["complete_marker_seen"] is None

    bad = tmp_path / "bad.md"
    bad.write_text("# Titulo\n\n```py\nprint('hi')\n\n[truncated]\n", encoding="utf-8")
    r_bad = run("capture-summary", "--file", str(bad))
    assert r_bad.returncode == 0, r_bad.stderr
    b = json.loads(r_bad.stdout)
    assert b["truncated_risk"] in ("high", "medium")
    assert "unbalanced_code_fences" in b["signals"]
    assert "truncation_marker" in b["signals"]

    # marcador de truncamento isolado deve sinalizar risco alto
    trunc = tmp_path / "trunc.txt"
    trunc.write_text("inicio\n...\n[truncated]\n", encoding="utf-8")
    r_trunc = run("capture-summary", "--file", str(trunc))
    assert r_trunc.returncode == 0, r_trunc.stderr
    t = json.loads(r_trunc.stdout)
    assert t["truncated_risk"] == "high"
    assert "truncation_marker" in t["signals"]


def test_clean_context_removes_noise_and_preserves_main_text(tmp_path: Path):
    html = tmp_path / "page.html"
    html.write_text(
        "<html><head><style>body{color:red}</style><script>alert('x')</script></head>"
        "<body><nav>Menu secreto</nav><main><h1>Titulo Principal</h1>"
        "<article><p>Conteudo importante A.</p><p>Conteudo importante B.</p></article>"
        "</main><footer>rodape</footer></body></html>",
        encoding="utf-8",
    )
    r = run("clean-context", "--file", str(html))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["chars_before"] > obj["chars_after"]
    assert obj["removed_tags"].get("script", 0) >= 1
    assert obj["removed_tags"].get("style", 0) >= 1
    assert obj["removed_tags"].get("nav", 0) >= 1
    text_out = obj["text"]
    assert "Titulo Principal" in text_out
    assert "Conteudo importante A." in text_out
    assert "Conteudo importante B." in text_out
    assert "Menu secreto" not in text_out
    assert "alert('x')" not in text_out
    assert "color:red" not in text_out


def test_capture_summary_broken_json_and_odd_fences_p0(tmp_path: Path):
    # JSON quebrado (parece JSON, parse falha) => risco alto/médio, sinal explícito, exit 0
    broken = tmp_path / "broken.json"
    broken.write_text('{"ok": true, "items": [1, 2,', encoding="utf-8")
    r = run("capture-summary", "--file", str(broken))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["truncated_risk"] in ("high", "medium")
    assert "json_parse_broken" in obj["signals"]
    assert any("JSON parse falhou" in n for n in obj["notes"])

    # Fences ímpares (sem marcador de truncamento) => risco médio/alto, sinal explícito, exit 0
    odd = tmp_path / "odd.md"
    odd.write_text("# T\n\n```py\nprint('oi')\nsem fechar\n", encoding="utf-8")
    r2 = run("capture-summary", "--file", str(odd))
    assert r2.returncode == 0, r2.stderr
    o2 = json.loads(r2.stdout)
    assert o2["truncated_risk"] in ("high", "medium")
    assert "unbalanced_code_fences" in o2["signals"]
    assert "truncation_marker" not in o2["signals"]


def test_capture_summary_paired_fences_vs_continue_or_complete_false_p1(tmp_path: Path):
    # Fences pareados, sem marcadores => baixo risco
    ok = tmp_path / "ok.json"
    ok.write_text('```json\n{"complete": true, "data": 1}\n```\n', encoding="utf-8")
    r_ok = run("capture-summary", "--file", str(ok))
    assert r_ok.returncode == 0, r_ok.stderr
    o = json.loads(r_ok.stdout)
    assert o["truncated_risk"] == "low"
    assert "unbalanced_code_fences" not in o["signals"]
    assert "json_complete_false" not in o["signals"]
    assert "json_continue_available_true" not in o["signals"]

    # continueAvailable:true => diferencia para medium/high
    cont = tmp_path / "cont.json"
    cont.write_text('{"complete": false, "continueAvailable": true, "chunk": 1}\n', encoding="utf-8")
    r_cont = run("capture-summary", "--file", str(cont))
    assert r_cont.returncode == 0, r_cont.stderr
    c = json.loads(r_cont.stdout)
    assert c["truncated_risk"] in ("high", "medium")
    assert "json_complete_false" in c["signals"]
    assert "json_continue_available_true" in c["signals"]
    assert c["complete_marker_seen"] is True

    # complete:false isolado também sinaliza risco alto/médio
    comp = tmp_path / "comp.json"
    comp.write_text('{"complete": false, "msg": "partial"}\n', encoding="utf-8")
    r_comp = run("capture-summary", "--file", str(comp))
    assert r_comp.returncode == 0, r_comp.stderr
    m = json.loads(r_comp.stdout)
    assert m["truncated_risk"] in ("high", "medium")
    assert "json_complete_false" in m["signals"]
    assert m["complete_marker_seen"] is True


def test_evidence_summary_missing_file_and_invalid_args_p0(tmp_path: Path):
    missing = tmp_path / "nope.jsonl"
    r = run("evidence-summary", "--file", str(missing))
    assert r.returncode == 2
    assert "erro: não foi possível ler arquivo" in r.stderr
    assert r.stdout == ""

    # args inválidos (faltando --file) => erro explícito/exit 2 (argparse)
    r2 = run("evidence-summary")
    assert r2.returncode == 2
    assert "usage:" in (r2.stderr + r2.stdout).lower() or "required" in (r2.stderr + r2.stdout).lower()


def test_clean_context_empty_no_target_nested_collapse_and_formats_p1(tmp_path: Path):
    # HTML vazio
    empty = tmp_path / "empty.html"
    empty.write_text("", encoding="utf-8")
    r = run("clean-context", "--file", str(empty))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["chars_before"] == 0
    assert obj["chars_after"] == 0
    assert obj["removed_tags"] == {}
    assert obj["text"] == ""

    # Sem tags-alvo (texto plano / sem script-nav-style)
    plain = tmp_path / "plain.txt"
    plain.write_text("Apenas   texto    simples\n\n\ncom   espacos\n", encoding="utf-8")
    r2 = run("clean-context", "--file", str(plain), "--format", "json")
    assert r2.returncode == 0, r2.stderr
    o2 = json.loads(r2.stdout)
    assert o2["removed_tags"] == {}
    assert "Apenas texto simples" in o2["text"]
    assert "com espacos" in o2["text"]
    assert "   " not in o2["text"]
    assert "\n\n\n" not in o2["text"]

    # Aninhado: tags-alvo dentro de outras estruturas
    nested = tmp_path / "nested.html"
    nested.write_text(
        "<div><section><script>var x=1</script><p>Ola   <b>mundo</b></p>"
        "<nav><ul><li>menu</li></ul></nav><p>Fim</p></section></div>",
        encoding="utf-8",
    )
    r3 = run("clean-context", "--file", str(nested))
    assert r3.returncode == 0, r3.stderr
    o3 = json.loads(r3.stdout)
    assert o3["chars_before"] == len(nested.read_text(encoding="utf-8"))
    assert o3["chars_after"] == len(o3["text"])
    assert o3["removed_tags"].get("script", 0) >= 1
    assert o3["removed_tags"].get("nav", 0) >= 1
    assert "Ola mundo" in o3["text"]
    assert "Fim" in o3["text"]
    assert "var x=1" not in o3["text"]
    assert "menu" not in o3["text"]

    # --format text (stdout limpo, sem JSON)
    r4 = run("clean-context", "--file", str(nested), "--format", "text")
    assert r4.returncode == 0, r4.stderr
    assert "Ola mundo" in r4.stdout
    assert "menu" not in r4.stdout
    assert not r4.stdout.strip().startswith("{")

    # --text inline + --format json coerente
    r5 = run("clean-context", "--text", "<p>  X   Y  </p>", "--format", "json")
    assert r5.returncode == 0, r5.stderr
    o5 = json.loads(r5.stdout)
    assert o5["text"] == "X Y"
    assert o5["chars_before"] == len("<p>  X   Y  </p>")
    assert o5["chars_after"] == len("X Y")


def test_capture_summary_paired_fences_with_complete_false_marker_p1(tmp_path: Path):
    # Fences pareados, mas conteúdo carrega marcador explícito de incompletude => não pode ser "low".
    md = tmp_path / "wrapped.md"
    md.write_text('```json\n{"complete": false, "continueAvailable": true}\n```\n', encoding="utf-8")
    r = run("capture-summary", "--file", str(md))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert "unbalanced_code_fences" not in obj["signals"]
    assert obj["truncated_risk"] in ("high", "medium")
    assert "json_complete_false" in obj["signals"]
    assert "json_continue_available_true" in obj["signals"]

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


def test_read_page_guard_captured_three_pages_distinct_cursors():
    pages = [
        {"cursor": "c1", "nextCursor": "c2", "complete": False, "content": "page-1", "totalChars": 6},
        {"cursor": "c2", "nextCursor": "c3", "complete": False, "content": "page-2", "totalChars": 12},
        {"cursor": "c3", "nextCursor": None, "complete": True, "content": "page-3", "totalChars": 18},
    ]
    r = run("read-page-guard", "--pages-json", json.dumps(pages))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["capture_status"] == "captured"
    assert obj["stop_reason"] == "complete"
    assert obj["pages_read"] == 3
    assert obj["retry_used"] is False
    assert obj["complete_seen"] is True
    assert obj["last_cursor"] == "c3"
    assert obj["next_cursor"] is None
    assert obj["total_chars_observed"] == 18
    assert obj["unique_cursors"] == ["c1", "c2", "c3"]


def test_read_page_guard_repeated_cursor_partial_no_loop():
    # nextCursor repete (c1) + complete:false => partial, sem loop.
    pages = [
        {"cursor": "c1", "nextCursor": "c1", "complete": False, "content": "same", "totalChars": 4},
        {"cursor": "c1", "nextCursor": "c1", "complete": False, "content": "same", "totalChars": 4},
        {"cursor": "c1", "nextCursor": "c1", "complete": False, "content": "same", "totalChars": 4},
    ]
    r = run("read-page-guard", "--pages-json", json.dumps(pages), "--max-pages", "10")
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["capture_status"] == "partial"
    assert obj["stop_reason"] == "repeated_cursor"
    assert obj["retry_used"] is False
    assert obj["pages_read"] == 1  # não loopa
    assert obj["complete_seen"] is False


def test_read_page_guard_missing_next_cursor_then_retry_no_new_content_partial():
    # sem nextCursor + 1 retentativa complementar sem conteúdo novo => partial
    pages = [
        {"cursor": "c1", "nextCursor": None, "complete": False, "content": "chunk-1", "totalChars": 7},
        # retentativa complementar (sem avanço / sem conteúdo novo)
        {"cursor": "c1", "nextCursor": None, "complete": False, "content": "chunk-1", "totalChars": 7},
    ]
    r = run("read-page-guard", "--pages-json", json.dumps(pages))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["capture_status"] == "partial"
    assert obj["stop_reason"] in ("no_new_content", "retry_exhausted", "repeated_cursor", "missing_next_cursor")
    assert obj["retry_used"] is True
    assert obj["pages_read"] == 2
    assert obj["complete_seen"] is False


def test_read_page_guard_cycle_a_b_a_no_progress_partial():
    # Caso FU7: ciclo cursor A->B->A com complete:false e sem progresso útil => repeated_cursor, sem loop.
    pages = [
        {"cursor": "A", "nextCursor": "B", "complete": False, "content": "same", "totalChars": 10},
        {"cursor": "B", "nextCursor": "A", "complete": False, "content": "same", "totalChars": 10},
        # terceira página não deve ser lida (sem loop)
        {"cursor": "A", "nextCursor": "B", "complete": False, "content": "same", "totalChars": 10},
    ]
    r = run("read-page-guard", "--pages-json", json.dumps(pages), "--max-pages", "10")
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["capture_status"] == "partial"
    assert obj["stop_reason"] == "repeated_cursor"
    assert obj["retry_used"] is False
    assert obj["retry_used"] <= 1
    assert obj["pages_read"] == 2  # parou no ciclo, não leu a 3ª
    assert obj["complete_seen"] is False


def test_read_page_guard_total_chars_regressive_partial():
    # Caso FU7: totalChars regressivo entre páginas sem complete:true => partial + total_chars_inconsistent.
    pages = [
        {"cursor": "c1", "nextCursor": "c2", "complete": False, "content": "page-1-longer", "totalChars": 100},
        {"cursor": "c2", "nextCursor": "c3", "complete": False, "content": "page-2", "totalChars": 50},
        {"cursor": "c3", "nextCursor": None, "complete": True, "content": "page-3", "totalChars": 150},
    ]
    r = run("read-page-guard", "--pages-json", json.dumps(pages))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["capture_status"] == "partial"
    assert obj["stop_reason"] == "total_chars_inconsistent"
    assert obj["complete_seen"] is False
    assert obj["pages_read"] == 2  # parou na inconsistência, sem avançar
    assert obj["retry_used"] is False


def test_read_page_guard_complete_true_last_page_no_next_cursor():
    # Caso FU7: última página legítima complete:true e nextCursor ausente => captured/complete (não missing_next_cursor).
    pages = [
        {"cursor": "c1", "nextCursor": "c2", "complete": False, "content": "part-1", "totalChars": 6},
        {"cursor": "c2", "complete": True, "content": "part-2-final", "totalChars": 18},
    ]
    r = run("read-page-guard", "--pages-json", json.dumps(pages))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["capture_status"] == "captured"
    assert obj["stop_reason"] == "complete"
    assert obj["complete_seen"] is True
    assert obj["pages_read"] == 2
    assert obj["next_cursor"] is None
    assert obj["last_cursor"] == "c2"


def test_read_page_guard_complete_true_next_cursor_null():
    # Caso FU7: complete:true com nextCursor explicitamente null => captured/complete.
    pages = [
        {"cursor": "c1", "nextCursor": None, "complete": True, "content": "only-page", "totalChars": 9},
    ]
    r = run("read-page-guard", "--pages-json", json.dumps(pages))
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["capture_status"] == "captured"
    assert obj["stop_reason"] == "complete"
    assert obj["complete_seen"] is True
    assert obj["next_cursor"] is None
    assert obj["pages_read"] == 1


def test_read_page_guard_empty_list_payload_deterministic():
    # Caso FU7: payload lista vazia [] => retorno determinístico controlado (sem traceback).
    # Escolha mínima/consistente: partial + stop_reason explícito (ausência de páginas/avanço).
    r = run("read-page-guard", "--pages-json", "[]")
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["capture_status"] == "partial"
    assert obj["stop_reason"] == "missing_next_cursor"
    assert obj["pages_read"] == 0
    assert obj["complete_seen"] is False
    assert obj["retry_used"] is False
    assert obj["unique_cursors"] == []
    assert obj["last_cursor"] is None
    assert obj["next_cursor"] is None


def test_read_page_guard_invalid_json_cli_exit2_controlled():
    # Caso FU7: JSON inválido => erro de entrada controlado (exit 2), sem traceback não tratado.
    r = run("read-page-guard", "--pages-json", "{broken")
    assert r.returncode == 2
    assert "erro:" in r.stderr
    assert "Traceback" not in r.stderr
    assert "Traceback" not in r.stdout


def test_read_page_guard_malformed_payload_items_exit2():
    # Caso FU7: payload malformado/ambíguo (lista com item não-objeto) => exit 2 controlado.
    r = run("read-page-guard", "--pages-json", "[1, 2]")
    assert r.returncode == 2
    assert "erro:" in r.stderr
    assert "Traceback" not in r.stderr


def test_read_page_guard_missing_fields_controlled():
    # Caso FU7: campos ausentes => retorno controlado, sem traceback (página ambígua/incompleta).
    r = run("read-page-guard", "--pages-json", '{"foo":"bar"}')
    assert r.returncode == 0, r.stderr
    obj = json.loads(r.stdout)
    assert obj["capture_status"] == "partial"
    assert obj["stop_reason"] == "missing_next_cursor"
    assert obj["pages_read"] == 1
    assert obj["complete_seen"] is False
    assert isinstance(obj["retry_used"], bool)


def test_read_page_guard_ambiguous_json_type_exit2():
    # Caso FU7: payload ambíguo (tipo JSON não suportado) => exit 2 controlado, sem traceback.
    r = run("read-page-guard", "--pages-json", "null")
    assert r.returncode == 2
    assert "erro:" in r.stderr
    assert "Traceback" not in r.stderr
