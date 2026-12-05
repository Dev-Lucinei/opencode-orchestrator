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

## Volta 2 — wiring report-only dos validadores órfãos

- **Objetivo:** fechar os 4 gaps `validador_orfao:*` (open_gaps 7→3) wireando `validate-fsm-guards.py`, `validate-event-log.py`, `append-event-log.py` e `validate-ext-registry.py` em Makefile/CI em modo report-only, sem promoção a bloqueante.
- **cmd:** `python3 scripts/debt-audit.py --json`
- **exit:** `2`
- **open_gaps antes:** `7`
- **open_gaps depois:** `3` (de 8 checks; 5 atendidos) — `validador_orfao:*` (4) fechados.
- **gaps ainda abertos:** `event_log_operacional`, `gate_readiness`, `baseline_s3`
- **gaps atendidos:** `gates_verdes`, `validador_orfao:{validate-fsm-guards.py,validate-event-log.py,append-event-log.py,validate-ext-registry.py}`
- **arquivos tocados:**
  - `tests/fixtures/fsm-guards/valid.json`, `tests/fixtures/fsm-guards/invalid.json` (novos)
  - `tests/fixtures/event-log/valid.jsonl`, `tests/fixtures/event-log/invalid.jsonl`, `tests/fixtures/event-log/append-event.json` (novos)
  - `tests/fixtures/ext-registry/valid.jsonl`, `tests/fixtures/ext-registry/invalid.jsonl` (novos)
  - `tests/test_wired_validators.py` (novo)
  - `Makefile` (targets + `audit` report-only)
  - `.github/workflows/ci.yml` (step `Validators wiring (report-only)`, `continue-on-error: true`)
  - `docs/ARCHITECTURE.md` §5.3, `docs/CONTROLS_MATRIX.md`, `CHANGELOG.md`
  - `docs/loops/.state/enforcement-observability.state.json`, este log
- **decisão:** manter. `LoopGate v1: FAIL` (open_gaps > 0); sucesso não declarado.
- **validações auxiliares:**
  - `make validate-fsm-guards validate-event-log validate-ext-registry event-append-dry-run` → exit 0
  - `python3 -m pytest -q -p no:cacheprovider tests/test_wired_validators.py` → 7 passed
  - `python3 -m pytest -q -p no:cacheprovider` → 191 passed, 3 subtests passed
  - `python3 scripts/validate-gates-matrix.py --root .` → exit 0
  - `python3 scripts/lint_prompts.py --root . --verbose` → exit 0 (18 prompts, 0 erros, 0 avisos)
  - `python3 scripts/validate-architecture-contract.py` → exit 0
  - `python3 scripts/validate-skills.py` → exit 0
  - `python3 scripts/validate-sot-manifest.py --manifest references/sot-manifest.json` → OK 12 SoTs, 4 inventory

## Volta 3 — baseline S3 estruturado + drift

- **Objetivo:** fechar o gap `baseline_s3` (open_gaps 3→2): baseline como objeto JSON no manifest **e** detecção de `baseline_drift` no relatório, preservando a leitura do formato legado.
- **cmd:** `python3 scripts/debt-audit.py --json`
- **exit:** `2`
- **open_gaps antes:** `3`
- **open_gaps depois:** `2` (de 8 checks; 6 atendidos) — `baseline_s3` fechado (`baseline_dict=True, baseline_drift=True`).
- **gaps ainda abertos:** `event_log_operacional`, `gate_readiness`
- **gaps atendidos:** `gates_verdes`, `validador_orfao:{validate-fsm-guards.py,validate-event-log.py,append-event-log.py,validate-ext-registry.py}`, `baseline_s3`
- **arquivos tocados:**
  - `tests/fixtures/s3-payload-real/corpus-manifest.json` (baseline string → objeto)
  - `scripts/validate-s3-corpus-report.py` (`parse_baseline`, `compute_baseline_drift`, `baseline_source/note/drift`)
  - `tests/test_validate_s3_corpus_report.py` (+6 casos: structured, legacy, regressão, unknown string, ausente, saída humana)
  - `docs/RUNBOOK_ROLLOUT_ROLLBACK.md` §9, `CHANGELOG.md`
  - `docs/loops/.state/enforcement-observability.state.json`, este log
- **decisão:** manter. `LoopGate v1: FAIL` (open_gaps > 0); sucesso não declarado. Próximo gap prioritário na volta 4.
- **validações auxiliares:**
  - `python3 -m pytest -q -p no:cacheprovider tests/test_validate_s3_corpus_report.py` → 12 passed
  - `python3 scripts/validate-s3-corpus-report.py --json` → `baseline_source=structured`, `baseline_drift.regression=False`, deltas todos 0


## Volta 4 — gate readiness via artifact

- **Objetivo:** fechar o gap `gate_readiness` (open_gaps 2→1): `scripts/gate-readiness.py` consome o artifact do workflow de métricas (decisão registrada no clarify L4: fonte de dados = artifact de workflow, determinístico, sem rede no cálculo).
- **cmd:** `python3 scripts/debt-audit.py --json`
- **exit:** `2`
- **open_gaps antes:** `2`
- **open_gaps depois:** `1` (de 8 checks; 7 atendidos) — `gate_readiness` fechado (`existe=True, consome_artifact=True`).
- **gaps ainda abertos:** `event_log_operacional` (Classe C: emissão real pelo FSM + ADR + SoT)
- **gaps atendidos:** `gates_verdes`, `validador_orfao:*` (4), `baseline_s3`, `gate_readiness`
- **arquivos tocados:**
  - `scripts/gate-readiness.py` (novo; `--artifact/--collect/--min-runs/--min-days/--json`; exit 0/2/3)
  - `.github/workflows/gate-metrics.yml` (novo; semanal + dispatch, artifact JSON retenção 30 dias)
  - `tests/test_gate_readiness.py` (novo; 7 casos)
  - `docs/ARCHITECTURE.md` §5.3 (nota de prontidão), `docs/CONTROLS_MATRIX.md`, `CHANGELOG.md`
  - `docs/loops/.state/enforcement-observability.state.json`, este log
- **decisão:** manter. `LoopGate v1: FAIL` (open_gaps > 0); sucesso não declarado. Sem promoção de gate (Classe C). Próxima volta: `event_log_operacional`.
- **validações auxiliares:**
  - `python3 -m pytest -q -p no:cacheprovider tests/test_gate_readiness.py` → 7 passed
  - `python3 -m pytest -q -p no:cacheprovider` → 204 passed, 3 subtests passed
  - `python3 scripts/gate-readiness.py --artifact /tmp/opencode/gate-readiness-fixture.json --json` → exit 0 (gate com 12 sucessos/15 dias = READY; demais `sem dados`)
  - `make audit` → exit 0; `lint_prompts.py` → exit 0; `validate-gates-matrix.py --root .` → exit 0; `validate-sot-manifest.py --manifest references/sot-manifest.json` → OK 12 SoTs, 4 inventory
  - `python3 scripts/debt-audit.py --json` → exit 2, `open_gaps=1`

## Volta 5 — emissão fail-open do event log no `F_SYN` (Classe C, terminal)

- **Objetivo:** fechar o gap `event_log_operacional` (open_gaps 1→0): emissão real do event log pelo FSM em `F_SYN`, com política **fail-open**, ADR e mudança mínima de SoT. **Classe C autorizada pelo mantenedor em 2026-12-05** (inclui `validate-sot-manifest --update`).
- **cmd:** `python3 scripts/debt-audit.py --json`
- **exit:** `0`
- **open_gaps antes:** `1`
- **open_gaps depois:** `0` (de 8 checks; 8 atendidos) — `event_log_operacional` fechado (`append-event-log referenciado=True, adr_presente=True`).
- **gaps atendidos:** todos (`gates_verdes`, `validador_orfao:*` (4), `baseline_s3`, `gate_readiness`, `event_log_operacional`)
- **arquivos tocados:**
  - `docs/proposals/adr-event-log-emission.md` (novo; ADR: contexto, fail-open, formato, local do log, privacidade, idempotência, rollback, limites)
  - `scripts/emit-fsyn-event.py` (novo; wrapper fail-open → `append-event-log.py`; `--event-type/--status/--scope-key/--evidence/--dry-run/--log`)
  - `tests/test_emit_fsyn_event.py` (novo; 4 casos: sucesso, log malformado, evento inválido, `--dry-run`)
  - `orchestrator-agent.md` §3.9, `references/fsm-orchestrator.md` §5 (regra mínima de emissão; fail-open; sem segredos)
  - `references/sot-manifest.json` (`--update`; só `fsm-orchestrator` mudou de sha256 + `generated_at`)
  - `docs/CONTROLS_MATRIX.md`, `CHANGELOG.md`
  - `docs/loops/.state/enforcement-observability.state.json`, este log
- **decisão:** manter. `LoopGate v1: OK` (G1–G4); estado terminal **sucesso**. Log de runtime não versionado (default `~/.opencode/logs/event-log.v1.jsonl`).
- **validações auxiliares:**
  - `python3 -m pytest -q -p no:cacheprovider tests/test_emit_fsyn_event.py` → 4 passed
  - `python3 -m pytest -q -p no:cacheprovider` → 208 passed, 3 subtests passed
  - `python3 scripts/emit-fsyn-event.py --event-type fsyn --status done --scope-key test --dry-run` → exit 0
  - `python3 scripts/validate-sot-manifest.py --manifest references/sot-manifest.json` → OK 12 SoTs, 4 inventory
  - `make audit` → exit 0; `lint_prompts.py` → exit 0; `validate-architecture-contract.py` → exit 0; `validate-skills.py` → exit 0; `validate-gates-matrix.py --root .` → exit 0
  - `python3 scripts/debt-audit.py --json` → exit 0, `open_gaps=0`
