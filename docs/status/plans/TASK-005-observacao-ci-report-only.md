# Plano — TASK-005 Observação ruído/latência step report-only em CI real

## Objetivo/contexto
Observar ruído/latência do step report-only em CI real (F4) antes de promoção a bloqueante.

## Escopo (inclui/fora)
- **Inclui:** definição/coleta de janela de observação em CI real, registro de ruído/latência e decisão.
- **Fora:** promoção do gate (TASK-006).

## Passos (dependências/dono)
1. Definir janela/métrica de observação (ruído/latência) — dono: maintainer. (pendente)
2. Coletar execuções reais de CI — dono: maintainer. (pendente)
3. Registrar evidência e decisão de promoção/defer — dono: maintainer. (pendente)
- Dependências: CI real disponível; [LACUNA] janela/critério quantitativo.

## Critérios de aceite/evidência esperada
- Janela de observação definida/coletada em CI real.
- Ruído/latência registrados com evidência.
- Decisão de promoção/defer registrada.
- Evidência esperada: [LACUNA] execuções reais de CI e métricas de ruído/latência.

## Riscos/[LACUNA]/rollback
- Riscos: promoção prematura sem evidência. [LACUNA] limiar de baixo ruído.
- Rollback: manter report-only; deferir promoção.

## Status do plano
rascunho

## Link da task
- Task: `TASK-005` em `docs/status/project-tasks.json`
- `plan_ref`: `docs/status/plans/TASK-005-observacao-ci-report-only.md`
