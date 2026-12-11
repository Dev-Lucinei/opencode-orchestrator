# TASK-012 - F1+F2: política de retenção e archive worker para project-tasks

- **Status do plano:** concluido
- **Task:** `docs/status/project-tasks.json` (TASK-012)
- **Data:** 2026-12-11

## Objetivo/contexto
Implementar higiene de tarefas (T20): política de retenção/arquivamento (F1) e worker de arquivamento dry-run/apply (F2) para `docs/status/project-tasks.json`, sem alterar CI/ARCHITECTURE §5.3.

## Escopo
- Inclui: `docs/status/README.md` (retenção), `docs/status/archive/.gitkeep`, `docs/status/plans/archive/.gitkeep`, `scripts/archive-project-tasks.py`, `Makefile` (`tasks-check`, `tasks-archive`), `tests/test_archive_project_tasks.py`, atualização de task/plan.
- Fora: CI, `docs/ARCHITECTURE.md` §5.3, commit/push, arquivar tasks não concluídas, versionar `/tmp`.

## Passos
1. Registrar RMT-1/RMT-2 (task + plano). OK
2. Criar dirs de archive e documentar política em README. OK
3. Adicionar `make tasks-check` (canônico) e `make tasks-archive` (dry-run default; APPLY para apply). OK
4. Implementar `scripts/archive-project-tasks.py` (stdlib, sem rede, atomic write, idempotente). OK
5. Criar testes pytest para dry-run/apply/idempotência/não-concluídas/keep-done. OK
6. Validar com pytest alvo, suíte completa, dry-run do script e `make docs-check`. OK
7. Atualizar evidências e marcar plano concluído. OK

## Critérios de aceite/evidência esperada
- Política de retenção documentada em `docs/status/README.md`.
- `docs/status/archive/.gitkeep` e `docs/status/plans/archive/.gitkeep` existem.
- `make tasks-check` chama `validate-project-tasks.py --json` (report-only).
- `scripts/archive-project-tasks.py` dry-run não escreve; apply move concluídas excedentes, move planos, atualiza `plan_ref`, atomic, idempotente; não move não-concluídas.
- Testes alvo + `python3 -m pytest -q` + dry-run + `make docs-check` passam.

## Riscos/[LACUNA]/rollback
- Risco: mover plano errado/corromper JSON -> mitigado (atomic write, dry-run default, testes).
- Risco: drift de contagem de "últimas 10 concluídas" -> coberto por teste.
- [LACUNA] nenhuma crítica.
- Rollback: `git restore` arquivos alterados / remover arquivos novos (sem commit).

## Evidências
- `docs/status/README.md:...` seção Retenção/arquivamento
- `docs/status/archive/.gitkeep`, `docs/status/plans/archive/.gitkeep`
- `scripts/archive-project-tasks.py`
- `Makefile` (tasks-check/tasks-archive/.PHONY/reports)
- `tests/test_archive_project_tasks.py`
- `cmd: python3 -m pytest -q tests/test_archive_project_tasks.py tests/test_validate_project_tasks.py | exit=0 | 14 passed`
- `cmd: python3 -m pytest -q | exit=0 | 336 passed, 3 subtests passed`
- `cmd: python3 scripts/archive-project-tasks.py --input docs/status/project-tasks.json --json | exit=0 | {"ok": true, "dry_run": true, "moved_tasks": [], ...}`
- `cmd: make docs-check | exit=0 | [OK] snapshot sem drift / status sem drift`

## Link da task
- `docs/status/project-tasks.json` -> `TASK-012`
