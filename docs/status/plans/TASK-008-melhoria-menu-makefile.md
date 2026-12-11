# TASK-008 — Melhorar menu Makefile (help por categorias + aliases Fase A)

- **Status:** concluido
- **Owner:** maintainer
- **Updated at:** 2026-12-10
- **Scope:** `Makefile` (menu/help e aliases canônicos da Fase A)

## Contexto
Melhorar UX do `make help` sem quebrar compatibilidade: help dinâmico por categorias, legenda de status, descrições padronizadas e aliases canônicos.

## Objetivo
- Help dinâmico com seções `##@` e `awk`.
- Legenda curta: bloqueante | report-only | best-effort | efêmero.
- Descrições `##` no padrão `Verbo alvo — efeito [status]`.
- Aliases canônicos Fase A sem remover alvos legados.
- Sem mudança de semântica/flags dos comandos existentes; sem duplicar execução.

## Critérios de aceite
- [x] `make help` mostra categorias.
- [x] Alvos legados continuam.
- [x] `make -n status-check docs-status lint validate` ok.
- [x] `pytest` passa.

## Execução
1. Atualizado `docs/status/project-tasks.json` (TASK-008 em_andamento -> concluido) e criado este plano.
2. Reescrito `Makefile`: categorias `##@`, legenda, descrições padronizadas, aliases canônicos (`status`, `status-check`, `sot-check`, `sot-update`, `test`, `security`, `reports`), target report-only `validate-project-tasks` e agregador `reports` (best-effort). Sem alterar semântica/flags dos alvos existentes.
3. Validação executada.

## Evidências
- `Makefile` (help awk categorias `##@` + legenda; descrições padronizadas; aliases/targets novos; `.PHONY` atualizado).
- `docs/status/project-tasks.json` (TASK-008 concluido).
- `cmd: make help` (exit=0) — mostra categorias e legenda.
- `cmd: make -n lint validate validate-contracts docs-status docs-check state-snapshot status status-check sot-check security reports status-show` (exit=0) — comandos esperados; aliases sem duplicação de receita.
- `cmd: python3 -m pytest -q` (exit=0) — `331 passed, 3 subtests passed`.
- `cmd: make docs-check` (exit=0) — `[OK] snapshot sem drift` / `[OK] status sem drift`.

## Riscos / notas
- Baixo risco: apenas UX/aliases no Makefile; sem alterar scripts/CI/GUIA/ARCHITECTURE §5.3.
- `reports` e `security` são agregadores best-effort/report-only; não tornam checks bloqueantes.
- Nenhum commit/push realizado.
