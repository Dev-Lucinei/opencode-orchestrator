# Fase 2 — concluída em 2026-12-11

> Status histórico (fase concluída). Estado atual consolidado: ver README.md e STATUS_DOCS.md.

## O que foi criado
- `contracts/fsm.v1.json` — contrato canônico executável da FSM:
  7 estados, 13 transições, G-H1..G-H10, precedência P0..P5,
  contadores D4, teto P9 (max=12, warning=0.8), classes C0-C6
  com budgets input/output, effective_cap=8192, token proxy
  `ceil(chars/4)`, fast-path C0-C2.
  Fonte normativa continua sendo o SoT em texto; em conflito,
  o SoT prevalece e registra-se [LACUNA].
- `schemas/fsm.v1.schema.json` — schema JSON Schema draft 2020-12
  do contrato acima (estilo dos demais schemas do repo).
- `scripts/deterministic/contract_loader.py` — resolve o caminho
  (`FSM_CONTRACT_PATH` ou `contracts/fsm.v1.json` a partir da raiz
  do repo), valida o contrato e falha fechado: caminho explícito
  ausente -> FileNotFoundError; JSON/contrato inválido -> ValueError.

## O que mudou no executor
- `orchestrator_fsm.py`: estados, transições, D4, P9_MAX, P9_WARNING
  e PRECEDENCE agora vêm do contrato carregado na importação.
  `CONTRACT_SOURCE` registra a origem. Literais viraram fallback,
  usados só se o contrato não for encontrado.
  `FSM(contract=dict)` permite usar um contrato adulterado por
  instância, sem tocar nos globais — usado nos testes.
- `context_budget.py`: `BUDGETS`, `OUTPUT_BUDGETS` e `EFFECTIVE_CAP`
  agora vêm do contrato. Novo `output_budget_for(classe)`.
- Novos testes: `tests/test_fsm_contract.py` (8 testes).

## Teste executado (só código próprio, nenhum script do repo)
```bash
cd workspace/opencode-orchestrator/scripts/deterministic
python3 run_tests.py
```
Resultado: `Ran 32 tests in 0.006s`, `OK`, exit 0
(24 testes da Fase 1 + 8 novos da Fase 2).
Primeira rodada falhou em 1 teste por ordenação lexicográfica
de `G-H10` no próprio teste; corrigido o teste, não o contrato,
e a segunda rodada passou.
JSON dos dois arquivos novos validado com `json.load`.

## O que NÃO foi feito nesta fase
- Nenhuma alteração em `Makefile`, CI, pre-commit, `orchestrator-agent.md`,
  `validate-fsm-guards.py` / `validate-subagent-summary.py` (Fase 3),
  nem em `install/`.
- Nenhum script do repo foi executado, nenhum commit, branch ou push (estado na data da fase; ver HEAD/working tree atual).
- O protótipo original em `workspace/opencode-orchestrator-prototypes/v2/`
  não foi atualizado — a Fase 2 vive só na cópia integrada em
  `scripts/deterministic/`. Sincronizar v2 com o contrato é trabalho
  futuro, se o mantenedor quiser.
