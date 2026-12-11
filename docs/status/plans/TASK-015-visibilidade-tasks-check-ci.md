# TASK-015 — Aumentar visibilidade de tasks-check no CI summary/artefato (report-only)

## Objetivo/contexto
Aumentar visibilidade do `tasks-check` no CI: expor resultado no summary e preservar JSON como artefato, sem promover gate (permanece report-only).

## Escopo (inclui/fora)
- **Inclui:** `.github/workflows/ci.yml`, `docs/status/project-tasks.json` (RMT-1), este plano.
- **Fora:** scripts/Makefile/`docs/ARCHITECTURE.md` §5.3, promoção a bloqueante, required checks.

## Passos (dependências/dono)
1. (maintainer) RMT-1: registrar TASK-015 e plano (em_execucao). ✅
2. Capturar saída do tasks-check em `/tmp/opencode/tasks-check.json` no step report-only (tee), mantendo report-only. ✅
3. Incluir `/tmp/opencode/tasks-check.json` no artifact `operational-snapshot-artifacts`. ✅
4. Adicionar indicador de tasks-check no "Summarize outcomes" (leitura de `.ok`/`issues_count` se existir), sem tornar bloqueante. ✅
5. Validar (pytest alvo, docs-check, inspeção diff) e concluir com evidências. ✅

## Critérios de aceite/evidência esperada
- CI summary mostra resultado tasks-check. ✅ (linha adicionada no summary)
- Artefato inclui `tasks-check.json`. ✅ (path no upload-artifact)
- Step permanece report-only/`continue-on-error: true`. ✅
- Sem promoção de gate. ✅
- `pytest`/`docs-check` passam. ✅

## Riscos/[LACUNA]/rollback
- Risco: leitura do JSON no summary falhar em ambiente incomum. Mitigação: fallback `indisponível`/`n/a` sem exit != 0.
- [LACUNA] nenhuma.
- Rollback: reverter mudanças em `.github/workflows/ci.yml` e status/plan.

## Status do plano
concluido

## Link da task
- `docs/status/project-tasks.json` -> `TASK-015`
