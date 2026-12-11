# TASK-014 — Corrigir atomicidade/reconciliação do archive worker (residual A1)

## Objetivo/contexto
Corrigir residual de atomicidade/reconciliação do `scripts/archive-project-tasks.py`: falha parcial pode deixar archive/active inconsistentes e rerun pode duplicar tasks no archive ou falhar ao reconciliar plano já movido.

## Escopo (inclui/fora)
- **Inclui:** `scripts/archive-project-tasks.py`, `tests/test_archive_project_tasks.py`, `docs/status/project-tasks.json` (RMT-1), este plano.
- **Fora:** CI/ARCHITECTURE §5.3, mudanças de contrato `project-tasks.v1`, dependências externas, rede.

## Passos (dependências/dono)
1. (maintainer) RMT-1: registrar TASK-014 e plano. ✅
2. Implementar escrita segura com temp+promote para archive/active e ordem documentada. ✅
3. Implementar reconciliação no rerun (IDs já arquivados; plan source ausente/destino existe; órfão archive->plans). ✅
4. Adicionar testes de falha parcial/rerun/reconciliação de plano. ✅
5. Rodar testes alvo, suíte completa, dry-run do archive e `make docs-check`. ✅

## Critérios de aceite/evidência esperada
- Falha de escrita não causa duplicação silenciosa no rerun. ✅
- Ordem de escrita segura documentada/implementada (temp+promote). ✅
- Reconciliação simples para estado parcial conhecido (IDs já no archive alvo; plano destino existe/source ausente). ✅
- `pytest` alvo e suíte completa passam; dry-run archive ok; `make docs-check` ok. ✅

## Riscos/[LACUNA]/rollback
- Risco: reconciliação incorreta poderia ocultar inconsistência real. Mitigação: apenas casos determinísticos (IDs já em archive existente; source ausente/destino existente; ref archive apontando para dest ausente com source presente).
- Risco: ordem de promote tem trade-off. Mitigação: temp para ambos, promove archive primeiro, rerun reconcilia por IDs (sem duplicação) e remove do active; documentado no código.
- [LACUNA] nenhuma.
- Rollback: reverter mudanças no script/testes/plano/task.

## Status do plano
concluido

## Link da task
- `docs/status/project-tasks.json` -> `TASK-014`
