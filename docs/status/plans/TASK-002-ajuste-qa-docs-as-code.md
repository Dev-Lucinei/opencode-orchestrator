# Plano — TASK-002 Ajuste QA (docstring + testes ramos de erro)

## Objetivo/contexto
Aplicar ajustes de QA no T6: docstring e testes cobrindo ramos de erro.

## Escopo (inclui/fora)
- **Inclui:** ajuste de docstring e testes de ramos de erro do T6.
- **Fora:** novas features de docs-as-code; promoção de gates.

## Passos (dependências/dono)
1. Ajustar docstring — dono: maintainer. (concluído)
2. Adicionar/corrigir testes de ramos de erro — dono: maintainer. (concluído)
3. Executar suíte alvo e completa — dono: maintainer. (concluído)
- Dependências: TASK-001 (contexto MVP/T6). [LACUNA] detalhamento formal.

## Critérios de aceite/evidência esperada
- Docstring ajustada.
- Testes de ramos de erro adicionados/corrigidos.
- Evidência: `pytest alvo (21 passed) [LACUNA: comando/log exato]`; `suíte completa verde [LACUNA: comando/log exato]`.

## Riscos/[LACUNA]/rollback
- Riscos: logs exatos não registrados. [LACUNA] comando/log exato.
- Rollback: reverter patch de QA; rerun pytest.

## Status do plano
concluido

## Link da task
- Task: `TASK-002` em `docs/status/project-tasks.json`
- `plan_ref`: `docs/status/plans/TASK-002-ajuste-qa-docs-as-code.md`
