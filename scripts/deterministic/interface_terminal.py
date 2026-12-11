#!/usr/bin/env python3
"""Interface de terminal do executor determinístico.

Classificação: ferramenta manual de mantenedor (não runtime, não gate CI,
não invocada por prompt). Requer uso consciente: expõe superfície de escrita
(edição de arquivos do projeto) e instalação/desinstalação (por padrão em
ambiente temporário; instalação no HOME real exige confirmação explícita).

Roda o executor REAL (não simulação): importa `orchestrator_fsm`,
`summary_validator`, `context_budget`, `mission_contract`,
`repo_validators` e `event_log` — os mesmos módulos testados em
`run_tests.py` e validados nas Fases 1-8.

Uso:
  cd workspace/opencode-orchestrator
  python3 scripts/deterministic/interface_terminal.py [--log <caminho.jsonl>]

  # ou pelo layout instalado:
  python3 $OPENCODE_HOME/scripts/deterministic/interface_terminal.py

O log padrão é /tmp/opencode/event-log.v1.jsonl (sandbox, fail-open);
nunca o default do repo ~/.opencode/logs/...

Menu:
  1 FSM — avançar um evento (estado, presets de contexto, guardas)
  2 FSM — decisão em F_VAL (precedência P0..P5)
  3 Validar resumo de subagente (R1-R11, local vs repo)
  4 Orçamento de contexto C0-C6 (+ fast-path)
  5 Validar mission_contract
  6 Ver log da sessão / event-log
  7 Rodar testes do executor (make deterministic)
  8 Validar contra fixtures reais do repo
  9 Status da sessão / contrato
  10 Arquivos — navegar e ler
  11 Arquivos — editar (editor de linhas, salva só com w)
  12 Instalar / desinstalar (temporário por padrão; real exige confirmação)
  0 Sair

Arquivos: só dentro das raízes do projeto (opencode-orchestrator/ e
opencode-orchestrator-prototypes/); `..` para fora é rejeitado.

Ctrl-C ou Ctrl-D sai sem erro. Entrada inválida só re-pergunta,
nunca derruba a sessão.
"""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orchestrator_fsm import FSM, Ctx, TRANSITIONS, STATES, decide_fval, CONTRACT_SOURCE
from summary_validator import compare_with_repo
from context_budget import BUDGETS, OUTPUT_BUDGETS, EFFECTIVE_CAP, tokens_est, budget_for, output_budget_for, fast_path_eligible
from mission_contract import validate as mc_validate, mission_contract_required
from event_log import EventLogWriter

DEFAULT_LOG = "/tmp/opencode/event-log.v1.jsonl"
CTX_FIELDS = {"classe_autonomia", "evidence_status", "proposed_work_status",
              "conflicting_sources", "silent_choice", "conflict_owner",
              "action_binary", "decision_key_reuse", "skill_trigger_verifiable",
              "summary_valid", "summary_present", "summary_text", "d4_counter",
              "irreversible_action", "gate_confirmed", "gate_options",
              "gate_impact", "gate_rollback", "gate_evidence", "counters",
              "episode_events", "critical_security"}

# --- funções puras (testáveis, sem input/output) -------------------------

def parse_ctx_json(text: str) -> dict:
    """Valida JSON de contexto: objeto, só campos conhecidos de Ctx."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON inválido: {e}") from e
    if not isinstance(data, dict):
        raise ValueError("o contexto deve ser um objeto JSON {...}")
    unknown = set(data) - CTX_FIELDS
    if unknown:
        raise ValueError(f"campos desconhecidos: {sorted(unknown)}")
    return data

def ctx_presets() -> dict[str, dict]:
    return {
        "evidência ok": {"evidence_status": "current", "proposed_work_status": "done"},
        "evidência faltando": {"evidence_status": "missing", "proposed_work_status": "done"},
        "classe C irreversível sem gate": {"classe_autonomia": "C", "irreversible_action": True, "gate_confirmed": False},
        "classe C irreversível com gate": {"classe_autonomia": "C", "irreversible_action": True, "gate_confirmed": True,
                                           "gate_options": True, "gate_impact": "x", "gate_rollback": "y", "gate_evidence": "z"},
        "conflito material": {"conflicting_sources": True, "proposed_work_status": "reconciling",
                              "conflict_owner": "tech-lead", "action_binary": "A ou B"},
        "P0 crítico / segurança": {"critical_security": True},
        "resumo inválido (R11)": {"summary_present": True, "summary_valid": False, "d4_counter": "redelegacao_resumo_invalido"},
    }

def valid_events_for(state: str) -> list[str]:
    return sorted({ev for (st, ev) in TRANSITIONS if st == state})

def check_budget(classe: str, chars: int) -> dict:
    """Orçamento C0-C6 para um tamanho de entrada em caracteres."""
    if classe not in BUDGETS:
        raise ValueError(f"classe inválida: {classe!r} (use C0..C6)")
    if chars < 0:
        raise ValueError("chars não pode ser negativo")
    est = tokens_est(chars)
    b_in = budget_for(classe)
    return {"classe": classe, "chars": chars, "tokens_est": est,
            "input_budget": b_in, "output_budget": output_budget_for(classe),
            "effective_cap": EFFECTIVE_CAP, "dentro_do_orcamento": est <= b_in}

def validate_summary(text: str) -> dict:
    """Validação R1-R11: local + repo, com concordância."""
    comp = compare_with_repo(text)
    repo_ok = None if not comp["repo_available"] else not comp["repo_errors"]
    return {"local_errors": comp["local_errors"], "repo_errors": comp["repo_errors"],
            "repo_ok": repo_ok, "repo_available": comp["repo_available"],
            "agreement": comp["agreement"]}

def fixtures_report() -> list[dict]:
    """Concordância executor vs repo nas fixtures reais (Fase 7)."""
    from repo_validators import evaluate_repo_guard, validate_summary_repo
    repo_root = Path(__file__).resolve().parent.parent.parent
    fix = repo_root / "tests" / "fixtures"
    s3 = fix / "s3-payload-real"
    out: list[dict] = []
    # guardas: válida deve permitir, inválida deve bloquear
    for name, expected_ok in (("fsm-guards/valid.json", True), ("fsm-guards/invalid.json", False)):
        payload = json.loads((fix / name).read_text())
        res = evaluate_repo_guard(payload["guard"], payload)
        out.append({"area": "fsm-guards", "fixture": name, "ok": res["ok"] == expected_ok,
                    "detail": res["decision"]})
    # resumos DP4
    expected = {"valid-done.md": True, "valid-blocked.md": True, "valid-partial-trunc.md": True,
                "invalid-invalid-status.md": False, "invalid-missing-fields.md": False,
                "invalid-no-evidence.md": False}
    for name, exp in expected.items():
        txt = (s3 / "dp4-summary" / name).read_text(encoding="utf-8")
        comp = compare_with_repo(txt)
        repo_ok = not comp["repo_errors"] if comp["repo_available"] else None
        out.append({"area": "dp4-summary", "fixture": name,
                    "ok": comp["agreement"] and repo_ok == exp,
                    "detail": f"local={comp['local_errors']} repo_ok={repo_ok}"})
    # mission contracts
    expected_mc = {"valid-full.json": True, "valid-alias-objetivo.json": True,
                   "invalid-bad-types.json": False, "invalid-missing-expected-evidence.json": False}
    for name, exp in expected_mc.items():
        data = json.loads((s3 / "mission-contract" / name).read_text())
        errs = mc_validate(data, "@general", output_nao_trivial=True)
        out.append({"area": "mission-contract", "fixture": name,
                    "ok": (not errs) == exp, "detail": "; ".join(errs) or "OK"})
    # event-log
    from event_log import validate_event_local
    for line in (fix / "event-log" / "valid.jsonl").read_text().splitlines():
        ev = json.loads(line)
        out.append({"area": "event-log", "fixture": f"valid/{ev['event_id']}",
                    "ok": not validate_event_local(ev), "detail": "OK"})
    for line in (fix / "event-log" / "invalid.jsonl").read_text().splitlines():
        ev = json.loads(line)
        errs = validate_event_local(ev)
        out.append({"area": "event-log", "fixture": f"invalid/{ev['event_id']}",
                    "ok": bool(errs), "detail": "; ".join(e.msg for e in errs)})
    return out

def run_tests() -> tuple[int, str]:
    """Roda a suíte do executor; retorna (exit, últimas linhas)."""
    det = Path(__file__).resolve().parent
    proc = subprocess.run([sys.executable, str(det / "run_tests.py")],
                          capture_output=True, text=True, timeout=120)
    out = proc.stdout + proc.stderr
    return proc.returncode, "\n".join(out.strip().splitlines()[-6:])

def read_log_tail(path: str | Path, n: int = 10) -> list[str]:
    p = Path(path)
    if not p.is_file():
        return []
    return p.read_text(encoding="utf-8").splitlines()[-n:]

# --- arquivos do projeto (ler / editar / instalar) ------------------------
# Raízes permitidas: só os dois repos do projeto. Nada fora delas pode
# ser lido, editado ou instalado por esta interface — `..` que saia da
# raiz é rejeitado (safe_path).

def project_roots() -> dict[str, Path]:
    det = Path(__file__).resolve().parent
    repo = det.parent.parent
    return {"opencode-orchestrator": repo,
            "prototypes": repo.parent / "opencode-orchestrator-prototypes"}

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules"}
TEXT_SUFFIXES = {".py", ".md", ".json", ".jsonl", ".sh", ".yml", ".yaml",
                 ".txt", ".toml", ".html", ".css", ".js", ".ts"}

def safe_path(root: Path, rel: str) -> Path:
    """Resolve rel dentro de root; rejeita fuga (..) e symlink externo."""
    root = root.resolve()
    target = (root / rel).resolve() if rel not in ("", ".") else root
    if target != root and root not in target.parents:
        raise ValueError(f"caminho fora da raiz permitida: {rel!r}")
    return target

def list_dir(path: Path) -> list[dict]:
    """Entradas de um diretório: dirs primeiro, depois arquivos, com tamanho."""
    entries: list[dict] = []
    for e in sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
        if e.name in SKIP_DIRS:
            continue
        entries.append({"name": e.name, "dir": e.is_dir(),
                        "size": e.stat().st_size if e.is_file() else 0})
    return entries

def read_file_lines(path: Path, start: int = 1, count: int = 50) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    return lines[start - 1:start - 1 + count], len(lines)

def search_text(root: Path, needle: str, max_results: int = 20) -> list[dict]:
    """Busca texto nos arquivos de texto da raiz (sem .git/cache)."""
    out: list[dict] = []
    needle_low = needle.lower()
    for p in sorted(root.rglob("*")):
        if len(out) >= max_results:
            break
        if not p.is_file() or p.suffix not in TEXT_SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            if needle_low in line.lower():
                out.append({"file": str(p.relative_to(root)), "line": i,
                            "text": line.strip()[:120]})
                if len(out) >= max_results:
                    break
    return out

def apply_line_edit(lines: list[str], cmd: str) -> list[str]:
    """Editor de linhas (puro, testável). Comandos:
    s <n> <texto> — substitui a linha n (1-based)
    i <n> <texto> — insere antes da linha n (n pode ser len+1 = fim)
    d <n>         — apaga a linha n
    a <texto>     — acrescenta no fim
    Retorna a nova lista; ValueError em comando inválido."""
    parts = cmd.strip().split(maxsplit=2)
    if not parts:
        raise ValueError("comando vazio")
    op = parts[0].lower()
    out = list(lines)
    if op == "a":
        if len(parts) < 2:
            raise ValueError("uso: a <texto>")
        out.append(cmd.strip()[2:])
        return out
    if len(parts) < 2:
        raise ValueError("uso: s|i|d <n> [texto]")
    try:
        n = int(parts[1])
    except ValueError:
        raise ValueError(f"número de linha inválido: {parts[1]!r}") from None
    if op == "d":
        if not 1 <= n <= len(out):
            raise ValueError(f"linha {n} fora do intervalo 1..{len(out)}")
        del out[n - 1]
        return out
    if len(parts) < 3:
        raise ValueError("uso: s|i <n> <texto>")
    text = parts[2]
    if op == "s":
        if not 1 <= n <= len(out):
            raise ValueError(f"linha {n} fora do intervalo 1..{len(out)}")
        out[n - 1] = text
    elif op == "i":
        if not 1 <= n <= len(out) + 1:
            raise ValueError(f"linha {n} fora do intervalo 1..{len(out) + 1}")
        out.insert(n - 1, text)
    else:
        raise ValueError(f"comando desconhecido: {op!r} (use s, i, d ou a)")
    return out

def run_install(temp: bool = True, base: Path | None = None) -> tuple[int, str]:
    """Roda install.sh do repo. temp=True: HOME falso em /tmp (seguro,
    padrão da Fase 8). temp=False: HOME real — só com confirmação
    explícita da interface. Retorna (exit, últimas linhas)."""
    repo = project_roots()["opencode-orchestrator"]
    env = dict(__import__("os").environ)
    if temp:
        sandbox = (base or Path("/tmp/opencode-interface-install"))
        env["OPENCODE_HOME"] = str(sandbox / "opencode-home")
        env["AGENTS_SKILLS_HOME"] = str(sandbox / "agents-skills")
        env["HOME"] = str(sandbox / "fake-home")
        env["XDG_CONFIG_HOME"] = str(sandbox / "config")
    proc = subprocess.run(["bash", str(repo / "install" / "install.sh")],
                          capture_output=True, text=True, timeout=120, env=env)
    out = proc.stdout + proc.stderr
    return proc.returncode, "\n".join(out.strip().splitlines()[-12:])

def run_uninstall(temp: bool = True, base: Path | None = None) -> tuple[int, str]:
    repo = project_roots()["opencode-orchestrator"]
    env = dict(__import__("os").environ)
    if temp:
        sandbox = (base or Path("/tmp/opencode-interface-install"))
        env["OPENCODE_HOME"] = str(sandbox / "opencode-home")
        env["AGENTS_SKILLS_HOME"] = str(sandbox / "agents-skills")
        env["HOME"] = str(sandbox / "fake-home")
    proc = subprocess.run(["bash", str(repo / "install" / "uninstall.sh")],
                          capture_output=True, text=True, timeout=120, env=env)
    out = proc.stdout + proc.stderr
    return proc.returncode, "\n".join(out.strip().splitlines()[-12:])

# --- entrada interativa ---------------------------------------------------

def ask(prompt: str, default: str = "") -> str | None:
    """Pergunta; Enter usa default; Ctrl-C/D retorna None (sair)."""
    try:
        suffix = f" [{default}]" if default else ""
        ans = input(f"{prompt}{suffix}: ").strip()
        return ans or default
    except (EOFError, KeyboardInterrupt):
        print()
        return None

def ask_multiline(prompt: str, sentinel: str = "FIM") -> str | None:
    print(f"{prompt} (termine com uma linha só com {sentinel})")
    lines: list[str] = []
    try:
        while True:
            line = input()
            if line.strip() == sentinel:
                return "\n".join(lines)
            lines.append(line)
    except (EOFError, KeyboardInterrupt):
        print()
        return None

def choose(prompt: str, options: list[str]) -> int | None:
    for i, opt in enumerate(options, 1):
        print(f"  {i}) {opt}")
    ans = ask(prompt)
    if ans is None:
        return None
    try:
        n = int(ans)
    except ValueError:
        print("  → escolha inválida, digite o número.")
        return -1
    if not 1 <= n <= len(options):
        print("  → fora do intervalo.")
        return -1
    return n - 1

# --- sessão ---------------------------------------------------------------

class Session:
    def __init__(self, log_path: str = DEFAULT_LOG):
        self.writer = EventLogWriter(log_path=log_path)
        self.fsm = FSM(event_writer=self.writer)
        self.log_path = log_path

    def status(self) -> None:
        print("\n— Status da sessão —")
        print(f"  estado atual: {self.fsm.state}")
        print(f"  estados: {', '.join(STATES)}")
        print(f"  run_id: {self.writer.run_id}")
        print(f"  trace_id: {self.writer.trace_id}")
        print(f"  contrato: {CONTRACT_SOURCE}")
        print(f"  event-log: {self.log_path}")
        print(f"  eventos na sessão: {len(self.fsm.log)}")
        if self.fsm.log:
            print(f"  último: {self.fsm.log[-1]}")

    def fsm_step(self) -> None:
        print(f"\n— FSM — estado atual: {self.fsm.state}")
        events = valid_events_for(self.fsm.state)
        if not events:
            print("  (nenhum evento válido a partir daqui; use synthesize/accept ou reinicie a sessão)")
            return
        idx = choose("Evento", events)
        if idx is None:
            return
        if idx == -1:
            return
        event = events[idx]
        print("\n  Contexto — escolha um preset ou JSON próprio:")
        presets = list(ctx_presets())
        pidx = choose("Preset", presets + ["JSON próprio", "vazio (defaults)"])
        if pidx is None:
            return
        if pidx == -1:
            return
        if pidx == len(presets):
            raw = ask('JSON de contexto, ex. {"evidence_status": "current"}', "{}")
            if raw is None:
                return
            try:
                ctx_data = parse_ctx_json(raw)
            except ValueError as e:
                print(f"  → {e}")
                return
        elif pidx == len(presets) + 1:
            ctx_data = {}
        else:
            ctx_data = ctx_presets()[presets[pidx]]
        guards_raw = ask("Guardas a checar (ex. G-H3,G-H10 — Enter = nenhuma)", "")
        if guards_raw is None:
            return
        guards = [g.strip() for g in guards_raw.split(",") if g.strip()] or None
        before = self.fsm.state
        ok = self.fsm.event(event, Ctx(**ctx_data), guards=guards)
        print(f"\n  {'OK' if ok else 'BLOQUEADO/INVÁLIDO'}: {before} --{event}--> {self.fsm.state}")
        print(f"  registro: {self.fsm.log[-1]}")

    def fval_decision(self) -> None:
        print("\n— Decisão F_VAL (precedência P0..P5) —")
        print("  Responda as perguntas; Enter aceita o default.")
        classe = ask("Classe de autonomia (A/B/C)", "B")
        if classe is None:
            return
        irr = ask("Ação irreversível? (s/n)", "n")
        if irr is None:
            return
        gate = ask("Gate Classe C confirmado? (s/n)", "n")
        if gate is None:
            return
        conf = ask("Há conflito material entre fontes? (s/n)", "n")
        if conf is None:
            return
        crit = ask("Crítico/segurança ou dado sensível? (s/n)", "n")
        if crit is None:
            return
        ctx = Ctx(classe_autonomia=classe.upper(), irreversible_action=irr.lower() == "s",
                  gate_confirmed=gate.lower() == "s", conflicting_sources=conf.lower() == "s",
                  critical_security=crit.lower() == "s")
        print(f"\n  decisão: {decide_fval(ctx)}")

    def summary_check(self) -> None:
        print("\n— Validar resumo de subagente (R1-R11) —")
        mode = choose("Fonte do resumo", ["Colar texto", "Arquivo .md"])
        if mode is None or mode == -1:
            return
        if mode == 0:
            text = ask_multiline("Cole o resumo")
            if text is None:
                return
        else:
            path = ask("Caminho do arquivo")
            if path is None:
                return
            try:
                text = Path(path).expanduser().read_text(encoding="utf-8")
            except OSError as e:
                print(f"  → não consegui ler: {e}")
                return
        res = validate_summary(text)
        print(f"\n  local: {'OK' if not res['local_errors'] else res['local_errors']}")
        if res["repo_available"]:
            print(f"  repo:  {'OK' if res['repo_ok'] else res['repo_errors']}")
        else:
            print("  repo:  indisponível (só local vale aqui)")
        print(f"  concordância local vs repo: {'sim' if res['agreement'] else 'NÃO — investigar'}")

    def budget_check(self) -> None:
        print("\n— Orçamento de contexto C0-C6 —")
        print("  budgets (input): " + ", ".join(f"{k}≤{v}" for k, v in BUDGETS.items()))
        classe = ask("Classe (C0..C6)", "C2")
        if classe is None:
            return
        raw = ask("Tamanho da entrada em caracteres (ou texto, que eu conto)", "")
        if raw is None:
            return
        try:
            chars = int(raw)
        except ValueError:
            chars = len(raw)
        try:
            res = check_budget(classe.upper(), chars)
        except ValueError as e:
            print(f"  → {e}")
            return
        print(f"\n  tokens_est ≈ {res['tokens_est']} | input ≤ {res['input_budget']} | "
              f"output ≤ {res['output_budget']} | cap {res['effective_cap']}")
        print(f"  dentro do orçamento: {'sim' if res['dentro_do_orcamento'] else 'NÃO — truncar P5→P4, nunca P0-P2'}")
        fp = ask("Checar fast-path? (s/n)", "n")
        if fp is None or fp.lower() != "s":
            return
        print("  fast-path: " + ("sim" if fast_path_eligible(
            classe.upper(), gate_classe_c=False, ambiguidade_critica=False,
            conflito_gh4=False, envio_externo=False,
            mudanca_estado_formal=False, evidencia_verificavel=True)
            else "não — precisa C0-C2 e todos os critérios §3.1"))

    def mission_check(self) -> None:
        print("\n— Validar mission_contract —")
        mode = choose("Fonte", ["Colar JSON", "Arquivo .json"])
        if mode is None or mode == -1:
            return
        if mode == 0:
            raw = ask_multiline("Cole o JSON")
            if raw is None:
                return
        else:
            path = ask("Caminho do arquivo")
            if path is None:
                return
            try:
                raw = Path(path).expanduser().read_text(encoding="utf-8")
            except OSError as e:
                print(f"  → não consegui ler: {e}")
                return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            print(f"  → JSON inválido: {e}")
            return
        agent = ask("Agente (@general / @code-implementer / outro)", "@general")
        if agent is None:
            return
        if not mission_contract_required(agent, output_nao_trivial=True):
            print("  → mission_contract não é obrigatório para este agente/tarefa.")
            return
        errs = mc_validate(data, agent, output_nao_trivial=True)
        print(f"\n  {'OK' if not errs else errs}")

    def show_log(self) -> None:
        print("\n— Log da sessão (em memória) —")
        if not self.fsm.log:
            print("  (vazio — nenhum evento ainda)")
        for entry in self.fsm.log:
            print(f"  {entry}")
        print(f"\n— Event-log persistido ({self.log_path}) —")
        for line in read_log_tail(self.log_path):
            print(f"  {line}")
        if not read_log_tail(self.log_path):
            print("  (arquivo ainda não existe ou está vazio)")

    def run_tests_menu(self) -> None:
        print("\n— Testes do executor — rodando…")
        try:
            rc, tail = run_tests()
        except subprocess.TimeoutExpired:
            print("  → tempo esgotado (120s)")
            return
        print(tail)
        print(f"\n  exit: {rc} ({'OK' if rc == 0 else 'FALHOU'})")

    def fixtures_menu(self) -> None:
        print("\n— Fixtures reais do repo (Fase 7) —")
        rows = fixtures_report()
        ok = sum(1 for r in rows if r["ok"])
        for r in rows:
            print(f"  [{'OK' if r['ok'] else 'FALHOU'}] {r['area']}/{r['fixture']}: {r['detail']}")
        print(f"\n  {ok}/{len(rows)} concordam com o repo")
        print("  (a divergência conhecida de delegation-plan está em STATUS_FASE7.md)")

    # --- arquivos: ler / editar / instalar ---
    def _pick_root(self) -> Path | None:
        roots = project_roots()
        names = list(roots)
        idx = choose("Repo", [f"{n}  ({roots[n]})" for n in names])
        if idx is None or idx == -1:
            return None
        return roots[names[idx]]

    def files_browse(self) -> None:
        root = self._pick_root()
        if root is None:
            return
        cur = root
        print("\n— Navegar arquivos — comandos: número=entrar/ver, ..=voltar, /=raiz, b=buscar, q=voltar ao menu")
        while True:
            print(f"\n  [{cur.relative_to(root) if cur != root else '.'}]")
            try:
                entries = list_dir(cur)
            except OSError as e:
                print(f"  → não consegui listar: {e}")
                return
            for i, e in enumerate(entries, 1):
                mark = "/" if e["dir"] else f"  ({e['size']} bytes)"
                print(f"  {i}) {e['name']}{mark}")
            ans = ask("Comando")
            if ans is None or ans.lower() == "q":
                return
            if ans == "..":
                cur = cur.parent if cur != root else root
                continue
            if ans == "/":
                cur = root
                continue
            if ans.lower() == "b":
                needle = ask("Buscar texto")
                if needle is None:
                    return
                hits = search_text(root, needle)
                if not hits:
                    print("  (nada encontrado)")
                for h in hits:
                    print(f"  {h['file']}:{h['line']}: {h['text']}")
                continue
            try:
                n = int(ans)
            except ValueError:
                print("  → digite o número, .., /, b ou q.")
                continue
            if not 1 <= n <= len(entries):
                print("  → fora do intervalo.")
                continue
            target = cur / entries[n - 1]["name"]
            if entries[n - 1]["dir"]:
                cur = target
                continue
            # ver arquivo, paginado
            start = 1
            while True:
                lines, total = read_file_lines(target, start, 50)
                print(f"\n  — {target.relative_to(root)} (linhas {start}-{start + len(lines) - 1} de {total}) —")
                for i, line in enumerate(lines, start):
                    print(f"  {i:4} | {line}")
                if start + 50 > total:
                    break
                nxt = ask("Enter=próximas 50 linhas, q=fechar arquivo", "")
                if nxt is None or nxt.lower() == "q":
                    break
                start += 50

    def files_edit(self) -> None:
        root = self._pick_root()
        if root is None:
            return
        rel = ask("Arquivo a editar (caminho relativo à raiz, ex. scripts/deterministic/README.md)")
        if rel is None:
            return
        try:
            path = safe_path(root, rel)
        except ValueError as e:
            print(f"  → {e}")
            return
        if not path.is_file():
            create = ask(f"{rel} não existe. Criar arquivo novo? (s/n)", "n")
            if create is None or create.lower() != "s":
                return
            lines: list[str] = []
        else:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"\n— Editando {path.relative_to(root)} ({len(lines)} linhas) —")
        print("  comandos: s <n> <texto> | i <n> <texto> | d <n> | a <texto> | w=salvar | q=sair sem salvar")
        print("  (nada é gravado até você digitar w)")
        dirty = False
        while True:
            for i, line in enumerate(lines, 1):
                print(f"  {i:4} | {line}")
            cmd = ask("editar")
            if cmd is None or cmd.lower() == "q":
                print("  → saído sem salvar." if dirty else "  → nada a salvar.")
                return
            if cmd.lower() == "w":
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
                print(f"  → salvo: {path.relative_to(root)} ({len(lines)} linhas)")
                return
            try:
                lines = apply_line_edit(lines, cmd)
                dirty = True
            except ValueError as e:
                print(f"  → {e}")

    def install_menu(self) -> None:
        print("\n— Instalar / desinstalar —")
        print("  1) Instalar em ambiente temporário (seguro, padrão Fase 8)")
        print("     OPENCODE_HOME=/tmp/opencode-interface-install/opencode-home, HOME falso")
        print("  2) Desinstalar do ambiente temporário")
        print("  3) Instalar no HOME real (cria ~/.opencode e ~/.agents/skills; exige confirmação digitada)")
        ans = ask("Opção", "1")
        if ans is None:
            return
        if ans == "1":
            rc, tail = run_install(temp=True)
            print(tail)
            print(f"\n  exit: {rc} ({'OK' if rc == 0 else 'FALHOU'})")
        elif ans == "2":
            rc, tail = run_uninstall(temp=True)
            print(tail)
            print(f"\n  exit: {rc} ({'OK' if rc == 0 else 'FALHOU'})")
        elif ans == "3":
            conf = ask("Digite INSTALAR-REAL para confirmar a instalação no HOME real", "")
            if conf is None or conf != "INSTALAR-REAL":
                print("  → cancelado (confirmação não confere).")
                return
            rc, tail = run_install(temp=False)
            print(tail)
            print(f"\n  exit: {rc} ({'OK' if rc == 0 else 'FALHOU'})")
        else:
            print("  → opção inválida.")

MENU = [
    ("FSM — avançar um evento", "fsm_step"),
    ("FSM — decisão em F_VAL (P0..P5)", "fval_decision"),
    ("Validar resumo de subagente (R1-R11)", "summary_check"),
    ("Orçamento de contexto C0-C6", "budget_check"),
    ("Validar mission_contract", "mission_check"),
    ("Ver log da sessão / event-log", "show_log"),
    ("Rodar testes do executor", "run_tests_menu"),
    ("Validar contra fixtures reais", "fixtures_menu"),
    ("Status da sessão / contrato", "status"),
    ("Arquivos — navegar e ler", "files_browse"),
    ("Arquivos — editar (editor de linhas)", "files_edit"),
    ("Instalar / desinstalar", "install_menu"),
]  # 0 = Sair (fora da lista, impresso à parte)

def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Interface de terminal do executor determinístico.")
    ap.add_argument("--log", default=DEFAULT_LOG, help="Caminho do JSONL do event-log")
    args = ap.parse_args(argv)
    sess = Session(log_path=args.log)
    print("OpenCode Orchestrator — executor determinístico (terminal)")
    print(f"Contrato: {CONTRACT_SOURCE}")
    print(f"Event-log: {args.log}  (fail-open; Ctrl-C/Ctrl-D sai)")
    while True:
        print("\n— Menu —")
        for i, (label, _) in enumerate(MENU, 1):
            print(f"  {i}) {label}")
        print("  0) Sair")
        ans = ask("Opção", "")
        if ans is None:
            print("Saindo.")
            return 0
        try:
            n = int(ans)
        except ValueError:
            print("  → digite o número da opção.")
            continue
        if n == 0:
            print("Saindo.")
            return 0
        if not 1 <= n <= len(MENU):
            print("  → opção fora do intervalo.")
            continue
        _, method = MENU[n - 1]
        try:
            getattr(sess, method)()
        except Exception as e:  # noqa: BLE001 - a sessão não pode cair por erro de uma opção
            print(f"  → erro na opção ({type(e).__name__}: {e}); a sessão continua.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
