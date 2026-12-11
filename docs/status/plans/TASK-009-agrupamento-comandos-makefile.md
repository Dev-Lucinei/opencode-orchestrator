# TASK-009 — Agrupar comandos Makefile por intenção (aliases/agregadores)

- **Status:** concluido
- **Owner:** maintainer
- **Updated at:** 2026-12-10
- **Scope:** `Makefile` (agrupamento por intenção, aliases/agregadores; Fase A.2)

## Contexto
Reduzir redundância visual e facilitar uso diário agrupando comandos semelhantes, preservando alvos legados.

## Objetivo
- Adicionar `check` (agrupador rápido bloqueante local): `lint` + `sot-check` + `test` (sequencial).
- Garantir `reports` agrupando report-only relevantes existentes (contracts, gates, s3, fsm-guards, event-log, ext-registry, routing-catalog, routing-event, append-dry-run, project-tasks), mantendo best-effort onde já era.
- Simplificar redundância visual em Consulta/Status (manter `help`, `status-show/status-open`; mover `status`/`status-check` para Operação/Estado) sem quebrar comandos.
- Manter `audit` como suíte ampla local.
- Não remover legados; sem alterar scripts/CI/GUIA/ARCHITECTURE §5.3.

## Critérios de aceite
- [x] Comandos semelhantes agrupados.
- [x] Legados preservados.
- [x] `make help` claro.
- [x] `pytest`/`docs-check` ok.

## Execução
1. Atualizado `docs/status/project-tasks.json` (TASK-009 em_andamento) e criado este plano.
2. Editado `Makefile`: adicionado `check` (lint+sot-check+test sequencial, bloqueante) em Qualidade/Gates; movidos `status`/`status-check` para Operação/Estado; Consulta/Status ficou com `help`, `status-show`, `status-open`; `reports` já agrupava todos report-only relevantes listados (mantido). `.PHONY` atualizado.
3. Validação executada.

## Evidências
- `Makefile:1` (`.PHONY` inclui `check`).
- `Makefile:10-28` (Consulta/Status contém apenas `help`, `status-show`, `status-open`).
- `Makefile:34-37` (`check` bloqueante: lint -> sot-check -> test, sequencial).
- `Makefile:147-158` (`reports` agrega report-only: contracts, gates, s3, fsm-guards, event-log, ext-registry, event-append-dry-run, routing-catalog, routing-event, project-tasks; best-effort).
- `Makefile:160-178` (Operação/Estado contém `state-snapshot`, `docs-status`, `docs-check`, `status`, `status-check`).
- `cmd: make help` (exit=0) — categorias/legenda; `check` em Qualidade/Gates; `status/status-check` em Operação/Estado; Consulta/Status sem redundância.
- `cmd: make -n check reports security status status-check` (exit=0) — check sequencial (lint/sot-check/validate/test); reports inclui todos report-only listados; status/status-check resolvem para docs-status/docs-check.
- `cmd: python3 -m pytest -q` (exit=0) — `331 passed, 3 subtests passed in 37.56s`.
- `cmd: make docs-check` (exit=0) — `[OK] snapshot sem drift` / `[OK] status sem drift`.

## Riscos / notas
- Baixo risco: apenas UX/agrupadores no Makefile; sem alterar scripts/CI/GUIA/ARCHITECTURE §5.3.
- `check` é bloqueante (falha se algum passo falhar); `reports` permanece report-only/best-effort; `audit` preservado.
- Nenhum alvo legado removido.
- Nenhum commit/push realizado.
