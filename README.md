# `opencode-orchestrator`

Repositório portátil do ecossistema **OpenCode Orchestrator**: agentes, referências de fonte da verdade (SoT), scripts de validação, templates sanitizados e skills empacotadas para replicação em outro ambiente.

## Visão geral

Este repositório organiza o sistema em componentes portáveis:

- **16 agentes na raiz** (`*.md`): prompts de agente consumidos pelo OpenCode.
- **`references/`**: referências SoT (contratos, FSM, templates, manifesto e políticas canônicas).
- **`scripts/`**: scripts de validação/lint e githooks.
- **`skills/`**: skills versionadas no repo (estratégia **S3 parcial**).
- **`templates/`**: exemplos sanitizados de configuração (sem segredos).
- **`install/`**: scripts de instalação/desinstalação para compatibilidade de runtime.
- **`docs/`**: documentação de portabilidade e operação.

> O contrato detalhado de layout, symlinks, instalação e troubleshooting está em [`docs/PORTABILITY.md`](docs/PORTABILITY.md).

## Agentes (raiz)

Os 16 agentes mantidos na raiz do repositório:

| Agente | Papel |
|---|---|
| `arch-analyst.md` | Análise de arquitetura, dependências e integrações |
| `code-implementer.md` | Implementação, refatoração e correção de bugs |
| `core-analyst.md` | Análise profunda de implementação vs. documentação |
| `data-analyst.md` | Análise de dados, ML e pipelines |
| `gerente-produto.md` | Product Owner / valor, backlog e critérios de aceite |
| `gerente-projeto.md` | Gestão de projeto, escopo, cronograma e governança |
| `governance-analyst.md` | Governança, conformidade e quality gates |
| `orchestrator-agent.md` | Orquestração de delegação e fluxo operacional |
| `planner.md` | Planejamento técnico/PSD, requisitos e backlog |
| `prompt-architect.md` | Engenharia de prompts e contexto determinístico |
| `quality-analyst.md` | Qualidade, testes, dívida técnica e anti-patterns |
| `quality-gate-scaffold.md` | Automação de quality gates e CI/CD |
| `session-commit.md` | Organização de commits granulares por contexto |
| `skill-library-manager.md` | Descoberta/carregamento de skills locais |
| `skillhub-invoker.md` | Invocação de skills via SkillHub |
| `tech-lead.md` | Liderança técnica, arquitetura e qualidade de entrega |

## Skills (S3 parcial)

As skills são versionadas diretamente no repositório em `skills/` (sem submódulo), conforme decisão do mantenedor.

### Incluídas (7)

- `critica-construtiva`
- `external-agent-consultation`
- `kimi-webbridge`
- `knowledge-graph-extractor`
- `monitor-opencode`
- `notas-revisao-tecnica`
- `psio-diagnostico-iterativo`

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

O fluxo de instalação previsto é via script:

```bash
bash install/install.sh
```

O instalador deve ser idempotente, aplicar symlinks de compatibilidade com guarda contra sobrescrita de diretórios reais e configurar hooks do repo quando aplicável.

Para remoção segura dos symlinks criados pelo instalador:

```bash
bash install/uninstall.sh
```

> Antes de executar em ambiente real, consulte [`docs/PORTABILITY.md`](docs/PORTABILITY.md) para o contrato completo de instalação/desinstalação, backups e rollback.

## Variáveis de ambiente

| Variável | Default | Descrição |
|---|---|---|
| `OPENCODE_HOME` | `$HOME/.opencode` | Raiz do runtime OpenCode e ponto de compatibilidade para `references/` e `scripts/`. |
| `AGENTS_SKILLS_HOME` | `$HOME/.agents/skills` | Diretório de skills consumido pelo runtime; por padrão pode apontar para `<repo>/skills` via symlink. |

Recomendação: em scripts, docs e configurações portáveis, use essas variáveis ou paths relativos ao repo; evite caminhos absolutos pessoais.

## Portabilidade e segurança

- O contrato de portabilidade está em [`docs/PORTABILITY.md`](docs/PORTABILITY.md).
- Templates de configuração devem ser sanitizados (`templates/*.example`) antes de publicação.
- Publicação remota (`git remote add`, `gh repo create`, `git push`) é ação **Classe C** e exige autorização explícita do mantenedor, além de gate de segredos.

## Licença

Distribuído sob licença MIT. Veja [`LICENSE`](LICENSE).
