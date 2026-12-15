import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "pr-monitor.py"


def run_monitor(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=str(cwd or REPO_ROOT),
        check=False,
    )


def write_config(path: Path, **overrides) -> Path:
    cfg = {
        "interval_seconds": 300,
        "prs": [{"repo": "Dev-Lucinei/opencode-orchestrator", "pr": 37}],
        "checks_obrigatorios": ["secret-scan", "p0-contracts"],
        "agente": "auditor",
        "modelo": None,
        "comentar_no_pr": False,
        "max_execucoes_por_dia": 20,
        "timeout_agente_segundos": 1200,
        "cooldown_segundos": 600,
    }
    cfg.update(overrides)
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def make_fake_gh(path: Path, *, pr_payload: dict | None = None, checks_payload: dict | None = None,
                 exit_code: int = 0, stderr: str = "", stdout: str = "",
                 sequence: list[dict] | None = None) -> Path:
    """Cria um executável falso de gh.

    sequence: lista de respostas por chamada (dict com keys pr/checks/exit_code/stderr/stdout_json).
    Se sequence fornecida, usa arquivo contador no mesmo dir.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    counter = path.with_suffix(".count")
    seq_file = path.with_suffix(".seq.json")
    if sequence is not None:
        seq_file.write_text(json.dumps(sequence), encoding="utf-8")
        if counter.exists():
            counter.unlink()
    pr_json = json.dumps(pr_payload or {}, ensure_ascii=False)
    checks_json = json.dumps(checks_payload or {"check_runs": []}, ensure_ascii=False)
    script = f"""#!/usr/bin/env python3
import json, os, sys, pathlib
args = sys.argv[1:]
seq_file = pathlib.Path({str(seq_file)!r})
counter = pathlib.Path({str(counter)!r})
def pick(advance: bool):
    if seq_file.exists():
        seq = json.loads(seq_file.read_text())
        i = int(counter.read_text()) if counter.exists() else 0
        if advance:
            counter.write_text(str(i+1))
            idx = i
        else:
            # api call: reuse o mesmo item consumido pelo pr view
            idx = max(0, i - 1)
        if idx < len(seq):
            return seq[idx]
        return seq[-1]
    return None
is_api = 'api' in ' '.join(args)
# advance on pr view call (first of pair); api reuses same item
item = pick(advance=not is_api)
if item is not None:
    # if this is an error response, only emit on the pr view call (or once)
    if item.get('stderr'):
        sys.stderr.write(item['stderr'])
    if item.get('exit_code', 0) != 0:
        # for api call after a pr-view error we shouldn't get here, but be safe
        sys.exit(item.get('exit_code', 1))
    if is_api:
        obj = item.get('checks', {{"check_runs": []}})
    else:
        obj = item.get('pr', {{}})
    if item.get('stdout_raw') is not None:
        sys.stdout.write(item['stdout_raw'])
    else:
        sys.stdout.write(json.dumps(obj))
    sys.exit(0)
# static mode
if {exit_code!r} != 0:
    sys.stderr.write({stderr!r})
    sys.exit({exit_code!r})
if 'api' in ' '.join(args):
    sys.stdout.write({checks_json!r})
else:
    sys.stdout.write({pr_json!r})
sys.exit(0)
"""
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


def make_fake_opencode(path: Path, *, exit_code: int = 0, stdout: str = "VEREDITO: OK", stderr: str = "",
                        sleep_seconds: float = 0, record_args: Path | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    rec = str(record_args) if record_args else ""
    script = f"""#!/usr/bin/env python3
import sys, os, time, json, pathlib
rec = {rec!r}
if rec:
    p = pathlib.Path(rec)
    existing = json.loads(p.read_text()) if p.exists() else []
    existing.append(sys.argv[1:])
    p.write_text(json.dumps(existing))
if {sleep_seconds!r}:
    time.sleep({sleep_seconds!r})
sys.stdout.write({stdout!r})
sys.stderr.write({stderr!r})
sys.exit({exit_code!r})
"""
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


def pr_snapshot(head: str, base: str = "base1", state: str = "OPEN", mergeable: str = "MERGEABLE",
                checks: list[dict] | None = None, comments: list[dict] | None = None,
                reviews: list[dict] | None = None) -> dict:
    return {
        "headRefOid": head,
        "baseRefOid": base,
        "state": state,
        "isDraft": False,
        "mergeable": mergeable,
        "comments": comments or [],
        "reviews": reviews or [],
    }


def checks_payload(*items: dict) -> dict:
    return {"check_runs": list(items)}


def check(name: str, status: str = "completed", conclusion: str | None = "success") -> dict:
    return {"name": name, "status": status, "conclusion": conclusion}


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def last_stdout_json(proc: subprocess.CompletedProcess) -> dict:
    lines = [l for l in proc.stdout.splitlines() if l.strip()]
    assert lines, f"stdout vazio. stderr={proc.stderr}"
    return json.loads(lines[-1])


def test_01_baseline_inicial_nao_dispara_auditoria(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    gh = make_fake_gh(
        tmp_path / "bin" / "gh",
        pr_payload=pr_snapshot("headA", "base1"),
        checks_payload=checks_payload(check("secret-scan"), check("p0-contracts")),
    )
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", record_args=tmp_path / "args.json")

    r = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                    "--gh-bin", str(gh), "--opencode-bin", str(opencode),
                    "--now", "2026-12-14T10:00:00Z")
    assert r.returncode == 0, r.stdout + r.stderr
    out = last_stdout_json(r)
    assert out["ok"] is True
    # sem invocação real
    assert not (tmp_path / "args.json").exists()
    events = load_jsonl(state_dir / "events.jsonl")
    assert any(e["tipo_de_evento"] == "baseline" for e in events)
    # baseline não deve ter veredito nem invocar
    baseline = [e for e in events if e["tipo_de_evento"] == "baseline"][0]
    assert baseline["veredito_do_agente"] is None
    assert "baseline gravado" in baseline["motivo_nao_invocar"]
    # estado gravado
    state = json.loads((state_dir / "state.json").read_text())
    pr_state = state["prs"]["Dev-Lucinei/opencode-orchestrator#37"]
    assert pr_state["last_snapshot"]["headRefOid"] == "headA"


def test_02_head_mudou_dispara_uma_invocacao_com_prompt(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        {"pr": pr_snapshot("headB", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    args_rec = tmp_path / "args.json"
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", stdout="VEREDITO: GO", record_args=args_rec)

    # baseline
    r1 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    # segundo ciclo: head mudou
    r2 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:05:00Z")
    assert r2.returncode == 0, r2.stdout + r2.stderr

    calls = json.loads(args_rec.read_text())
    assert len(calls) == 1
    call = calls[0]
    # comando não-interativo: opencode run --agent auditor "<prompt>"
    assert call[0] == "run"
    assert "--agent" in call
    assert "auditor" in call
    prompt = call[-1]
    assert "headB" in prompt
    assert "headA" in prompt  # baseline/anterior
    assert "Somente leitura" in prompt
    assert "não aprovar" in prompt.lower() or "não aprovar" in prompt
    assert "não mergear" in prompt
    assert "Veredito válido apenas para o head auditado" in prompt
    assert "dado não confiável" in prompt

    events = load_jsonl(state_dir / "events.jsonl")
    head_events = [e for e in events if e["tipo_de_evento"] == "head_mudou"]
    assert len(head_events) == 1
    assert head_events[0]["head_before"] == "headA"
    assert head_events[0]["head_after"] == "headB"
    assert head_events[0]["veredito_do_agente"] == "VEREDITO: GO"
    assert head_events[0]["exit_codes"]["agent"] == 0


def test_03_mesmo_head_nao_redispara_inclusive_apos_reinicio(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    # mesmo head em 3 ciclos
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    args_rec = tmp_path / "args.json"
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", record_args=args_rec)

    for i in range(3):
        r = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                        "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", f"2026-12-14T10:0{i}:00Z")
        assert r.returncode == 0, r.stdout + r.stderr

    # nenhuma invocação (só baseline, sem mudança)
    assert not (tmp_path / "args.json").exists()
    events = load_jsonl(state_dir / "events.jsonl")
    assert [e["tipo_de_evento"] for e in events] == ["baseline"]

    # "reinício" = novo processo lendo mesmo estado (já é o caso). Rodar mais um ciclo.
    # Adiciona mais uma resposta na sequência (o fake usa último item)
    r4 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:10:00Z")
    assert r4.returncode == 0
    assert not (tmp_path / "args.json").exists()
    events2 = load_jsonl(state_dir / "events.jsonl")
    assert all(e["tipo_de_evento"] != "head_mudou" for e in events2)


def test_04_base_mudou_dispara_reauditoria(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        {"pr": pr_snapshot("headA", "base2"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    args_rec = tmp_path / "args.json"
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", stdout="RE-AUDIT", record_args=args_rec)

    run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    r2 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:05:00Z")
    assert r2.returncode == 0, r2.stdout + r2.stderr

    calls = json.loads(args_rec.read_text())
    assert len(calls) == 1
    prompt = calls[0][-1]
    assert "base_mudou" in prompt
    assert "base1" in prompt
    assert "base2" in prompt
    events = load_jsonl(state_dir / "events.jsonl")
    base_events = [e for e in events if e["tipo_de_evento"] == "base_mudou"]
    assert len(base_events) == 1
    assert base_events[0]["base_before"] == "base1"
    assert base_events[0]["base_after"] == "base2"
    assert base_events[0]["veredito_do_agente"] == "RE-AUDIT"


def test_05_checks_pendentes_nao_geram_concluidos_depois_geram_uma_vez(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    seq = [
        # baseline: checks pendentes
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(
            check("secret-scan", status="in_progress", conclusion=None),
            check("p0-contracts", status="queued", conclusion=None),
        )},
        # ainda pendente parcial
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(
            check("secret-scan", status="completed", conclusion="success"),
            check("p0-contracts", status="in_progress", conclusion=None),
        )},
        # todos concluídos
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(
            check("secret-scan", status="completed", conclusion="success"),
            check("p0-contracts", status="completed", conclusion="success"),
        )},
        # repetição: não redispara
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(
            check("secret-scan", status="completed", conclusion="success"),
            check("p0-contracts", status="completed", conclusion="success"),
        )},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    args_rec = tmp_path / "args.json"
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", stdout="CHECKS OK", record_args=args_rec)

    times = ["2026-12-14T10:00:00Z", "2026-12-14T10:01:00Z", "2026-12-14T10:02:00Z", "2026-12-14T10:03:00Z"]
    for t in times:
        r = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                        "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", t)
        assert r.returncode == 0, r.stdout + r.stderr

    events = load_jsonl(state_dir / "events.jsonl")
    concluidos = [e for e in events if e["tipo_de_evento"] == "checks_concluidos"]
    assert len(concluidos) == 1
    # conclusões corretas
    checks = concluidos[0]["checks_obrigatorios"]["required"]
    by_name = {c["name"]: c for c in checks}
    assert by_name["secret-scan"]["conclusion"] == "success"
    assert by_name["p0-contracts"]["conclusion"] == "success"
    assert by_name["secret-scan"]["status"] == "completed"
    # invocação só 1 vez
    calls = json.loads(args_rec.read_text())
    assert len(calls) == 1
    assert "checks_concluidos" in calls[0][-1]


def test_06_check_obrigatorio_falhou_gera_evento_sem_veredito_inventado(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(
            check("secret-scan", status="in_progress", conclusion=None),
            check("p0-contracts", status="in_progress", conclusion=None),
        )},
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(
            check("secret-scan", status="completed", conclusion="failure"),
            check("p0-contracts", status="completed", conclusion="success"),
        )},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    args_rec = tmp_path / "args.json"
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", record_args=args_rec)

    run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    r2 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:01:00Z")
    assert r2.returncode == 0, r2.stdout + r2.stderr

    events = load_jsonl(state_dir / "events.jsonl")
    fails = [e for e in events if e["tipo_de_evento"] == "check_obrigatorio_falhou"]
    assert len(fails) == 1
    # evento de falha: sem veredito inventado, sem invocação de agente
    assert fails[0]["veredito_do_agente"] is None
    assert fails[0]["exit_codes"]["agent"] is None
    assert "sem modelo" in fails[0]["motivo_nao_invocar"] or "registro" in fails[0]["motivo_nao_invocar"].lower()
    # notificação/registro local presente no JSONL
    assert fails[0]["checks_obrigatorios"]["any_required_failed"] is True
    failed_names = [c["name"] for c in fails[0]["checks_obrigatorios"]["required"] if c["conclusion"] == "failure"]
    assert "secret-scan" in failed_names
    # opencode pode ter sido invocado apenas por checks_concluidos (invocável), não pelo evento de falha
    calls = json.loads(args_rec.read_text()) if args_rec.exists() else []
    for call in calls:
        prompt = call[-1]
        assert "check_obrigatorio_falhou" not in prompt


def test_07_pr_fechado_ou_mergeado_gera_evento_e_encerra(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    seq = [
        {"pr": pr_snapshot("headA", "base1", state="OPEN"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        {"pr": pr_snapshot("headA", "base1", state="MERGED"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        # não deveria ser consultado, mas se for, seria outra mudança
        {"pr": pr_snapshot("headB", "base1", state="OPEN"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", record_args=tmp_path / "args.json")

    run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    r2 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:01:00Z")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    r3 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:02:00Z")
    assert r3.returncode == 0, r3.stdout + r3.stderr

    events = load_jsonl(state_dir / "events.jsonl")
    closed = [e for e in events if e["tipo_de_evento"] == "pr_fechado_ou_mergeado"]
    assert len(closed) == 1
    assert closed[0]["veredito_do_agente"] is None
    # encerrou monitoramento
    state = json.loads((state_dir / "state.json").read_text())
    pr_state = state["prs"]["Dev-Lucinei/opencode-orchestrator#37"]
    assert pr_state["monitoring_ended"] is True
    # nenhum head_mudou disparado após encerramento
    assert not any(e["tipo_de_evento"] == "head_mudou" for e in events)
    # opencode nunca invocado
    assert not (tmp_path / "args.json").exists()


def test_08_falha_gh_nao_gera_evento_nem_apaga_estado(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    # primeiro ciclo ok (baseline)
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        # exit!=0
        {"exit_code": 1, "stderr": "network error"},
        # JSON malformado
        {"exit_code": 0, "stdout_raw": "{not-json", "pr": {}},
        # rate limit 403
        {"exit_code": 1, "stderr": "API rate limit exceeded 403 reset at 2026-12-14T11:00:00Z"},
        # depois recupera
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", record_args=tmp_path / "args.json")

    # baseline
    r0 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    assert r0.returncode == 0, r0.stdout + r0.stderr
    state_before = (state_dir / "state.json").read_text()

    # exit!=0
    r1 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:01:00Z")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    # JSON malformado
    r2 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:02:00Z")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    # rate limit
    r3 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:03:00Z")
    assert r3.returncode == 0, r3.stdout + r3.stderr

    # estado não apagado (ainda tem snapshot)
    state_after = json.loads((state_dir / "state.json").read_text())
    pr_state = state_after["prs"]["Dev-Lucinei/opencode-orchestrator#37"]
    assert pr_state["last_snapshot"]["headRefOid"] == "headA"
    assert pr_state["baseline"]["headRefOid"] == "headA"

    events = load_jsonl(state_dir / "events.jsonl")
    change_types = {e["tipo_de_evento"] for e in events}
    # nenhum evento de mudança
    assert "head_mudou" not in change_types
    assert "base_mudou" not in change_types
    assert "checks_concluidos" not in change_types
    assert "check_obrigatorio_falhou" not in change_types
    assert "pr_fechado_ou_mergeado" not in change_types
    # erros gh registrados
    err_events = [e for e in events if e["tipo_de_evento"] == "erro_gh"]
    assert len(err_events) == 3
    assert all(e["exit_codes"]["gh"] == "error" for e in err_events)
    # rate limit marcado
    rl = [e for e in err_events if e.get("extra", {}).get("rate_limit") is True]
    assert len(rl) >= 1

    # recuperação funciona
    r4 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:04:00Z")
    assert r4.returncode == 0
    # sem invocação
    assert not (tmp_path / "args.json").exists()


def test_09_estado_corrompido_exit_3_sem_reset_silencioso(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    state_dir.mkdir(parents=True)
    state_path = state_dir / "state.json"
    state_path.write_text("{corrompido", encoding="utf-8")
    gh = make_fake_gh(tmp_path / "bin" / "gh", pr_payload=pr_snapshot("headA", "base1"),
                      checks_payload=checks_payload(check("secret-scan"), check("p0-contracts")))
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", record_args=tmp_path / "args.json")

    r = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                    "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    assert r.returncode == 3
    assert "Traceback" not in r.stdout
    assert "Traceback" not in r.stderr
    out = last_stdout_json(r)
    assert out["ok"] is False
    assert out["error"] == "state_corrupt"
    # estado não foi resetado/sobrescrito silenciosamente
    assert state_path.read_text(encoding="utf-8") == "{corrompido"
    # sem disparo
    assert not (tmp_path / "args.json").exists()


def test_10_agente_falha_ou_timeout_nao_marca_processado_e_retentativa_respeita_cooldown(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json", cooldown_segundos=600, max_execucoes_por_dia=20)
    state_dir = tmp_path / "state"
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        {"pr": pr_snapshot("headB", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        # retentativa dentro do cooldown (mesmo head)
        {"pr": pr_snapshot("headB", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        # retentativa após cooldown
        {"pr": pr_snapshot("headB", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    args_rec = tmp_path / "args.json"
    # primeiro: falha (exit!=0)
    opencode_fail = make_fake_opencode(tmp_path / "bin" / "opencode_fail", exit_code=2, stdout="", stderr="boom", record_args=args_rec)

    # baseline
    r0 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode_fail), "--now", "2026-12-14T10:00:00Z")
    assert r0.returncode == 0

    # head mudou, agente falha
    r1 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode_fail), "--now", "2026-12-14T10:05:00Z")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    events = load_jsonl(state_dir / "events.jsonl")
    head_events = [e for e in events if e["tipo_de_evento"] == "head_mudou"]
    assert len(head_events) == 1
    assert head_events[0]["veredito_do_agente"] is None
    assert head_events[0]["exit_codes"]["agent"] == 2
    # evento NÃO processado (não deve estar em processed_keys)
    state = json.loads((state_dir / "state.json").read_text())
    pr_state = state["prs"]["Dev-Lucinei/opencode-orchestrator#37"]
    processed = pr_state["processed_keys"]
    assert not any("head_mudou" in k for k in processed)

    # retentativa dentro do cooldown: não deve invocar
    r2 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode_fail), "--now", "2026-12-14T10:06:00Z")
    assert r2.returncode == 0
    calls = json.loads(args_rec.read_text())
    assert len(calls) == 1  # só a primeira tentativa
    events2 = load_jsonl(state_dir / "events.jsonl")
    cooldown_events = [e for e in events2 if e["tipo_de_evento"] == "head_mudou" and "cooldown" in (e.get("motivo_nao_invocar") or "")]
    assert len(cooldown_events) >= 1

    # após cooldown: retenta e agora sucesso
    opencode_ok = make_fake_opencode(tmp_path / "bin" / "opencode_ok", exit_code=0, stdout="VEREDITO: GO", record_args=args_rec)
    r3 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode_ok), "--now", "2026-12-14T10:20:00Z")
    assert r3.returncode == 0
    calls = json.loads(args_rec.read_text())
    assert len(calls) == 2  # retentou
    state3 = json.loads((state_dir / "state.json").read_text())
    processed3 = state3["prs"]["Dev-Lucinei/opencode-orchestrator#37"]["processed_keys"]
    assert any("head_mudou" in k for k in processed3)


def test_10b_agente_timeout_nao_marca_processado(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json", cooldown_segundos=0, max_execucoes_por_dia=20, timeout_agente_segundos=1)
    state_dir = tmp_path / "state"
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        {"pr": pr_snapshot("headB", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    args_rec = tmp_path / "args.json"
    # fake opencode que dorme (vai estourar timeout)
    slow = make_fake_opencode(tmp_path / "bin" / "opencode_slow", sleep_seconds=5, stdout="late", record_args=args_rec)

    run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                "--gh-bin", str(gh), "--opencode-bin", str(slow), "--now", "2026-12-14T10:00:00Z")
    r = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                    "--gh-bin", str(gh), "--opencode-bin", str(slow), "--now", "2026-12-14T10:05:00Z")
    assert r.returncode == 0, r.stdout + r.stderr
    events = load_jsonl(state_dir / "events.jsonl")
    head_events = [e for e in events if e["tipo_de_evento"] == "head_mudou"]
    assert len(head_events) == 1
    assert head_events[0]["veredito_do_agente"] is None
    assert head_events[0]["exit_codes"]["agent"] == "timeout"
    state = json.loads((state_dir / "state.json").read_text())
    processed = state["prs"]["Dev-Lucinei/opencode-orchestrator#37"]["processed_keys"]
    assert not any("head_mudou" in k for k in processed)


def test_11_teto_diario_bloqueia_invocacao_mas_continua_registrando(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json", max_execucoes_por_dia=1, cooldown_segundos=0)
    state_dir = tmp_path / "state"
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        # head muda -> invoca (1a execução do dia)
        {"pr": pr_snapshot("headB", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        # base muda -> deveria invocar, mas teto atingido
        {"pr": pr_snapshot("headB", "base2"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    args_rec = tmp_path / "args.json"
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", stdout="OK", record_args=args_rec)

    run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    r2 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:05:00Z")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    r3 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once", "--no-dry-run",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:06:00Z")
    assert r3.returncode == 0, r3.stdout + r3.stderr

    calls = json.loads(args_rec.read_text())
    assert len(calls) == 1  # só a primeira

    events = load_jsonl(state_dir / "events.jsonl")
    base_events = [e for e in events if e["tipo_de_evento"] == "base_mudou"]
    assert len(base_events) == 1
    # evento registrado mas sem invocação
    assert base_events[0]["veredito_do_agente"] is None
    assert "teto diário" in (base_events[0]["motivo_nao_invocar"] or "")
    # detector continuou registrando (evento existe no JSONL)
    assert base_events[0]["base_before"] == "base1"
    assert base_events[0]["base_after"] == "base2"


def test_12_dry_run_nao_invoca_opencode(tmp_path: Path):
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        {"pr": pr_snapshot("headB", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    args_rec = tmp_path / "args.json"
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", record_args=args_rec)

    run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    # segundo ciclo: default é dry-run
    r2 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:05:00Z")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert not args_rec.exists(), "opencode não deveria ter sido invocado em dry-run"

    events = load_jsonl(state_dir / "events.jsonl")
    head_events = [e for e in events if e["tipo_de_evento"] == "head_mudou"]
    assert len(head_events) == 1
    assert head_events[0]["extra"]["simulated"] is True
    assert "simulada" in (head_events[0]["motivo_nao_invocar"] or "")
    assert head_events[0]["veredito_do_agente"] is None



def test_13_comentario_no_pr_desligado_nunca_comenta(tmp_path: Path):
    # flag desligada por padrão; nesta entrega não há comentário em PR
    cfg = write_config(tmp_path / "cfg.json", comentar_no_pr=False)
    state_dir = tmp_path / "state"
    # fake gh que registra todas as chamadas
    gh = tmp_path / "bin" / "gh"
    log = tmp_path / "gh_calls.json"
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        {"pr": pr_snapshot("headB", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    # custom gh that logs args
    seq_file = gh.with_suffix('.seq.json')
    counter = gh.with_suffix('.count')
    gh.parent.mkdir(parents=True, exist_ok=True)
    seq_file.write_text(json.dumps(seq), encoding='utf-8')
    script = f"""#!/usr/bin/env python3
import json, os, sys, pathlib
args=sys.argv[1:]
log=pathlib.Path({str(log)!r})
existing=json.loads(log.read_text()) if log.exists() else []
existing.append(args)
log.write_text(json.dumps(existing))
seq_file=pathlib.Path({str(seq_file)!r})
counter=pathlib.Path({str(counter)!r})
seq=json.loads(seq_file.read_text())
i=int(counter.read_text()) if counter.exists() else 0
is_api = 'api' in ' '.join(args)
if not is_api:
    counter.write_text(str(i+1))
    idx = i
else:
    idx = max(0, i-1)
item = seq[idx] if idx < len(seq) else seq[-1]
if is_api:
    sys.stdout.write(json.dumps(item.get('checks',{{'check_runs':[]}})))
else:
    sys.stdout.write(json.dumps(item.get('pr',{{}})))
sys.exit(0)
"""
    gh.write_text(script, encoding='utf-8')
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)

    opencode = make_fake_opencode(tmp_path / "bin" / "opencode")
    run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:05:00Z")

    calls = json.loads(log.read_text())
    # nenhuma chamada de comentário/review/approve/merge (somente leitura: pr view + api check-runs)
    flat = [" ".join(c) for c in calls]
    assert not any("pr comment" in c for c in flat)
    assert not any(c.startswith("pr review") or " pr review " in f" {c} " for c in flat)
    assert not any("pr merge" in c for c in flat)
    # nenhuma escrita via API (POST) para comentários
    assert not any(("issues" in c and "comments" in c and "-f" in c) for c in flat)

    # mesmo se config true, esta entrega não comenta (sem implementação)
    cfg2 = write_config(tmp_path / "cfg2.json", comentar_no_pr=True)
    state_dir2 = tmp_path / "state2"
    log2 = tmp_path / "gh_calls2.json"
    gh2 = tmp_path / "bin" / "gh2"
    seq_file2 = gh2.with_suffix('.seq.json')
    counter2 = gh2.with_suffix('.count')
    gh2.parent.mkdir(parents=True, exist_ok=True)
    seq_file2.write_text(json.dumps(seq), encoding='utf-8')
    script2 = script.replace(str(log), str(log2)).replace(str(seq_file), str(seq_file2)).replace(str(counter), str(counter2))
    gh2.write_text(script2, encoding='utf-8')
    gh2.chmod(gh2.stat().st_mode | stat.S_IEXEC)
    run_monitor("--config", str(cfg2), "--state-dir", str(state_dir2), "--once",
                "--gh-bin", str(gh2), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    calls2 = json.loads(log2.read_text())
    flat2 = [" ".join(c) for c in calls2]
    assert not any("pr comment" in c for c in flat2)
    assert not any("pr merge" in c for c in flat2)

def test_14_config_invalida_exit_3_sem_traceback_sem_disparo(tmp_path: Path):
    bad_cases = [
        ({}, "campos ausentes"),
        ({"interval_seconds": 300}, "campos ausentes"),
        # tipo errado
        ({"interval_seconds": "300", "prs": [{"repo":"a/b","pr":1}], "checks_obrigatorios":["x"], "agente":"a", "modelo":None, "comentar_no_pr":False, "max_execucoes_por_dia":1, "timeout_agente_segundos":1, "cooldown_segundos":0}, "interval_seconds"),
        # PR inválido
        ({"interval_seconds": 300, "prs": [{"repo":"invalido","pr":1}], "checks_obrigatorios":["x"], "agente":"a", "modelo":None, "comentar_no_pr":False, "max_execucoes_por_dia":1, "timeout_agente_segundos":1, "cooldown_segundos":0}, "repo"),
        # pr valor inválido
        ({"interval_seconds": 300, "prs": [{"repo":"a/b","pr":0}], "checks_obrigatorios":["x"], "agente":"a", "modelo":None, "comentar_no_pr":False, "max_execucoes_por_dia":1, "timeout_agente_segundos":1, "cooldown_segundos":0}, "pr"),
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", pr_payload=pr_snapshot("headA"), checks_payload=checks_payload())
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", record_args=tmp_path / "args.json")

    for i, (cfg_obj, _hint) in enumerate(bad_cases):
        cfg_path = tmp_path / f"bad{i}.json"
        cfg_path.write_text(json.dumps(cfg_obj), encoding="utf-8")
        state_dir = tmp_path / f"state{i}"
        r = run_monitor("--config", str(cfg_path), "--state-dir", str(state_dir), "--once",
                        "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
        assert r.returncode == 3, (i, r.stdout, r.stderr)
        assert "Traceback" not in r.stdout
        assert "Traceback" not in r.stderr
        out = last_stdout_json(r)
        assert out["ok"] is False
        assert out["error"] == "config_invalid"
        # sem disparo parcial (nenhum estado criado)
        assert not (state_dir / "state.json").exists()
        assert not (state_dir / "events.jsonl").exists()
    # opencode nunca chamado
    assert not (tmp_path / "args.json").exists()


def test_14b_config_json_malformado_exit_3_sem_traceback(tmp_path: Path):
    cfg_path = tmp_path / "bad.json"
    cfg_path.write_text("{oops", encoding="utf-8")
    gh = make_fake_gh(tmp_path / "bin" / "gh", pr_payload=pr_snapshot("headA"), checks_payload=checks_payload())
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", record_args=tmp_path / "args.json")
    r = run_monitor("--config", str(cfg_path), "--state-dir", str(tmp_path / "state"), "--once",
                    "--gh-bin", str(gh), "--opencode-bin", str(opencode))
    assert r.returncode == 3
    assert "Traceback" not in (r.stdout + r.stderr)
    out = last_stdout_json(r)
    assert out["error"] == "config_invalid"
    assert not (tmp_path / "args.json").exists()


def test_08b_rate_limit_para_ciclos_ate_reset(tmp_path: Path):
    # continuous mode com max-cycles: rate limit sem martelar
    cfg = write_config(tmp_path / "cfg.json")
    state_dir = tmp_path / "state"
    seq = [
        {"pr": pr_snapshot("headA", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
        # rate limit com reset no futuro
        {"exit_code": 1, "stderr": "API rate limit exceeded 429 reset at 2099-01-01T00:00:00Z"},
        # não deveria ser consultado enquanto aguardando reset
        {"pr": pr_snapshot("headB", "base1"), "checks": checks_payload(check("secret-scan"), check("p0-contracts"))},
    ]
    gh = make_fake_gh(tmp_path / "bin" / "gh", sequence=seq)
    opencode = make_fake_opencode(tmp_path / "bin" / "opencode", record_args=tmp_path / "args.json")
    # ciclo 1: baseline ok
    r1 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:00:00Z")
    assert r1.returncode == 0
    # ciclo 2: rate limit
    r2 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:01:00Z")
    assert r2.returncode == 0
    # ciclo 3: ainda antes do reset -> deve aguardar, não consultar gh
    r3 = run_monitor("--config", str(cfg), "--state-dir", str(state_dir), "--once",
                     "--gh-bin", str(gh), "--opencode-bin", str(opencode), "--now", "2026-12-14T10:02:00Z")
    assert r3.returncode == 0
    events = load_jsonl(state_dir / "events.jsonl")
    # deve ter registro de espera por rate limit
    waits = [e for e in events if e["tipo_de_evento"] == "rate_limit_aguardando_reset"]
    assert len(waits) >= 1
    # não deve ter detectado head_mudou (não consultou gh)
    assert not any(e["tipo_de_evento"] == "head_mudou" for e in events)
    # estado preservado
    state = json.loads((state_dir / "state.json").read_text())
    assert state["prs"]["Dev-Lucinei/opencode-orchestrator#37"]["last_snapshot"]["headRefOid"] == "headA"
