# Plano — TASK-001 MVP docs-as-code snapshot efêmero

## Objetivo/contexto
Entregar MVP F1-F3 de docs-as-code: snapshot operacional efêmero (geração/render/fluxo inicial), versionado como fonte curada onde aplicável.

## Escopo (inclui/fora)
- **Inclui:** F1-F3 (snapshot efêmero gerado/renderizado conforme MVP), validação por testes e docs-check.
- **Fora:** publicação/PR (TASK-004), promoção a gate bloqueante (TASK-006).

## Passos (dependências/dono)
1. Implementar fluxo MVP F1-F3 — dono: maintainer. (concluído)
2. Validar com testes/docs-check — dono: maintainer. (concluído)
3. Registrar evidências na task — dono: maintainer. (concluído)
- Dependências: [LACUNA] (não registradas no histórico mínimo).

## Critérios de aceite/evidência esperada
- Snapshot efêmero gerado/renderizado conforme MVP F1-F3.
- Testes e docs-check passando.
- Evidência: `pytest (313 passed, 3 subtests) [LACUNA: comando/log exato]`; `make docs-check OK [LACUNA: log exato]`; nota T4/T5 PASS.

## Riscos/[LACUNA]/rollback
- Riscos: evidência resumida sem log exato. [LACUNA] comando/log exato do pytest e docs-check.
- Rollback: reverter commit/PR do MVP (se aplicável) conforme política do repo; [LACUNA] referência de commit/PR.

## Status do plano
concluido

## Link da task
- Task: `TASK-001` em `docs/status/project-tasks.json`
- `plan_ref`: `docs/status/plans/TASK-001-mvp-docs-as-code.md`
