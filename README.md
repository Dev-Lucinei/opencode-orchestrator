# `opencode-orchestrator`

[![CI](https://github.com/Dev-Lucinei/opencode-orchestrator/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/Dev-Lucinei/opencode-orchestrator/actions/workflows/ci.yml)

Repositório portátil do ecossistema **OpenCode Orchestrator**: agentes, referências de fonte da verdade (SoT), scripts de validação, templates sanitizados e skills empacotadas para replicação em outro ambiente.

## Visão geral

Este repositório organiza o sistema em componentes portáveis:

- **19 prompts de agente na raiz** (`*.md`, incluindo `orchestrator-agent.md`; 18 subagentes): consumidos pelo OpenCode. `@explore` e `@general` são destinos runtime, não prompts versionados na raiz.
- **`references/`**: referências SoT (contratos, FSM, templates, manifesto e políticas canônicas).
- **`contracts/fsm.v1.json` + `schemas/fsm.v1.schema.json`**: contrato executável da FSM (7 estados, 13 transições, G-H1..G-H10, P0..P5, D4, P9, C0-C6) — a fonte normativa continua sendo o SoT em texto; em conflito, o SoT prevalece e registra-se `[LACUNA]`.
- **`scripts/`**: scripts de validação/lint e githooks.
- **`scripts/deterministic/`**: executor determinístico da FSM (ver seção Sistema determinístico abaixo).
- **`skills/`**: skills versionadas no repo (estratégia **S3 parcial**).
- **`templates/`**: exemplos sanitizados de configuração (sem segredos).
- **`install/`**: scripts de instalação/desinstalação para compatibilidade de runtime.
- **`docs/`**: documentação de portabilidade e operação.

> O contrato detalhado de layout, symlinks, instalação e troubleshooting está em [`docs/PORTABILITY.md`](docs/PORTABILITY.md).
> A arquitetura operacional do sistema (Orchestrator, FSM, delegação, contratos e mapa de subagentes) está em [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
> Visualização interativa (HTML): [`docs/architecture-visualizer.html`](docs/architecture-visualizer.html) • GitHub Pages (após merge + Pages ativo em `master`/`docs`): https://dev-lucinei.github.io/opencode-orchestrator/

## Sistema determinístico

A FSM `F_IN..F_SYN` tem, além do SoT em texto, uma camada executável e consultável — **não** é enforcement de runtime do OpenCode. O `orchestrator-agent.md` (§3.9) obriga a consulta ao executor antes de mudar de estado; se o executor bloquear, não se muda de estado; se estiver indisponível, registra-se `[LACUNA]` e segue-se o SoT em texto, sem afirmar validação determinística.

- **Executor**: `scripts/deterministic/orchestrator_fsm.py` — transições, guardas G-H1..G-H10, precedência P0..P5, contadores D4, teto P9 (`max=12`), lendo estados/regras de `contracts/fsm.v1.json`. Contrato inválido é **fail-closed** (erro estruturado, sem fallback silencioso); contrato ausente usa fallback hardcoded sinalizado em `contract_source`/`fallback`.
- **Ponte com os validadores do repo**: `scripts/deterministic/repo_validators.py` — G-H3/G-H4/G-H10/R11/D4 delegados a `scripts/validate-fsm-guards.py` e resumos R1-R11 a `scripts/validate-subagent-summary.py` (sem duplicá-los). G-H3 do repo é mais estrito que o local e prevalece.
- **Event-log**: `scripts/deterministic/event_log.py` — persistência `event-log.v1` JSONL via `append-event-log.py`/`validate-event-log.py`, fail-open (falha no log não bloqueia transição).
- **CLI**: `scripts/deterministic/fsm_cli.py` — `python3 $OPENCODE_HOME/scripts/deterministic/fsm_cli.py --event classify --state F_IN --ctx '{"evidence_status": "current"}'`; aplica por default as guardas checkable (`G-H3,G-H4,G-H7,G-H8,G-H10`), com `--guards` substituindo o conjunto e `--skip-guards` como opt-out explícito. Exit 0 aceita, 1 bloqueada/inválida, 2 uso/parse (inclui guarda desconhecida), 3 contrato inválido (fail-closed). A saída inclui `contract_source`, `fallback` e `guards_applied`.
- **Interface de terminal**: `scripts/deterministic/interface_terminal.py` — menu interativo (FSM, decisão F_VAL, resumo R1-R11, orçamento C0-C6, `mission_contract`, log, testes, fixtures, arquivos, instalar/desinstalar).
- **Validação**: validado contra fixtures reais do repo (resumos DP4 6/6, mission-contracts 4/4, delegation-plans 3/4 — ver divergência documentada em `scripts/deterministic/STATUS_FASE7.md`) e smoke de instalação em layout temporário (Fase 8). Limite conhecido: o executor **não** valida a estrutura de `delegation-plan` em si, só o `mission_contract` de `@general`.

```bash
make deterministic            # testes do executor (report-only)
make validate-deterministic   # valida contrato/schema + smoke do fsm_cli
```

Estado: **report-only** (CI `continue-on-error`, pre-commit não bloqueante); promoção a bloqueante só pelos critérios objetivos da matriz canônica. Detalhes, arquivos e relatórios por fase: [`scripts/deterministic/README.md`](scripts/deterministic/README.md) e `scripts/deterministic/STATUS_FASE1.md` a `STATUS_FASE8.md` + `STATUS_INTERFACE.md`.

## Agentes (raiz)

Os 19 prompts de agente mantidos na raiz do repositório incluem `orchestrator-agent.md` (agente primário) e 18 subagentes. `@explore` e `@general` são destinos fornecidos pelo runtime do OpenCode, não prompts versionados na raiz.

| Agente | Papel |
|---|---|
| `arch-analyst.md` | Análise de arquitetura, dependências e integrações |
| `arbiter.md` | Arbitragem/reconciliação de conflitos, opções e decisão humana rastreável |
| `code-implementer.md` | Implementação, refatoração e correção de bugs |
| `core-analyst.md` | Análise profunda de implementação vs. documentação |
| `data-analyst.md` | Análise de dados, ML e pipelines |
| `gerente-produto.md` | Product Owner / valor, backlog e critérios de aceite |
| `gerente-projeto.md` | Gestão de projeto, escopo, cronograma e governança |
| `governance-analyst.md` | Governança, conformidade e quality gates |
| `orchestrator-agent.md` | Orquestração de delegação e fluxo operacional |
| `planner.md` | Planejamento técnico/PSD, requisitos e backlog |
| `prompt-architect.md` | Engenharia de prompts e contexto determinístico |
| `pr-reviewer.md` | Revisão de Pull Requests com veredito GO/GO CONDICIONADO/NO-GO e evidência por item |
| `quality-analyst.md` | Qualidade, testes, dívida técnica e anti-patterns |
| `quality-gate-scaffold.md` | Automação de quality gates e CI/CD |
| `sdlc-systems-analyst.md` | Evolução do sistema SDLC agêntico, capacidade, roadmap e entregas verificáveis |
| `session-commit.md` | Organização de commits granulares por contexto |
| `skill-library-manager.md` | Descoberta/carregamento de skills locais |
| `skillhub-invoker.md` | Invocação de skills via SkillHub |
| `tech-lead.md` | Liderança técnica, arquitetura e qualidade de entrega |

## Skills (S3 parcial)

As skills são versionadas diretamente no repositório em `skills/` (sem submódulo), conforme decisão do mantenedor. No runtime, `$AGENTS_SKILLS_HOME` permanece um diretório real: o instalador cria symlinks individuais apenas para as skills empacotadas e preserva entradas locais existentes.

### Incluídas (10)

- `challenger-premortem`
- `clarify-requirements`
- `critica-construciva`
- `debugger-debate`
- `external-agent-consultation`
- `kimi-webbridge`
- `knowledge-graph-extractor`
- `loop-spec`
- `monitor-opencode`
- `notas-revisao-tecnica`

### Excluídas do pacote público (2)

Por decisão do mantenedor, as skills abaixo **não são empacotadas** neste repositório e não devem ser tratadas como parte de `skills/`:

- `grill-me`
- `writing-for-agents`

## Pré-requisitos

- `python3`
- `git`
- OpenCode CLI

Dependências opcionais/contextuais (ex.: `gh` para publicação remota Classe C) estão descritas em [`docs/PORTABILITY.md`](docs/PORTABILITY.md).

## Instalação

Clone (ou mova) o repositório para um diretório **fora** de `$OPENCODE_HOME/agent` (ex.: `~/src/opencode-orchestrator`) e execute o instalador a partir desse local:

```bash
git clone <url> ~/src/opencode-orchestrator
bash ~/src/opencode-orchestrator/install/install.sh
```

O instalador é idempotente. Ele cria symlinks de compatibilidade para `references/` e `scripts/`, migra o layout antigo quando necessário (com `--force` e backup) e configura `core.hooksPath` quando aplicável.

Para remoção segura dos symlinks/entradas gerenciadas pelo instalador:

```bash
bash ~/src/opencode-orchestrator/install/uninstall.sh
```

> Antes de executar em ambiente real, consulte [`docs/PORTABILITY.md`](docs/PORTABILITY.md) para o contrato completo e [`docs/RUNBOOK_ROLLOUT_ROLLBACK.md`](docs/RUNBOOK_ROLLOUT_ROLLBACK.md) para rollout/rollback/smoke em sandbox limpa (`bash install/smoke-install-portability.sh`).

### Layout runtime pós-instalação

Após a instalação, o layout esperado no runtime é:

- `$OPENCODE_HOME/agent/` — diretório real com symlinks individuais para os agentes `*.md` do topo do repo (exceto docs raiz: `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `AGENTS.md`).
- `$OPENCODE_HOME/references` — symlink para `<repo>/references`.
- `$OPENCODE_HOME/scripts` — symlink para `<repo>/scripts` (inclui `scripts/deterministic/`, o executor determinístico; o contrato `contracts/fsm.v1.json` é resolvido a partir da raiz do repo).
- `$AGENTS_SKILLS_HOME/` (default: `~/.agents/skills`) — diretório real com symlinks individuais para as skills empacotadas em `<repo>/skills/`, preservando entradas locais não empacotadas (ex.: dirs reais ou symlinks para outros locais).

## Variáveis de ambiente

| Variável | Default | Descrição |
|---|---|---|
| `OPENCODE_HOME` | `$HOME/.opencode` | Raiz do runtime OpenCode e ponto de compatibilidade para `references/` e `scripts/`. |
| `AGENTS_SKILLS_HOME` | `$HOME/.agents/skills` | Diretório real de skills consumido pelo runtime; recebe symlinks individuais para skills empacotadas do repo e preserva entradas locais não empacotadas. |

Recomendação: em scripts, docs e configurações portáveis, use essas variáveis ou paths relativos ao repo; evite caminhos absolutos pessoais.

## CI / Quality Gates (P0)

Fonte canônica da matriz de gates (comandos, superfícies Makefile/pre-commit/CI, blocking/best-effort e evidências): [`docs/ARCHITECTURE.md` §5.3 — Matriz canônica de gates P0 (W5-min)](docs/ARCHITECTURE.md#53-matriz-can%C3%B4nica-de-gates-p0-w5-min). Este README mantém apenas um resumo operacional; não duplique regra normativa aqui.

O workflow de CI está versionado em `.github/workflows/ci.yml`; push/ativação remota no GitHub é ação **Classe C** e exige gates binários (autorização, secret-scan, CI P0 verde). Checklist: [`docs/PUBLISHING_CLASS_C.md`](docs/PUBLISHING_CLASS_C.md). Este repositório não promete CI remoto ativo apenas pela presença do arquivo versionado.

Resumo de comandos (detalhes e política na matriz canônica):

```bash
# lint_prompts com skips: R12/R13/SoT validados como gates nomeados separados (observabilidade, sem dupla execução)
python3 scripts/lint_prompts.py --root . --verbose --portable --skip-r12 --skip-r13 --skip-sot
shellcheck -x install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh
python3 scripts/validate-architecture-contract.py --root . --verbose
python3 scripts/validate-skills.py --root . --verbose
python3 scripts/validate-sot-manifest.py --manifest references/sot-manifest.json
python3 -m pytest -q
make deterministic            # testes do executor (report-only; ver seção Sistema determinístico)
make validate-deterministic   # valida contracts/fsm.v1.json + schemas/fsm.v1.schema.json e smoke do fsm_cli
```

Nota: o lint usa `--sot-manifest references/sot-manifest.json` para determinismo no repo/CI. O escopo canônico de ShellCheck é `install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh` (mesmo conjunto em Makefile, pre-commit e CI). O gate `shellcheck` exige `shellcheck` instalado localmente (ubuntu-latest já inclui; localmente: `apt-get install shellcheck` ou `pip install shellcheck-py`). Validadores de contrato DP-4/A-013 (`validate-contract-schemas.py`, `validate-subagent-summary.py`) estão em **report-only** (CI `continue-on-error` + `make validate-contracts`; pre-commit não bloqueante); promoção a bloqueante após evidência de baixo ruído. Ver matriz canônica.

### Pre-commit (P0 local, paridade com CI)

Detalhes e política na matriz canônica: [`docs/ARCHITECTURE.md` §5.3](docs/ARCHITECTURE.md#53-matriz-can%C3%B4nica-de-gates-p0-w5-min). O hook versionado `scripts/githooks/pre-commit` executa o subset P0 com comportamento determinístico:

- `shellcheck -x install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh` (bloqueia se ausente/falha)
- `gitleaks protect --staged --redact --exit-code 1` (bloqueia em falha; se ausente, aviso acionável com versão pinada/bootstrap e não bloqueia por onboarding — ver seção P2)
- `python3 scripts/lint_prompts.py --root . --skip-r12 --skip-r13 --skip-sot` (R12/R13/SoT como gates nomeados separados; sem dupla execução)
- `python3 scripts/validate-architecture-contract.py --root .`
- `python3 scripts/validate-skills.py --root .`
- `python3 scripts/validate-sot-manifest.py --manifest references/sot-manifest.json`
- `pytest -q` **opcional**: desabilitado por padrão para manter o hook rápido; habilite com `PRECOMMIT_FULL=1`.

Comando equivalente: `make precommit` (ou `PRECOMMIT_FULL=1 make precommit`). O CI permanece canônico e executa o conjunto completo de gates P0.

### Scan de segredos (P2)

O CI inclui o job `secret-scan` em `.github/workflows/ci.yml`, que instala o [gitleaks](https://github.com/gitleaks/gitleaks) (versão pinada no workflow: `8.30.1`) e executa scan no repositório (histórico git, com `fetch-depth: 0`). O job falha se algum segredo for detectado; achados são redigidos (`--redact`).

Execução local (sem sudo; binário em `/tmp`):

```bash
VER="8.30.1"
mkdir -p /tmp/opencode/gitleaks
curl -sSfL "https://github.com/gitleaks/gitleaks/releases/download/v${VER}/gitleaks_${VER}_linux_x64.tar.gz" -o /tmp/opencode/gitleaks/gitleaks.tar.gz
tar -xzf /tmp/opencode/gitleaks/gitleaks.tar.gz -C /tmp/opencode/gitleaks gitleaks
chmod +x /tmp/opencode/gitleaks/gitleaks
/tmp/opencode/gitleaks/gitleaks detect --source . --redact --exit-code 1
```

Para scan leve de mudanças staged (pre-commit): `gitleaks protect --staged --redact --exit-code 1`. O hook `scripts/githooks/pre-commit` executa essa verificação automaticamente quando encontra `gitleaks` em `$GITLEAKS_BIN` (executável), no `PATH`, ou em `/tmp/opencode/gitleaks/gitleaks`. Se ausente, emite aviso determinístico e acionável com versão pinada (`8.30.1`) e comando de bootstrap; o hook **não bloqueia por ausência** para preservar onboarding, enquanto o gate determinístico permanece no CI. Não adicione allowlist/baseline sem justificativa explícita e revisão; se houver falso positivo, prefira correção/contexto documentado.

## Portabilidade e segurança

- O contrato de portabilidade está em [`docs/PORTABILITY.md`](docs/PORTABILITY.md).
- Templates de configuração devem ser sanitizados (`templates/*.example`) antes de publicação.
- Publicação remota (`git remote add`, `gh repo create`, `git push`) é ação **Classe C** e exige autorização explícita do mantenedor, gate de segredos e CI P0 verde. Checklist obrigatório: [`docs/PUBLISHING_CLASS_C.md`](docs/PUBLISHING_CLASS_C.md).

### Branch protection (pré-requisito operacional, governança)

- **Pré-requisito obrigatório antes de merge/publicação remota:** configurar branch protection no GitHub para a branch protegida (`master`) exigindo os checks obrigatórios **`p0-contracts`** e **`secret-scan`** (nomes reais dos jobs em [`.github/workflows/ci.yml`](.github/workflows/ci.yml)) como required status checks.
- **Hook local não substitui proteção de branch/CI:** o pre-commit (`scripts/githooks/pre-commit`) e os gates locais são controles de apoio; a garantia de bloqueio de merge depende de CI remoto verde + branch protection configurada no GitHub.
- **Evidência administrativa necessária:** a configuração de branch protection é externa a este repositório. Não assumir enforcement ativo no GitHub sem evidência administrativa verificável (captura/configuração/API/log do repositório remoto). Na ausência de evidência, registrar `[LACUNA operacional]` e tratar como bloqueio de Classe C (ver [`docs/PUBLISHING_CLASS_C.md`](docs/PUBLISHING_CLASS_C.md), gate G4).

## Licença

Distribuído sob licença MIT. Veja [`LICENSE`](LICENSE).
