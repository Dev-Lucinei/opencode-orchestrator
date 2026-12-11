# Plano — TASK-004 PR/commit/push/publicação MVP

## Objetivo/contexto
Empacotar mudanças do MVP em commit/PR/push/publicação conforme política Classe C.

## Escopo (inclui/fora)
- **Inclui:** preparação de PR/commit/push/publicação somente com autorização e gates.
- **Fora:** push direto em master; bypass de hooks/gates (`--no-verify` proibido).

## Passos (dependências/dono)
1. Obter autorização explícita do mantenedor (Classe C) — dono: maintainer. (bloqueado)
2. Confirmar gates de publicação PASS (secret-scan, CI P0 verde, branch protection, escopo declarado) — dono: maintainer. (bloqueado)
3. Criar branch/PR e realizar squash-merge conforme runbook — dono: maintainer. (bloqueado)
- Dependências: autorização Classe C; gates de publicação PASS.

## Critérios de aceite/evidência esperada
- Autorização explícita do mantenedor (Classe C) registrada.
- Gates de publicação PASS.
- PR/merge realizados sem `--no-verify` e sem push direto em master.
- Evidência esperada: [LACUNA] autorização explícita; [LACUNA] evidência de gates/PR/CI.

## Riscos/[LACUNA]/rollback
- Riscos: publicação sem gate/autorização (proibido). [LACUNA] janela/PR alvo não definido.
- Rollback: fechar PR/reverter merge conforme runbook; não force-push em master.

## Status do plano
bloqueado

## Link da task
- Task: `TASK-004` em `docs/status/project-tasks.json`
- `plan_ref`: `docs/status/plans/TASK-004-publicacao-pr.md`
