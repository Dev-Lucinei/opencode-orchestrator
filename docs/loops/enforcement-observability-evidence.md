# Evidência — loop enforcement-observability

Referência da spec: [`enforcement-observability-loop.md`](./enforcement-observability-loop.md).
Fonte da verdade do gate: `docs/loops/.state/enforcement-observability.state.json` (não duplicar o `LoopGate v1` aqui).

## Volta 1 — bootstrap do check externo

- **Objetivo:** criar `scripts/debt-audit.py` (read-only, stdlib, `--json`/`--help`) implementando a fórmula de `open_gaps`; registrar baseline e evidência.
- **cmd:** `python3 scripts/debt-audit.py --json`
- **exit:** `2`
- **open_gaps antes:** `n/a (check_ausente)` — o script não existia antes desta volta.
- **open_gaps depois:** `7` (de 8 checks; `gates_verdes` atendido, `make audit` exit 0)
- **gaps abertos:** `validador_orfao:{validate-fsm-guards.py,validate-event-log.py,append-event-log.py,validate-ext-registry.py}`, `event_log_operacional`, `gate_readiness`, `baseline_s3`
- **gaps atendidos:** `gates_verdes`
- **arquivos tocados:**
  - `scripts/debt-audit.py` (novo)
  - `docs/loops/.state/enforcement-observability.state.json` (novo)
  - `docs/loops/enforcement-observability-evidence.md` (novo)
- **decisão:** manter. `LoopGate v1: FAIL` (open_gaps > 0); sucesso não declarado.
- **validações auxiliares:**
  - `python3 -m py_compile scripts/debt-audit.py` → `compile_ok`
  - `python3 scripts/debt-audit.py --help | head -5` → usage/docstring ok
  - `python3 scripts/lint_prompts.py --root . --verbose` → exit 0
