# TASK-010 — Fase B: alinhar canônico/alias no menu Makefile

- **Status:** concluido
- **Owner:** maintainer
- **Updated at:** 2026-12-11
- **Scope:** `Makefile` + `docs/status/project-tasks.json` + este plano

## Contexto
Fase B (UX menu Makefile) aprovada: deixar explícito canônico vs alias legado, sem mudar semântica/gates.

## Objetivo
1. Consulta/Status: manter só `help`, `status-show` (canônico consulta), `status-open` (alias legado). Ajustar descrição de `status-open` para "Alias legado de status-show" (não sugerir abrir arquivo).
2. Operação/Estado: agrupar `state-snapshot` (primitivo), `status` (canônico geração, alias docs-status legado), `docs-status` (alias legado de status), `status-check` (canônico verificação), `docs-check` (alias legado de status-check). Descrições explícitas.
3. Consistência interna: em `audit`, usar `sot-check` (canônico) em vez de `validate` internamente (manter target `validate`). Manter comportamento.
4. Clareza de escopo: `reports` mencionar "não inclui lint/test/sot-check (use check/audit)". `audit` explicitar "bloqueantes + best-effort + subset report-only". `security` explicitar agregador de primitivos best-effort.
5. Não remover/renomear alvos legados. Não mudar dependências/semântica/exit codes. Não duplicar execução.

## Critérios de aceite
- [x] help deixa claro canônico vs alias
- [x] alvos legados funcionam
- [x] audit usa naming canônico internamente
- [x] sem mudança em CI/hook/ARCHITECTURE §5.3
- [x] pytest/docs-check passam

## Execução
1. Atualizado `docs/status/project-tasks.json` (TASK-010 em_andamento -> concluido) e criado este plano (RMT-1).
2. Editado `Makefile` (cirúrgico): `status-open` descrição ajustada (alias legado, sem "abrir"); `audit` descrição explicitada (bloqueantes+best-effort+subset report-only) e chamada interna trocada para `sot-check` (canônico) mantendo `validate` como target; `security` descrição como agregador de primitivos best-effort; `reports` descrição esclarece que não inclui lint/test/sot-check (use check/audit); Operação/Estado reordenada/descrições explicitadas (state-snapshot primitivo; status canônico/docs-status alias legado; status-check canônico/docs-check alias legado) sem mudar receitas/deps/exit codes.
3. Validação executada.

## Evidências
- `Makefile:26` (`status-open` = alias legado de status-show; não sugere abrir arquivo).
- `Makefile:40-47` (`audit` = bloqueantes + best-effort + subset report-only; usa `sot-check` internamente; `validate` preservado).
- `Makefile:98` (`security` = agregador de primitivos best-effort shellcheck+secrets).
- `Makefile:147` (`reports` = report-only; não inclui lint/test/sot-check; use check/audit).
- `Makefile:163-184` (Operação/Estado: `state-snapshot` primitivo; `status` canônico/alias legado docs-status; `docs-status` alias legado com receita; `status-check` canônico/alias legado docs-check; `docs-check` alias legado com receita).
- `cmd: make help` (exit=0) — canônico/alias explícitos em Consulta/Status e Operação/Estado.
- `cmd: make -n check audit security reports status status-check docs-status docs-check status-show status-open lint sot-check validate` (exit=0) — audit mostra `==> sot-check`/chama `sot-check`; check sequencial lint+sot-check+test; legados resolvem.
- `cmd: python3 -m pytest -q` (exit=0) — `331 passed, 3 subtests passed in 38.12s`.
- `cmd: make docs-check` (exit=0) — `[OK] snapshot sem drift` / `[OK] status sem drift`.

## Riscos / notas
- Baixo risco: mudanças de UX/descrição/ordem no Makefile; sem alterar dependências, receitas, exit codes ou gates.
- Nenhum alvo legado removido/renomeado; `validate` preservado.
- Sem mudança em `.github/workflows/ci.yml`, `scripts/githooks/pre-commit`, `docs/ARCHITECTURE.md` ou GUIA.
- Nenhum commit/push realizado.
