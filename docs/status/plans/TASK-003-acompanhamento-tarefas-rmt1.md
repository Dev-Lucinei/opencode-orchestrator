# Plano — TASK-003 Acompanhamento de tarefas (RMT-1)

## Objetivo/contexto
Criar fonte versionada de acompanhamento de tarefas (`project-tasks.v1`) e documentação RMT-1; render/docs-status tratado em tarefas posteriores.

## Escopo (inclui/fora)
- **Inclui:** `docs/status/project-tasks.json` (schema `project-tasks.v1`), `docs/status/README.md` com RMT-1, estado inicial realista.
- **Fora:** alterações em scripts/GUIA/AGENTS.md; commit/push.

## Passos (dependências/dono)
1. Criar `docs/status/project-tasks.json` — dono: maintainer. (concluído)
2. Criar `docs/status/README.md` com RMT-1 — dono: maintainer. (concluído)
3. Validar parse/testes/docs-check/docs-status — dono: maintainer. (concluído)
- Dependências: nenhuma bloqueante.

## Critérios de aceite/evidência esperada
- JSON criado com schema `project-tasks.v1` e estado inicial realista.
- README documenta RMT-1.
- Evidência: `docs/status/project-tasks.json`; `docs/status/README.md`; `python3 -m pytest -q (320 passed, 3 subtests)`; `make docs-check (OK)`; `make docs-status (seção Tarefas do projeto/TASK-001..006)`; T9 quality PASS; T10 governance PASS (A1-A10/RMT-1).

## Riscos/[LACUNA]/rollback
- Riscos: deriva entre status manual e realidade. [LACUNA] automação de validação de schema/RMT no CI (futuro).
- Rollback: remover/ajustar arquivos de status em PR dedicado.

## Status do plano
concluido

## Link da task
- Task: `TASK-003` em `docs/status/project-tasks.json`
- `plan_ref`: `docs/status/plans/TASK-003-acompanhamento-tarefas-rmt1.md`
