# ADR-002 — Executor determinístico FSM (consultável, report-only)

- **Status:** Aceito (implementado no repo; enforcement runtime = `[LACUNA]`)
- **Data:** 2026-12-11
- **Base:** commit `0fd0a3d` (docs Fase 8) + working tree S1+S2 não commitados (`test_s1_default_safe.py`, hardening `gate-readiness.py`/`test_gate_readiness.py`/`pytest.ini`/`Makefile`/`orchestrator-agent.md`/`fsm_cli.py`/`orchestrator_fsm.py`/`contract_loader.py`/docs)

## Contexto

A FSM `F_IN..F_SYN` era normativa em texto (`references/fsm-orchestrator.md`) sem executor consultável. Isso gerava drift potencial entre prompt, contrato e validação manual. O objetivo foi criar uma camada determinística **consultável** (não enforcement runtime) para avaliar transições/guardas antes de mudança de estado.

## Decisão

1. **Contrato executável derivado do SoT:** `contracts/fsm.v1.json` (+ `schemas/fsm.v1.schema.json`) espelha estados, transições, guardas G-H1..G-H10, precedência P0..P5, contadores D4 e P9. O SoT textual (`references/fsm-orchestrator.md`, `references/orcamento-contexto-adaptativo.md`) prevalece em conflito; divergência deve registrar `[LACUNA]`.
2. **Executor stdlib:** `scripts/deterministic/` (`contract_loader.py`, `orchestrator_fsm.py`, `fsm_cli.py`, `event_log.py`) avalia transições/guardas/contadores. `fsm_cli.py` é a interface consultável; exit 0 aceita, 1 bloqueada, 2 uso/parse, 3 contrato inválido.
3. **Fail-closed de contrato:** contrato presente mas inválido => erro estruturado/exit 3, sem fallback silencioso (S1.4). Contrato ausente no caminho automático => fallback hardcoded permitido (com marcação), preservando operação report-only.
4. **Delegação, não duplicação:** executor delega G-H3/G-H4/G-H10/R11/D4 e validação de resumos aos validadores do repo quando aplicável; não reimplementa semântica duplicada.
5. **Validador de paridade (S3):** `scripts/validate-fsm-contract.py` (stdlib) valida schema mínimo + paridade contrato↔SoT FSM/orçamento; âncora ausente falha com `[LACUNA]` explícita.
6. **Report-only:** `make deterministic`, `make validate-deterministic`, `make validate-fsm-contract` e suíte determinística ficam report-only/best-effort; CI step "Deterministic FSM (report-only)" com `continue-on-error: true`. Sem promoção a bloqueante.

## Alternativas consideradas

- Enforcement runtime no OpenCode (rejeitado nesta fase: `[LACUNA runtime]`, sem evidência técnica de integração).
- Duplicar regras D4/G-H no executor sem delegar (rejeitado: drift).
- Validar schema via `jsonschema` externo (rejeitado: dependência; usado validador mínimo stdlib).

## Consequências

- Positivo: sinal determinístico observável, paridade contrato/SoT verificável, fail-closed para contrato inválido.
- Limite: não impede violação em runtime; consulta ao `fsm_cli` é normativa no prompt, não bloqueio técnico externo.
- Promoção a bloqueante (Classe C): exige 0 falso positivo em 10 execuções CI consecutivas ou 14 dias, fixtures estáveis, decisão registrada, atualização sincronizada matriz/CI/Makefile/pre-commit/branch protection.

## Evidência

- `contracts/fsm.v1.json`, `schemas/fsm.v1.schema.json`
- `scripts/deterministic/orchestrator_fsm.py`, `scripts/deterministic/fsm_cli.py`, `scripts/deterministic/contract_loader.py`, `scripts/deterministic/event_log.py`
- `scripts/validate-fsm-contract.py`, `tests/test_validate_fsm_contract.py`, `tests/test_deterministic_fsm_executor.py`
- `make validate-deterministic`, `python3 scripts/deterministic/run_tests.py`
