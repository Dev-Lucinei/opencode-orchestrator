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
    events = [{"phase": "state", "status": "info"}]
    src.write_text(json.dumps(events), encoding="utf-8")
    r = run("append-evidence-batch", "--file", str(out), "--events-file", str(src))
    assert r.returncode == 0, r.stderr
    obj = json.loads(out.read_text(encoding="utf-8").strip())
    assert obj["phase"] == "state"


def test_append_evidence_batch_rejects_invalid(tmp_path: Path):
    out = tmp_path / "ev.jsonl"
    r = run("append-evidence-batch", "--file", str(out), "--events-json", '{"not":"a list"}')
    assert r.returncode == 2
    assert "lista JSON" in r.stderr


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
