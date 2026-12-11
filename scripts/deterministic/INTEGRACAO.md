# Integração local — o que falta para sair do protótipo

## 1. Não executar código do repo sem decisão explícita
O clone falhou numa checagem de risco de execução do runtime.
Antes de rodar `scripts/*.py`, `make audit`, `pytest` do repo ou
`install/install.sh`, o mantenedor deve autorizar explicitamente,
em ambiente isolado, sem `--force` e sem push. Motivo: scripts e
githooks do repo podem executar código ao rodar.

## 2. Passos de integração (ordem sugerida)
1. Copiar `v2/orchestrator_fsm.py`, `summary_validator.py`,
   `context_budget.py`, `mission_contract.py` para
   `scripts/deterministic/` no repo (ou pacote próprio), sem
   importar módulos do repo.
2. Substituir os literais de guardas/contadores/budgets por leitura
   dos schemas em `schemas/*.json` (já lidos como texto aqui) —
   gerar a tabela de transições a partir de um JSON canônico, não
   duplicar à mão.
3. Ligar o executor ao `validate-fsm-guards.py` e
   `validate-subagent-summary.py` existentes: o executor decide,
   os validadores do repo continuam como gates checkáveis.
   Promover `validate-contract-schemas` / `validate-subagent-summary`
   de report-only a bloqueante só após os critérios da matriz §5.3
   (10 execuções CI / 14 dias, 0 falso positivo, decisão registrada).
4. Persistir event-log em JSONL/SQLite com `run_id`/`trace_id`/
   `episode_id`/`goal_key`, append-only, sem segredos.
5. Rodar a suíte do repo (`python3 -m pytest -q`) num sandbox limpo
   e comparar com `python3 run_tests.py` aqui; divergência => SoT
   textual prevalece, registrar `[LACUNA]`.
6. Testar `install/install.sh` num `$OPENCODE_HOME` temporário
   (`OPENCODE_HOME=/tmp/...`), nunca no `$HOME` real, e rodar
   `bash install/smoke-install-portability.sh`.

## 3. Limitações conhecidas deste protótipo
- R2/R5/R6/R7 processuais, A-014/A-015 heurísticos.
- Token proxy `ceil(chars/4)` [PREMISSA]; sem telemetria real.
- Sem integração OpenCode runtime, `@explore`/`@general`, board.
- P9 max=12 é [PREMISSA] do SoT; confirmar com mantenedor.
- Precedência P0-P5 da FSM vs prioridades P0-P2 de contexto são
  namespaces distintos com mesmas letras — manter nomes distintos
  no código (`precedence` vs `context_priority`).
