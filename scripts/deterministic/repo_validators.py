"""Adaptador Fase 3 — executor delega aos validadores do repo.

Validadores do repo (fonte única, não duplicada aqui):
- scripts/validate-fsm-guards.py — evaluate(payload) para
  R11, D4, G-H3, G-H4, G-H10, FAST_PATH, A-015. Importado por
  importlib (o arquivo só define funções; __main__ não executa).
- scripts/validate-subagent-summary.py — parse() + main() CLI.
  O main() não expõe uma função validate(), por isso o resumo é
  validado via subprocesso com o mesmo CLI que o CI usa:
  python3 scripts/validate-subagent-summary.py --input <tmpfile>
  Saída: "OK" ou "INVALID" + linhas "- <erro>". [LACUNA de API:
  se o repo fatorar main() num validate(text), trocar o subprocesso
  por import direto, sem mudar a interface deste módulo.]

Regras:
- Se um validador do repo não for encontrado, as funções retornam
  available=False e o executor usa o fallback local, registrando
  a origem. Nunca silenciar a ausência em produção: os testes
  da Fase 3 exigem available=True no clone do repo.
- Nenhuma alteração nos arquivos do repo. Nenhum gate promovido:
  validate-subagent-summary continua report-only no CI.
"""
from __future__ import annotations
import importlib.util, subprocess, sys, tempfile
from pathlib import Path

def _repo_root() -> Path:
    # scripts/deterministic/ -> repo root = parents[2]
    return Path(__file__).resolve().parents[2]

def _scripts_dir() -> Path:
    return _repo_root() / "scripts"

FSM_GUARDS_PATH = _scripts_dir() / "validate-fsm-guards.py"
SUMMARY_PATH = _scripts_dir() / "validate-subagent-summary.py"

REPO_VALIDATORS_SOURCE = {
    "fsm_guards": str(FSM_GUARDS_PATH),
    "subagent_summary": str(SUMMARY_PATH),
}

_cache: dict = {}

def load_fsm_guards_module():
    """Importa validate-fsm-guards.py por caminho, sem sys.path."""
    if "fsm_guards" in _cache:
        return _cache["fsm_guards"]
    if not FSM_GUARDS_PATH.is_file():
        raise FileNotFoundError(f"validador do repo ausente: {FSM_GUARDS_PATH}")
    spec = importlib.util.spec_from_file_location("repo_validate_fsm_guards", FSM_GUARDS_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"nao foi possivel carregar {FSM_GUARDS_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _cache["fsm_guards"] = mod
    return mod

def evaluate_repo_guard(guard: str, payload: dict) -> dict:
    """Delega a evaluate() do repo. Retorna o dict {ok, guard, decision, findings, ...}."""
    mod = load_fsm_guards_module()
    p = dict(payload)
    p["guard"] = guard
    return mod.evaluate(p)

def ctx_to_payload(ctx, guard: str) -> dict:
    """Mapeia Ctx do executor para o payload que o validador do repo espera."""
    if guard == "G-H3":
        return {"evidence_status": ctx.evidence_status, "proposed_work_status": ctx.proposed_work_status}
    if guard == "G-H4":
        return {"conflicting_sources": ctx.conflicting_sources,
                "proposed_work_status": ctx.proposed_work_status,
                "silent_choice": ctx.silent_choice,
                "conflict_owner": ctx.conflict_owner,
                "action_binary": ctx.action_binary}
    if guard == "G-H10":
        return {"classe_autonomia": ctx.classe_autonomia,
                "irreversible_action": ctx.irreversible_action,
                "gate_confirmed": ctx.gate_confirmed,
                "options": ctx.gate_options,
                "impact": ctx.gate_impact,
                "rollback": ctx.gate_rollback,
                "evidence": ctx.gate_evidence}
    if guard == "R11":
        return {"summary_present": getattr(ctx, "summary_present", True),
                "summary_valid": ctx.summary_valid,
                "redelegacao_resumo_invalido": ctx.counters.get("redelegacao_resumo_invalido", 0)}
    if guard == "A-015":
        return {"status": ctx.proposed_work_status or "done",
                "summary_text": getattr(ctx, "summary_text", "")}
    if guard == "D4":
        return {"counter": getattr(ctx, "d4_counter", "redelegacao_resumo_invalido"),
                "current": ctx.counters.get(getattr(ctx, "d4_counter", "redelegacao_resumo_invalido"), 0)}
    raise ValueError(f"guard sem mapeamento de payload: {guard!r}")

def validate_summary_repo(text: str, timeout: int = 10) -> dict:
    """Valida texto via CLI do repo. Retorna {available, ok, errors, stdout, returncode}."""
    if not SUMMARY_PATH.is_file():
        return {"available": False, "ok": False, "errors": [f"validador ausente: {SUMMARY_PATH}"], "stdout": "", "returncode": 2}
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(text)
        tmp = f.name
    try:
        proc = subprocess.run([sys.executable, str(SUMMARY_PATH), "--input", tmp],
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"available": True, "ok": False, "errors": ["timeout validando resumo no repo"], "stdout": "", "returncode": 2}
    finally:
        Path(tmp).unlink(missing_ok=True)
    out = proc.stdout.strip()
    lines = out.splitlines()
    ok = bool(lines) and lines[0].strip() == "OK"
    errors = [ln[2:].strip() if ln.startswith("- ") else ln.strip() for ln in lines[1:] if ln.strip()]
    return {"available": True, "ok": ok, "errors": errors, "stdout": out, "returncode": proc.returncode}

def compare_summary_validators(text: str, attempt_n: int = 1) -> dict:
    """Compara validador local (summary_validator.validate) com o do repo.

    Retorna {local_errors, repo_errors, agreement, divergences}.
    agreement=True só se os dois concordarem em ok/not-ok.
    Divergências de mensagem, com mesmo veredito, são listadas como
    divergences mas não quebram agreement — o veredito é o contrato.
    """
    from summary_validator import validate as local_validate
    local_errors = local_validate(text, attempt_n=attempt_n)
    repo = validate_summary_repo(text)
    repo_errors = repo["errors"] if repo["available"] else []
    local_ok = not local_errors
    repo_ok = repo["ok"] if repo["available"] else None
    divergences = []
    if repo["available"] and local_ok != repo_ok:
        divergences.append(f"veredito divergente: local ok={local_ok}, repo ok={repo_ok} "
                           f"(local={local_errors}, repo={repo_errors})")
    # attempt_n>=2 é regra só do executor, não do repo: não é divergência
    return {"local_errors": local_errors, "repo_errors": repo_errors,
            "repo_available": repo["available"], "agreement": (repo_ok is None or local_ok == repo_ok),
            "divergences": divergences}
