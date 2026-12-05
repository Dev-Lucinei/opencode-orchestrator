# scripts do repo A

Este diretorio contem ferramentas de manutencao dos prompts de agente. O
linter e o hook sao somente-leitura; `validate-sot-manifest.py` tambem le por
padrao, mas pode atualizar o manifesto quando usado com `--update`.

## `lint_prompts.py`

Linter que verifica frontmatter e referencia runtime nos prompts `.md` de nivel
superior. A fonte global e `~/.config/opencode/AGENTS.md`; o manifesto
`$OPENCODE_HOME/references/sot-manifest.json` e validado com
`validate-sot-manifest.py`, incluindo existencia e SHA-256 das SoTs ativas.
Referencias a contrato, mapa SDLC e ledger removidos nao sao mais requisitos.

Além dessas verificações, o linter invoca `validate-architecture-contract.py`
(R12, contrato de arquitetura) e `validate-skills.py` (R13, skills gate:
estrutura/frontmatter de `skills/*/SKILL.md` e mapeamento em README/AGENTS/
orchestrator/skills/README). Falhas são reportadas como ERRO e bloqueiam o commit.
Para evitar dupla execução quando R12/R13/SoT rodam como gates nomeados separados
(CI/pre-commit), use `--skip-r12`, `--skip-r13` e/ou `--skip-sot`; o comportamento
padrão (sem skips) permanece inalterado.

```bash
python3 $OPENCODE_HOME/scripts/lint_prompts.py                 # usa o diretorio atual
python3 $OPENCODE_HOME/scripts/lint_prompts.py --root /caminho # aponta para outra copia
python3 $OPENCODE_HOME/scripts/lint_prompts.py --verbose       # imprime o resumo
python3 $OPENCODE_HOME/scripts/lint_prompts.py --sot-manifest references/sot-manifest.json
python3 $OPENCODE_HOME/scripts/lint_prompts.py --root . --verbose --skip-r12 --skip-r13 --skip-sot  # evita duplicação quando R12/R13/SoT rodam como gates separados
```

O codigo de saida e 0 quando nao ha ERRO e 1 quando ha pelo menos um ERRO. Os
AVISO nao alteram o codigo de saida. O linter le apenas os `.md` da raiz e
valida as fontes canonicas externas sem atualiza-las.

## `validate-architecture-contract.py`

Validador estático (somente leitura) dos invariantes de contrato de arquitetura
do Orchestrator. Consome o manifesto declarativo versionado
[`contracts/architecture-anchors.v1.json`](../contracts/architecture-anchors.v1.json)
(fonte canônica das âncoras/inventário/checks; GAP-04 Inc 1, paridade 1:1) e
verifica, com âncoras estruturadas:

- inventário de 18 prompts `*.md` na raiz (denylist de docs), incluindo
  `orchestrator-agent.md` e 17 subagentes; `explore.md`/`general.md` não devem
  existir na raiz;
- `prompt-architect` roteado em `orchestrator-agent.md` (§4/lista de
  especialistas) e listado em `README.md` e `docs/ARCHITECTURE.md`;
- nomenclatura sem ambiguidade: não usar `Categoria B/C` como rótulo de destino;
  `Classe A/B/C` permanece reservada para autonomia;
- presença de âncoras canônicas em SoTs (`fsm-orchestrator.md` §0/§1.1/§1.2/§3.0/§3.1/§3.2;
  `delegacao-e-board.md` §4 D3);
- referências cruzadas mínimas (boot matrix §1.1, cadência §1.2, rollback §3.2, delegação §4, contadores D4/R11).

```bash
python3 scripts/validate-architecture-contract.py --root . --verbose
# opcional: manifesto explícito
python3 scripts/validate-architecture-contract.py --root . --manifest contracts/architecture-anchors.v1.json --verbose
```

O código de saída é 0 quando não há ERRO e 1 quando há pelo menos um ERRO.
Achados usam o formato `R12 arquivo:linha [SEVERIDADE] mensagem`. O manifesto
ausente/inválido é reportado como ERRO R12 determinístico.

## `validate-skills.py`

Validador estático (somente leitura) do gate de skills empacotadas (P1-B/R13).
Verifica:

- diretórios diretos em `skills/` com `SKILL.md` (dir sem `SKILL.md` => ERRO);
- frontmatter YAML delimitado por `---`; campos obrigatórios `name` e
  `description` (ERRO se ausentes/vazios); `name` deve corresponder ao
  diretório; `type` deve ser `skill` se presente (ausente => AVISO; valor
  inválido => ERRO); `version` e `tags` ausentes/vazios => AVISO;
- mapeamento do nome da skill em `README.md`, `AGENTS.md`,
  `orchestrator-agent.md` e `skills/README.md` (ausência => ERRO).

```bash
python3 scripts/validate-skills.py --root . --verbose
```

O código de saída é 0 quando não há ERRO e 1 quando há pelo menos um ERRO.
Achados usam o formato `R13 arquivo:linha [SEVERIDADE] mensagem`.

## `validate-contract-schemas.py` (report-only, W5-min)

Validador stdlib-only de contratos/schemas (DP-4, `delegation-plan`, `mission-contract`, `context-budget`, `ext-registry-event`). Política atual: **report-only em CI** (step `Contract validators (report-only)`, `continue-on-error: true`, em `p0-contracts`) + **Makefile target** (`make validate-contracts`); **pre-commit não bloqueante**. Governança report-only (owner, cadência de revisão, critérios objetivos de promoção a bloqueante): ver matriz canônica em [`docs/ARCHITECTURE.md` §5.3](../docs/ARCHITECTURE.md#53-matriz-can%C3%B4nica-de-gates-p0-w5-min) (fonte única; não duplicar norma aqui). Sinal estável: `python3 -m pytest -q tests/test_validate_contract_schemas.py tests/test_validate_subagent_summary.py`.

```bash
python3 scripts/validate-contract-schemas.py --type dp4-summary --input <path|-> [--strict] [--json]
```

## `validate-subagent-summary.py` (report-only, W5-min)

Validador opcional de Resumo do Subagente (R1-R11, A-014/A-015). Política atual: **report-only em CI** (step `Contract validators (report-only)`, `continue-on-error: true`, em `p0-contracts`) + **Makefile target** (`make validate-contracts`); **pre-commit não bloqueante**. Governança report-only (owner, cadência de revisão, critérios objetivos de promoção a bloqueante): ver matriz canônica em [`docs/ARCHITECTURE.md` §5.3](../docs/ARCHITECTURE.md#53-matriz-can%C3%B4nica-de-gates-p0-w5-min) (fonte única; não duplicar norma aqui). Sinal estável: `python3 -m pytest -q tests/test_validate_contract_schemas.py tests/test_validate_subagent_summary.py`.

```bash
python3 scripts/validate-subagent-summary.py --input <path|->
```

## Testes

Testes unitários do validador de contrato de arquitetura (stdlib `unittest`,
sem dependências externas) e testes pytest dos validadores/linter:

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 -m pytest -q
```

Os testes cobrem casos positivos no repo atual e negativos com fixtures
temporárias, incluindo integração do linter com os validadores (R12/R13).

## `githooks/pre-commit`

Hook pre-commit versionado (subset P0, A-009/A-010/A-012). Fonte canônica da matriz de gates: [`docs/ARCHITECTURE.md` §5.3](../docs/ARCHITECTURE.md#53-matriz-can%C3%B4nica-de-gates-p0-w5-min) (não duplicar regra normativa aqui).

Escopo canônico de ShellCheck: `install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh` (mesmo conjunto em Makefile e CI).

Gates executados pelo hook, nesta ordem:

1. `shellcheck -x install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh` — bloqueia se `shellcheck` ausente ou em falha.
2. `gitleaks protect --staged --redact --exit-code 1` — bloqueia em falha; se `gitleaks` ausente, emite AVISO determinístico acionável (versão pinada/bootstrap) e **não bloqueia por onboarding** (gate determinístico permanece no CI).
3. `python3 scripts/lint_prompts.py --root . --skip-r12 --skip-r13 --skip-sot` (R12/R13/SoT validados como gates nomeados abaixo; sem dupla execução)
4. `python3 scripts/validate-architecture-contract.py --root .`
5. `python3 scripts/validate-skills.py --root .`
6. `python3 scripts/validate-sot-manifest.py --manifest references/sot-manifest.json`
7. `pytest -q` — **opcional**; desabilitado por padrão. Habilite com `PRECOMMIT_FULL=1`.

O hook é somente-leitura e propaga o código de saída: falha em qualquer gate bloqueante imprime o relatório e bloqueia o commit. Não roda harness, mypy, ruff, make nem `pre-commit` framework.

```bash
# Execução equivalente ao hook
bash scripts/githooks/pre-commit
# ou
make precommit
# Com pytest
PRECOMMIT_FULL=1 bash scripts/githooks/pre-commit
```

### Ativação

```bash
git config --local core.hooksPath scripts/githooks
git config --local --get core.hooksPath   # deve imprimir scripts/githooks
```

### Desativação temporária

```bash
git config --local --unset core.hooksPath
```

Reative com o comando de ativação acima.

### Proibido: `--no-verify`

`git commit --no-verify` (e as formas `-n`, `SKIP=...`) é proibido pela política de commit gate deste workspace. Se o hook bloquear, leia a saída literal, corrija a causa raiz e refaça o commit.