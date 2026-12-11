# Integração local — registro histórico (já integrado)

> **Status:** histórico. A integração do protótipo v2 no repo foi concluída
> nas Fases 1-8 (commit base `0fd0a3d`) e S1-S3 estão aplicados no working
> tree local (não commitados). Este arquivo preserva o plano original como
> rastreabilidade; **não** é instrução prescritiva ativa.

## Contexto de segurança (histórico)

O clone inicial falhou numa checagem de risco de execução do runtime.
As execuções de scripts do repo (`scripts/*.py`, `make`, `pytest`,
`install/install.sh`) foram realizadas apenas nos escopos autorizados das
fases, em sandbox, sem `--force` e sem tocar no `$HOME` real. Publicação
continua Classe C (sem commit/push/merge por este fluxo).

## Estado real (pós-integração)

Artefatos integrados no repo (paths reais):
- Executor: `scripts/deterministic/orchestrator_fsm.py`,
  `contract_loader.py`, `repo_validators.py`, `event_log.py`,
  `fsm_cli.py`, `summary_validator.py`, `context_budget.py`,
  `mission_contract.py`, `interface_terminal.py`, `run_tests.py`,
  `tests/`.
- Contrato/schema: `contracts/fsm.v1.json`, `schemas/fsm.v1.schema.json`.
- Validador S3: `scripts/validate-fsm-contract.py` (schema + paridade SoT).
- ADR: `docs/adr/ADR-002-deterministic-fsm-executor.md`.
- Testes: `scripts/deterministic/run_tests.py` (107 testes, unittest) e
  suíte pytest do repo em `tests/` (inclui testes S1-S3).

## Passos originais (registro) — status

1. **Copiar protótipo v2 para `scripts/deterministic/`** — concluído (Fase 1).
2. **Substituir literais por leitura de contrato JSON** — concluído (Fase 2:
   `contracts/fsm.v1.json` + `contract_loader.py`).
3. **Ligar executor aos validadores do repo** — concluído (Fase 3:
   `repo_validators.py`; promoção de report-only a bloqueante permanece
   condicionada aos critérios da matriz §5.3 / decisão registrada).
4. **Persistir event-log JSONL** — concluído (Fase 4: `event_log.py`,
   fail-open, idempotente).
5. **Rodar suíte do repo em sandbox e comparar** — concluído nas fases/S4
   (ver evidências em STATUS_* e README).
6. **Testar install em `$OPENCODE_HOME` temporário** — concluído (Fase 8,
   smoke em layout temporário; sem tocar no HOME real).

## Limitações conhecidas (ainda válidas)

- R2/R5/R6/R7 processuais/semânticos; A-014/A-015 heurísticos.
- Token proxy `ceil(chars/4)` [PREMISSA]; sem telemetria real.
- Sem integração com runtime OpenCode, `@explore`/`@general`, ou board.
- P9 `max=12` é [PREMISSA] do SoT; confirmar com mantenedor.
- Namespaces distintos: precedência FSM `P0-P5` vs prioridades de contexto
  `P0-P2` (`precedence` vs `context_priority`).
- Executor/validadores report-only: camada consultável, não enforcement runtime.

## Referências

- `scripts/deterministic/README.md` (estado atual consolidado)
- `scripts/deterministic/STATUS_DOCS.md` (registro de atualização docs)
- `docs/adr/ADR-002-deterministic-fsm-executor.md`
- `docs/ARCHITECTURE.md` §5.3 (matriz canônica de gates)
