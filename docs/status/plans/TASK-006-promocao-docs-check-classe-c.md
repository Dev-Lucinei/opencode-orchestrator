# Plano — TASK-006 Promoção docs-check a bloqueante

## Objetivo/contexto
Promover docs-check a gate bloqueante após evidência de baixo ruído e sincronização de governança (Classe C).

## Escopo (inclui/fora)
- **Inclui:** promoção controlada do docs-check para bloqueante com sync de governança.
- **Fora:** promoção sem evidência F4 ou sem autorização Classe C.

## Passos (dependências/dono)
1. Concluir TASK-005 com evidência de baixo ruído — dono: maintainer. (bloqueado)
2. Obter autorização explícita Classe C — dono: maintainer. (bloqueado)
3. Sincronizar §5.3/CI/Makefile/pre-commit/proteção/runbook — dono: maintainer. (bloqueado)
4. Aplicar promoção em PR com gates PASS — dono: maintainer. (bloqueado)
- Dependências: TASK-005; autorização explícita Classe C; sync §5.3/CI/Makefile/pre-commit/proteção/runbook.

## Critérios de aceite/evidência esperada
- Evidência de janela/baixo ruído disponível.
- Sync §5.3/CI/Makefile/pre-commit/proteção/runbook concluído.
- Autorização Classe C registrada.
- Evidência esperada: [LACUNA] evidência de janela/baixo ruído (F4); [LACUNA] PR/sync de governança.

## Riscos/[LACUNA]/rollback
- Riscos: quebra de fluxo por gate ruidoso. [LACUNA] critério de aceitação de baixo ruído.
- Rollback: reverter para report-only em PR de correção.

## Status do plano
bloqueado

## Link da task
- Task: `TASK-006` em `docs/status/project-tasks.json`
- `plan_ref`: `docs/status/plans/TASK-006-promocao-docs-check-classe-c.md`
