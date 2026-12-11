# Sistema determinístico — executor integrado (Fases 1-8 + interface + S1-S3)

Repo: `opencode-orchestrator` — commit base `0fd0a3d`
(`feat: integrar executor determinístico da FSM (report-only)`). O working
tree local contém alterações S1-S3 ainda não commitadas (sem push/merge).

**Estado:** esta pasta é a cópia integrada do protótipo v2 dentro do repo
(Fase 1: cópia sem alteração de lógica; Fases 2-8 e interface de terminal
acrescentadas aqui). O executor lê as regras de `contracts/fsm.v1.json` e
**usa os validadores do próprio repo** (Fase 3: `validate-fsm-guards.py` via
`evaluate()`, `validate-subagent-summary.py` via CLI; Fase 4:
`append-event-log.py` / `validate-event-log.py`) — sem duplicá-los.
Relatórios por fase: `STATUS_FASE1.md` a `STATUS_FASE8.md`,
`STATUS_INTERFACE.md` (históricos; ver nota de consolidação em cada um).

**Estado S1-S3 (working tree, não commitado):**
- **S1 (guardas default/fail-closed/P9):** endurecimento de guardas no executor
  (defaults seguros/fail-closed e tratamento de P9) em
  `scripts/deterministic/contract_loader.py`,
  `scripts/deterministic/orchestrator_fsm.py`,
  `scripts/deterministic/fsm_cli.py`, com teste
  `scripts/deterministic/tests/test_s1_default_safe.py`.
- **S2 (pytest.ini + gate-readiness outcome):** `pytest.ini` escopado para
  `tests/` (sem coletar `scripts/deterministic/tests`); `scripts/gate-readiness.py`
  e `tests/test_gate_readiness.py` ajustados para outcome/report-only.
- **S3 (validate-fsm-contract schema+paridade SoT):** novo
  `scripts/validate-fsm-contract.py` (schema + paridade com SoT) e testes
  `tests/test_validate_fsm_contract.py`,
  `tests/test_deterministic_fsm_executor.py`.

**Aviso de segurança (contexto histórico, Fase 8):** o clone inicial falhou
numa checagem de risco de execução do runtime. Por isso, scripts do repo
(`scripts/*.py`, `Makefile`, `install/install.sh`, `pytest` do repo) só foram
executados dentro do escopo autorizado de cada fase, em sandbox, sem `--force`
e sem tocar no `$HOME` real (Fase 8 usou layout temporário com HOME falso).
O commit base `0fd0a3d` existe; as alterações S1-S3 estão no working tree local
(não commitadas, sem push). Publicação é Classe C.

## Fontes canônicas lidas (texto, sem executar)

- FSM: `references/fsm-orchestrator.md` §1, §2, §3, §3.1, §3.4, §4.3, §4.4, §5
- Resumo: `references/contrato-resumo-subagentes.md` R1-R11, A-014, A-015
- Autonomia: `references/autonomia-e-estados.md`
- Contexto: `references/orcamento-contexto-adaptativo.md` §3, §3.1, §4, §5
- Delegação: `references/delegacao-e-board.md` §1, §4
- Missão: `schemas/mission-contract.v1.schema.json`
- Resumo JSON: `schemas/dp4-summary.v1.schema.json`
- Arquitetura/gates: `docs/ARCHITECTURE.md` §5.3, `Makefile`, `AGENTS.md`
- ADR: `docs/adr/ADR-002-deterministic-fsm-executor.md`

## Correções em relação ao protótipo v1 (placeholders)

- Estados reais são 7, não 8: `F_IN, F_CTX, F_PLAN, F_ROUTE, F_EXEC, F_VAL, F_SYN`.
  Não há `F_DONE`/`F_ABORT` como estado; fechamento é `F_SYN` com
  `status=done|blocked|partial`.
- Guardas reais G-H1..G-H10 são as da tabela §4.3, não G-H1..G-H6 inventadas.
- Precedência P0..P5 é a de §4.4 (P0 segurança, P1 Classe C, P2 contexto,
  P3 PSIO, P4 reconciliação, P5 consulta externa), não uma ordem genérica.
- R1-R11 **não** são 11 campos. São 11 regras sobre um bloco markdown
  `## Resumo do Subagente` (R1 status, R3 done exige evidência, R4
  blocked/partial exigem bloqueios+próxima ação, R8-R10 truncamento,
  R11 redelegar 1x, A-014, A-015).
- Contadores D4 reais (§3.1) e teto P9 (`episode_budget_max=12`,
  warning >=80%, `fechado_por_orcamento`).
- Contexto C0-C6 com budgets reais e P0-P2 intocáveis (prioridades de
  contexto, namespace distinto da precedência P0-P5 da FSM — ambiguidade
  documentada no SoT, preservada aqui com nomes distintos).
- O repo **já tem** validadores determinísticos mínimos:
  `scripts/validate-fsm-guards.py`, `scripts/validate-subagent-summary.py`,
  `scripts/validate-contract-schemas.py` — em **report-only** no CI.
  Este executor não os duplica: compõe-os para provar o padrão, não substitui SoT.

## Arquivos

- `orchestrator_fsm.py` — executor FSM + guardas + contadores D4 + P9 (regras lidas do contrato, fallback local registrado em `CONTRACT_SOURCE`)
- `contract_loader.py` — carrega/valida `contracts/fsm.v1.json`
- `repo_validators.py` — ponte com os validadores do repo (G-H3/G-H4/G-H10/R11/D4 e resumos R1-R11)
- `event_log.py` — persistência `event-log.v1` JSONL (fail-open, `event_id` idempotente)
- `fsm_cli.py` — CLI do executor, ponto de consulta obrigatória do prompt (§3.9); exit 0/1/2
- `summary_validator.py` — parser/validador R1-R11 (markdown, igual em
  espírito ao validador do repo, implementação própria; + `validate_with_repo()` / `compare_with_repo()`)
- `context_budget.py` — classes C0-C6, proxy `ceil(chars/4)`, truncamento (budgets lidos do contrato)
- `mission_contract.py` — validação de `mission_contract` (schema v1)
- `interface_terminal.py` — interface de terminal do executor real (ferramenta manual de mantenedor; ver cabeçalho do módulo)
- `tests/` — unittest, 107 testes (`run_tests.py`)
- `run_tests.py` — runner: `python3 run_tests.py`

## Interface de terminal (executor real)

`interface_terminal.py` — menu interativo que roda o executor de
verdade (os mesmos módulos testados abaixo, sem simulação). Ferramenta
manual de mantenedor (não runtime, não gate CI, não invocada por prompt);
ver cabeçalho do módulo para avisos de superfície de escrita/instalação.

```bash
cd workspace/opencode-orchestrator
python3 scripts/deterministic/interface_terminal.py
# ou pelo layout instalado:
python3 $OPENCODE_HOME/scripts/deterministic/interface_terminal.py
```

Menu: 1 FSM (avançar evento com presets de contexto e guardas),
2 decisão F_VAL (P0..P5), 3 validar resumo R1-R11 (local vs repo),
4 orçamento C0-C6 + fast-path, 5 mission_contract, 6 log da sessão /
event-log, 7 rodar testes, 8 fixtures reais, 9 status,
10 arquivos (navegar e ler), 11 arquivos (editar, editor de linhas),
12 instalar/desinstalar, 0 sair.
Log padrão `/tmp/opencode/event-log.v1.jsonl` (fail-open). Ctrl-C/D sai.

Arquivos: só dentro de `opencode-orchestrator/` e
`opencode-orchestrator-prototypes/`; `..` para fora é rejeitado.
Editar é por linhas (`s/i/d/a`) e só grava com `w`. Instalar usa
ambiente temporário por padrão; instalar no HOME real exige digitar
`INSTALAR-REAL`.

## Como rodar

```bash
cd workspace/opencode-orchestrator
make deterministic            # report-only; esperado: Ran 107 tests, OK
make validate-deterministic   # valida contracts/fsm.v1.json + schemas/fsm.v1.schema.json e smoke do fsm_cli
# ou direto:
python3 scripts/deterministic/run_tests.py
# verificado em 2026-12-11 (working tree S1-S3): Ran 107 tests, OK, exit 0
```

Suíte pytest do repo (venv-audit, escopo `tests/` via `pytest.ini`): 293 passed,
3 skipped, 3 subtests (286 base + 7 novos de S2/S3), exit 0. Os 107 testes
determinísticos acima rodam via `run_tests.py` (unittest).

## O que funciona / limitações

Funciona: transições válidas/inválidas, guardas G-H3/G-H4/G-H9/G-H10,
precedência P0/P1, contadores D4, P9, validação R1/R3/R4/R8/R9/A-014/A-015,
budget C0-C6, mission_contract obrigatório para @general não-trivial,
persistência real de event-log via scripts do repo (fail-open),
validação contra fixtures reais do repo (DP4 6/6, mission-contracts 4/4,
delegation-plans 3/4 — divergência documentada em `STATUS_FASE7.md`),
install/smoke em layout temporário (Fase 8). S1 endurece defaults/fail-closed/P9;
S3 adiciona `validate-fsm-contract.py` (schema + paridade SoT, report-only).

Limitações: R2/R5/R6/R7 processuais/semânticos e não são checkáveis
por código ([LACUNA processual], como no próprio validador do repo);
A-014/A-015 são heurísticos; token proxy é `ceil(chars/4)` [PREMISSA];
o executor não valida a estrutura de `delegation-plan` em si (só o
`mission_contract` de `@general`); não há integração com o runtime
OpenCode, `@explore`/`@general`, ou `task_board.json` — o executor é
uma camada consultável, não enforcement de runtime. Para o plano de
integração histórico, ver `INTEGRACAO.md` (histórico).
