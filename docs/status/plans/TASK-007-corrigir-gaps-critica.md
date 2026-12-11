# Plano — TASK-007: Corrigir gaps da análise crítica (RMT/validador/UX status)

## Objetivo/contexto
Fechar gaps identificados na crítica: validador report-only para `project-tasks.v1`, semântica inequívoca Geração vs Saúde, atalho humano de consulta e lembrete operacional RMT-1.

## Escopo (inclui/fora)
- Inclui: `scripts/validate-project-tasks.py`, `tests/test_validate_project_tasks.py`, ajustes em `scripts/render-operational-status.py` e `scripts/generate-operational-snapshot.py` (docstring/CLI/rótulos), `Makefile` (target `status-open`/`status-show`), `docs/status/README.md` (check de encerramento), atualização de testes se necessário.
- Fora: mudanças em `docs/ARCHITECTURE.md` §5.3, `docs/GUIA/`, `AGENTS.md`, gates bloqueantes, rede, commit/push.

## Passos (dependências/dono)
1. Registrar RMT-1/RMT-2 (TASK-007 + este plano) — maintainer. (feito)
2. Implementar `validate-project-tasks.py` (stdlib, report-only, padrão validate-routing-catalog) + testes.
3. Ajustar render/snapshot para semântica Geração vs Saúde operacional.
4. Adicionar target Makefile `status-show` e lembrete de encerramento no README.
5. Rodar testes alvo, suíte completa e docs-check; atualizar evidências/TASK-007.

## Critérios de aceite/evidência esperada
- Validador valida schema/campos/status/blocked_by/updated_at/ids únicos/plan_ref; exit 0 report-only, 2 uso/parse, 1 com `--strict-exit` quando issues.
- Render mostra `Geração` vs `Saúde operacional` sem ambiguidade; snapshot/CLI explicitam "não indica health PASS/WARN".
- `make status-show` (ou `status-open`) gera status efêmero e imprime caminho+contagens.
- README contém check de encerramento RMT-1.
- Evidência: pytest alvo + `python3 -m pytest -q` + `validate-project-tasks.py --json` + `make docs-check`.

## Riscos/[LACUNA]/rollback
- Risco: ajuste de rótulo quebrar testes de string exata. Mitigação: atualizar testes minimamente.
- Risco: `status-open` colidir com nomes; usar `status-show` claro e documentado.
- [LACUNA] nenhuma.
- Rollback: reverter arquivos do escopo (git diff/revert).

## Status do plano
- Status: concluido
- Link da task: `docs/status/project-tasks.json` (TASK-007)
