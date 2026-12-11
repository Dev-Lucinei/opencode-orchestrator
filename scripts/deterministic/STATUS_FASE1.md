# Fase 1 — concluída em 2026-12-11

> Status histórico (fase concluída). Estado atual consolidado: ver README.md e STATUS_DOCS.md.

## O que foi feito
- Copiado o protótipo v2, sem alterações de lógica, para
  `scripts/deterministic/` dentro do clone local do repo
  (`workspace/opencode-orchestrator/`, commit base `cbc286f`).
- `diff -r` entre `workspace/opencode-orchestrator-prototypes/v2/` e
  `scripts/deterministic/` vazio, exceto o `__init__.py` adicionado.
- Arquivos:
  - `orchestrator_fsm.py`, `summary_validator.py`,
    `context_budget.py`, `mission_contract.py`
  - `run_tests.py`, `tests/test_deterministic.py`,
    `tests/__init__.py`, `__init__.py`
  - `README.md`, `INTEGRACAO.md` (originais do v2)

## Teste executado (só código próprio, nenhum script do repo)
```bash
cd workspace/opencode-orchestrator/scripts/deterministic
python3 run_tests.py
```
Resultado: `Ran 24 tests in 0.002s`, `OK`, exit 0.

## O que NÃO foi feito nesta fase
- Nenhuma alteração em `Makefile`, CI, pre-commit, `orchestrator-agent.md`,
  SoTs, `contracts/` ou `install/`.
- Nenhum script do repo foi executado (`validate-*.py`, `lint_prompts.py`,
  `make audit`, `pytest` do repo, `install.sh`).
- Nenhum commit, branch ou push (estado na data da fase; ver HEAD/working tree atual). Trabalho só no clone local do sandbox.
- Fase 2 (gerar tabelas a partir de `schemas/*.json` e criar
  `contracts/fsm.v1.json`) ainda não começou.
