# STATUS_DOCS — Atualização da documentação do repo (sistema determinístico)

> Status histórico (fase concluída). Estado atual consolidado: ver README.md e STATUS_DOCS.md.

Data: 2026-12-11. Autor: Tamakoshi, a pedido de Lucinei ("atualizar a
documentação do repo para refletir o estado atual como sistema
deterministico"). Sem commit, branch ou push nesta fase (estado na data da fase; ver HEAD/working tree atual; publicação é Classe C).

## O que estava desatualizado

- `README.md` (raiz) descrevia o repo só como prompts + SoTs + validadores:
  não mencionava o executor determinístico, o contrato `fsm.v1.json`, o
  `fsm_cli.py`, a interface de terminal, nem os targets
  `make deterministic` / `make validate-deterministic`.
- `docs/ARCHITECTURE.md` §5.3 tinha a linha `deterministic-fsm` como
  "(Fases 1-5)" e evidência só até `STATUS_FASE6.md`; §1, §2 (diagrama),
  §3.3 e §5.2 não mencionavam a camada executável; §9 não registrava o
  executor como camada consultável (nem seus limites).
- `scripts/deterministic/README.md` era o texto do protótipo v2 isolado
  ("só código próprio, sem tocar no repo", 24 testes) — errado para a
  cópia integrada, que usa os validadores do repo (Fases 3-4) e tem
  96 testes.

## Arquivos alterados

- `README.md` — Visão geral: bullets de `contracts/fsm.v1.json` +
  `schemas/fsm.v1.schema.json` e `scripts/deterministic/`; nova seção
  "Sistema determinístico" (executor, ponte com validadores, event-log,
  CLI, interface, validação, report-only); layout runtime: `scripts/`
  inclui `scripts/deterministic/`; comandos CI: `make deterministic` e
  `make validate-deterministic`.
- `docs/ARCHITECTURE.md` — §1: parágrafo da camada determinística;
  §2: nó `DET` no diagrama mermaid; §3.3: nota do executor + exemplo
  de `fsm_cli.py`; §5.2.1 (novo): tabela de `scripts/deterministic/`,
  `contracts/fsm.v1.json` e `schemas/fsm.v1.schema.json`; §5.3: linha
  `deterministic-fsm` atualizada para "(Fases 1-8 + interface)",
  96 testes, evidências `STATUS_FASE8.md` + `STATUS_INTERFACE.md`;
  §9: bullet "Executor determinístico consultável, não enforcement
  runtime" com limites (R2/R5/R6/R7, A-014/A-015 heurísticos, proxy de
  tokens, sem validação estrutural de delegation-plan).
- `scripts/deterministic/README.md` — título/estado (executor integrado,
  Fases 1-8 + interface), aviso de segurança reescrito (execução de
  scripts do repo só no escopo autorizado de cada fase), lista de
  arquivos completa, "Como rodar" com `make deterministic` (96 testes),
  limitações atualizadas (event-log real, fixtures, Fase 8; sem
  enforcement runtime).
- `scripts/deterministic/STATUS_DOCS.md` — este registro.

## O que NÃO mudou

- Nenhum SoT em texto (`references/`), nenhum prompt
  (`orchestrator-agent.md` §3.9 já tinha o bullet da Fase 5), nenhum
  schema/contrato, nenhum `Makefile`/CI/pre-commit, nenhuma regra de
  gate (report-only mantido; sem promoção a bloqueante).
- `AGENTS.md` do repo não precisou de alteração: `README.md` continua
  na `ROOT_DOCS_DENYLIST` do linter (não é tratado como prompt) e o
  instalador continua excluindo-o dos agentes; nenhum doc novo na raiz
  foi criado.

## Verificação (2026-12-11, sandbox) — resultado real

- `make deterministic` — `Ran 96 tests in 11.352s`, `OK`, exit 0.
- `make validate-deterministic` — exit 0 (`fsm.v1.json` +
  `fsm.v1.schema.json OK`, smoke `classify` F_IN → F_CTX, `ok: true`).
- `python3 scripts/validate-gates-matrix.py --root . --verbose` —
  `OK: matriz §5.3 consistente com Makefile/CI/pre-commit (checks B1)`.
- `python3 scripts/validate-architecture-contract.py --root . --verbose`
  — `RESUMO erros=0 avisos=0 regra=R12`.
- `python3 scripts/lint_prompts.py --root .` — **exit 0, sem erros**.
  O erro ambiental/preexistente da Fase 5 (`~/.config/opencode/AGENTS.md`
  ausente) sumiu porque a instalação real do OpenCode v2.5.1 no sandbox
  criou o arquivo (18:37, template do próprio OpenCode).

### Correções que a documentação exigiu nos testes (nada mascarado)

A primeira rodada de `make deterministic` falhou com 3 testes — todos
efeito direto das novas menções aos artefatos nos docs, não regressão
do executor:

1. `test_matriz_53_tem_linha` — o teste pega a *primeira* ocorrência de
   `deterministic-fsm` em ARCHITECTURE.md e exige `report-only` na mesma
   linha. Meu parágrafo novo em §1 continha o literal e virou a primeira
   ocorrência. Correção **no doc**: removido o literal do parágrafo §1
   (virou "ver a matriz canônica §5.3").
2. `test_search_text` — busca `fsm.v1.json` com janela de 5 resultados
   em ordem de caminho; README.md, ARCHITECTURE.md e
   `orchestrator-agent.md` agora mencionam o termo antes de `contracts/`
   e `scripts/deterministic/` na ordem. Correção **no teste**
   (`tests/test_interface_terminal.py`, suíte própria do executor): janela
   5 → padrão (20), com comentário explicando; o invariante mantido é
   "a busca encontra os artefatos determinísticos".
3. `test_run_tests_a_partir_da_raiz` — cascata: o subprocesso rodava a
   suíte com os 2 testes acima falhando. Voltou a passar sem alteração.

## Atualização S4 — consolidação S1-S3 (working tree, 2026-12-11)

Contexto: HEAD `0fd0a3d` no branch `feat/deterministic-fsm`. O working tree
contém S1+S2+S3 não commitados (sem push/merge). Esta seção consolida a
documentação determinística para refletir esse estado.

### S1-S3 aplicados no working tree (fatos)
- **S1:** guardas default/fail-closed/P9 no executor (`contract_loader.py`,
  `orchestrator_fsm.py`, `fsm_cli.py`) + teste
  `scripts/deterministic/tests/test_s1_default_safe.py`.
- **S2:** `pytest.ini` escopado para `tests/`; `scripts/gate-readiness.py` e
  `tests/test_gate_readiness.py` ajustados para outcome/report-only.
- **S3:** `scripts/validate-fsm-contract.py` (schema + paridade SoT) + testes
  `tests/test_validate_fsm_contract.py` e `tests/test_deterministic_fsm_executor.py`.

### Docs novos/atualizados no working tree (S1-S3)
- `docs/adr/ADR-002-deterministic-fsm-executor.md` (novo).
- `docs/CONTROLS_MATRIX.md`, `docs/FUNCTIONAL_MAP.md`, `docs/IMPLEMENTATION_MAP.md` (mapas/matriz atualizados).
- `docs/ARCHITECTURE.md`, `CHANGELOG.md` (atualizados).
- `README.md` (raiz) e `orchestrator-agent.md` (atualizados, working tree).

### Consolidação S4 (esta atualização)
- `scripts/deterministic/README.md` atualizado: estado real S1-S3, contagens
  (107 testes `run_tests.py`; 293 passed/3 skipped/3 subtests no pytest total via
  venv-audit, 286 base + 7 novos), aviso de commit/push qualificado.
- `scripts/deterministic/INTEGRACAO.md` marcado como histórico (integração concluída).
- `scripts/deterministic/STATUS_*.md`: nota de contexto histórico adicionada e
  afirmações de "nenhum commit/push" qualificadas como estado na data da fase.
- `scripts/deterministic/interface_terminal.py`: apenas cabeçalho/docstring
  (classificação como ferramenta manual de mantenedor; sem mudança de comportamento).

### Verificação S4
- `python3 scripts/deterministic/run_tests.py` — 107 OK (exit 0).
- `make lint` — OK (exit 0).
- `python3 scripts/validate-gates-matrix.py --root . --verbose` — OK (exit 0).
