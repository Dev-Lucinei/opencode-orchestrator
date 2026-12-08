# Contrato de Portabilidade — `opencode-orchestrator`

Este documento define o contrato de portabilidade do repositório. O objetivo é permitir que o sistema (agentes, referências SoT, scripts, templates e skills empacotadas) seja replicável em outro ambiente sem dependência de caminhos pessoais hardcoded.

## 1. Layout esperado

### 1.1 Layout do repositório (fonte)

O repositório deve ficar **fora** de `$OPENCODE_HOME/agent` (ex.: `~/src/opencode-orchestrator` ou qualquer diretório de trabalho escolhido pelo usuário). O instalador é executado a partir desse repo.

```text
<repo>/                        # ex.: ~/src/opencode-orchestrator
├── *.md                       # Agentes no topo do repo (exceto docs raiz)
├── references/                # Fontes de verdade (SoT), manifestos e contratos
├── scripts/                   # Scripts de validação/lint/githooks
├── skills/                    # Skills versionadas no repo (S3 parcial)
├── templates/                 # Exemplos sanitizados (sem segredos)
├── install/                   # Instalador/desinstalador
│   ├── install.sh
│   └── uninstall.sh
├── docs/
│   └── PORTABILITY.md
├── README.md
├── LICENSE
└── .gitignore
```

### 1.2 Layout runtime pós-instalação (novo)

```text
$OPENCODE_HOME/                 # default: ~/.opencode
├── agent/                      # DIR REAL (não symlink para o repo inteiro)
│   ├── arch-analyst.md         # symlink -> <repo>/arch-analyst.md
│   ├── ...                     # um symlink por agente *.md do topo do repo
│   └── tech-lead.md            # (docs raiz do repo NÃO são symlinkados)
├── references                  # symlink -> <repo>/references
└── scripts                     # symlink -> <repo>/scripts

$AGENTS_SKILLS_HOME/            # default: ~/.agents/skills, DIR REAL
├── critica-construciva         # symlink -> <repo>/skills/critica-construciva
├── ...                         # symlinks individuais para skills empacotadas
├── grill-me                    # entrada local preservada (exemplo; não empacotada)
└── writing-for-agents          # entrada local preservada (exemplo; não empacotada)
```

## 2. Variáveis de ambiente e defaults

| Variável | Default | Finalidade |
|---|---|---|
| `OPENCODE_HOME` | `$HOME/.opencode` | Raiz do runtime OpenCode. Contém `agent/` (dir real), `references/` e `scripts/` (symlinks para o repo). |
| `AGENTS_SKILLS_HOME` | `$HOME/.agents/skills` | Diretório real de skills consumido pelo runtime/agentes. Recebe symlinks individuais para skills empacotadas, preservando entradas locais. |
| `OPENCODE_CONFIG_DIR` | `$HOME/.config/opencode` | Diretório de configuração do OpenCode (ex.: `AGENTS.md`, `opencode.json`). Usado por templates/validações quando aplicável. |

Regras:
- Em documentação e scripts portáveis, preferir `$OPENCODE_HOME`, `$AGENTS_SKILLS_HOME` e paths relativos à raiz do repo.
- Não hardcodar caminhos pessoais absolutos (ex.: `/home/<usuario>/...`).
- Em contexto de repo, paths de manifesto SoT devem ser interpretados conforme o contrato do validador (preferencialmente relativos à raiz do repo).

## 3. Contrato de symlinks e diretórios

### 3.1 Tabela de symlinks/dirs

| Caminho no runtime | Tipo | Origem/Conteúdo | Observação |
|---|---|---|---|
| `$OPENCODE_HOME/references` | symlink | `<repo>/references` | Compatibilidade com referências SoT |
| `$OPENCODE_HOME/scripts` | symlink | `<repo>/scripts` | Compatibilidade com scripts/githooks |
| `$OPENCODE_HOME/agent/` | dir real | symlinks individuais para `<repo>/*.md` do topo, exceto docs raiz (`README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `AGENTS.md`) | Novo layout; nunca symlinkar o repo inteiro |
| `$AGENTS_SKILLS_HOME/` | dir real | symlinks individuais para `<repo>/skills/<name>` (exceto `README.md`) | Preserva skills locais não empacotadas |

### 3.2 Seleção de agentes

- Selecionar apenas arquivos `*.md` no topo de `$REPO_ROOT` (não recursivo).
- Denylist de docs raiz: `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `AGENTS.md` (não symlinkar como agentes; coerente com `ROOT_DOCS_DENYLIST` do linter).
- Para cada agente selecionado, criar/atualizar `$OPENCODE_HOME/agent/<basename> -> $REPO_ROOT/<basename>`.
- **Stale cleanup:** remover apenas symlinks `*.md` em `$OPENCODE_HOME/agent/` que apontem para dentro de `$REPO_ROOT` mas cujo basename não esteja mais na seleção atual. Não remover arquivos reais, diretórios, ou symlinks que apontem fora do repo.

### 3.3 Migração e guardas de `$OPENCODE_HOME/agent`

- `$OPENCODE_HOME/agent` deve ser um diretório real no layout novo (`mkdir -p`).
- Se `$OPENCODE_HOME/agent` for symlink apontando para dentro do repo (layout antigo): com `--force`, fazer backup e remover o symlink, depois criar dir real e popular symlinks individuais; sem `--force`, falhar com instrução clara.
- Se `$OPENCODE_HOME/agent` for dir real e contiver `.git` (repo git no caminho canônico, caso pré-migração): **falhar com segurança** e instrução explícita para mover o repo primeiro. Não sobrescrever/apagar o repo.
- Se for dir real normal: gerenciar apenas symlinks de agentes conforme seleção/stale cleanup.
- Nunca fazer `ln -sfn "$REPO_ROOT" "$OPENCODE_HOME/agent"` no novo layout.

### 3.4 Guardas de `$AGENTS_SKILLS_HOME`

- Default `$HOME/.agents/skills`; manter como **diretório real**.
- Se não existir: `mkdir -p`.
- Se for symlink apontando para `$REPO_ROOT/skills` (layout antigo D6): com `--force`, fazer backup do symlink, criar dir real e popular symlinks individuais; sem `--force`, falhar com instrução.
- Se for dir real: para cada entrada em `$REPO_ROOT/skills/` exceto `README.md` (incluir diretórios; tratar outros arquivos de forma segura), criar/atualizar symlink `$AGENTS_SKILLS_HOME/<name> -> $REPO_ROOT/skills/<name>`.
- **Preservar** entradas locais existentes que não apontam para `$REPO_ROOT/skills/*` (incluindo dirs reais e symlinks para outros locais). Não fazer backup/mover o dir inteiro.
- **Stale cleanup conservador:** remover apenas symlinks em `$AGENTS_SKILLS_HOME/<name>` que apontem para `$REPO_ROOT/skills/<name>` quando `<name>` não existir mais no repo. Não tocar outras entradas.

### 3.5 Guardas gerais

- Não sobrescrever diretório real/symlink conflitante sem confirmação explícita ou flag `--force`.
- Com `--force`, mover alvo conflitante para backup timestamped em `/tmp/opencode/install-backup-<ts>/` (permissão `0700` no dir de backup).
- Nunca destruir conteúdo real silenciosamente.
- O instalador deve ser idempotente: execuções repetidas não devem corromper o estado.

## 4. Fluxo de instalação

Instalador: `install/install.sh` (executar a partir do repo clonado fora de `$OPENCODE_HOME/agent`).

```bash
# Exemplo: repo clonado em ~/src/opencode-orchestrator
git clone <url> ~/src/opencode-orchestrator
bash ~/src/opencode-orchestrator/install/install.sh
```

Fluxo (alto nível):
1. **Pré-checagens:** resolver `REPO_ROOT` a partir de `install/install.sh`, validar estrutura e variáveis/defaults.
2. **references/scripts:** criar symlinks `$OPENCODE_HOME/references` e `$OPENCODE_HOME/scripts` para o repo, com guardas/backup.
3. **agent (novo layout):** garantir `$OPENCODE_HOME/agent` como dir real; migrar symlink legado com `--force`; falhar com segurança se dir real contiver `.git`. Criar symlinks individuais para agentes `*.md` do topo (exceto docs raiz: `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `AGENTS.md`) e aplicar stale cleanup conservador.
4. **AGENTS_SKILLS_HOME (novo layout):** garantir dir real; migrar symlink legado com `--force`; criar symlinks individuais para skills empacotadas, preservar entradas locais e aplicar stale cleanup conservador.
5. **Hooks git:** configurar `git -C <repo> config core.hooksPath scripts/githooks` quando em repo git.
6. **Template opcional:** com `--install-template`, copiar `templates/AGENTS.md.example` para `~/.config/opencode/AGENTS.md` apenas se inexistente.
7. **Relatório:** imprimir resumo de criados, existentes, ignorados/preservados e backups.

## 5. Fluxo de desinstalação

Desinstalador: `install/uninstall.sh`.

```bash
bash ~/src/opencode-orchestrator/install/uninstall.sh
```

Comportamento esperado:
- Remover `references` e `scripts` se forem symlinks apontando para o repo.
- **agent:** se symlink para repo (layout antigo), remover. Se dir real, remover apenas symlinks dentro de `$OPENCODE_HOME/agent` que apontem para dentro de `$REPO_ROOT`; remover o dir apenas se ficar vazio após limpeza. Nunca remover dir real com conteúdo alheio.
- **AGENTS_SKILLS_HOME:** se symlink para `$REPO_ROOT/skills` (layout antigo), remover. Se dir real, remover apenas symlinks cujos alvos resolvidos estejam dentro de `$REPO_ROOT/skills/`; preservar entradas locais. Não remover o dir real compartilhado.
- Não remover diretórios reais com conteúdo alheio, backups ou arquivos de configuração do usuário.
- Não executar `git push`, não alterar remotes e não apagar histórico.
- Ser idempotente: se o alvo já não existir, sair com sucesso informativo.

## 6. Dependências

### Obrigatórias
- `bash` (execução dos scripts de instalação)
- `git`
- `python3` (validações/scripts do ecossistema)
- OpenCode CLI (runtime/consumo dos agentes)

### Opcionais / contextuais
- `gh` (GitHub CLI) apenas para publicação remota, que é ação Classe C com autorização explícita.
- Ferramentas de validação específicas do projeto consumidor (lint/type/test), quando aplicável.

## 7. Skills empacotadas e excluídas (S3 parcial)

### Incluídas no repo (`skills/`)
As 10 skills abaixo são empacotadas no repo (provenance declarada, licença MIT declarada):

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

### Excluídas do repo público
Por decisão do mantenedor, as skills abaixo **não são empacotadas** e não devem ser copiadas para `skills/`, nem referenciadas como empacotadas:

- `grill-me`
- `writing-for-agents`

Essas skills podem existir localmente em `$AGENTS_SKILLS_HOME` como entradas reais/symlinks locais; o instalador/desinstalador deve preservá-las.

## 8. Troubleshooting

| Sintoma | Causa provável | Ação recomendada |
|---|---|---|
| `install.sh` falha com "repo git detectado no caminho canônico..." | Repo ainda está em `$OPENCODE_HOME/agent` (layout pré-migração) | Mover o repo para fora de `$OPENCODE_HOME/agent` (ex.: `~/src/opencode-orchestrator`) e executar `bash install/install.sh` a partir do novo local. |
| `install.sh` falha com "symlink legado..." em `agent` ou `skills` | Layout antigo (symlink para repo/repo/skills) | Reexecutar com `--force` para backup+migração controlada para dir real com symlinks individuais. |
| `install.sh` recusa sobrescrever diretório/symlink conflitante | Guarda de segurança contra destruição de conteúdo real | Revisar conteúdo existente; usar `--force` somente com confirmação explícita. Backups ficam em `/tmp/opencode/install-backup-<ts>/`. |
| Skill local sumiu após instalação | Comportamento inesperado; instalador deve preservar entradas locais | Verificar backup em `/tmp/opencode/install-backup-<ts>/` (se `--force` foi usado) e estado de `$AGENTS_SKILLS_HOME`. Reportar como bug; o contrato exige preservação de entradas locais. |
| `validate-sot-manifest.py` falha com path inexistente | Manifesto com path absoluto antigo ou raiz incorreta | Verificar `OPENCODE_HOME`, formato de path (relativo à raiz do repo) e executar validador a partir do repo correto. |
| Hook git não executa | `core.hooksPath` absoluto/antigo | Configurar `git -C <repo> config core.hooksPath scripts/githooks` e validar permissão de execução dos hooks. |
| Validação passa localmente, mas falha em outro ambiente | Dependência de path/config local | Revisar uso de `$OPENCODE_HOME`, `$AGENTS_SKILLS_HOME`, `$OPENCODE_CONFIG_DIR` e ausência de paths pessoais hardcoded. |

## 9. Segurança e publicação

- Antes de qualquer push público: executar gate de segredos (padrões óbvios, arquivos sensíveis rastreados, histórico, revisão de templates sanitizados).
- `templates/*.example` devem ser sanitizados: sem tokens, credenciais, IPs, DBs locais, paths pessoais ou dados sensíveis.
- Publicação remota (`git remote add`, `gh repo create`, `git push`) é **Classe C**: exige autorização explícita do mantenedor.

### 9.1 Branch protection (pré-requisito operacional)

- **Controle operacional necessário (não automático neste repo):** a branch `master` deve ter branch protection no GitHub exigindo como required status checks os jobs **`p0-contracts`** e **`secret-scan`** (nomes reais definidos em `.github/workflows/ci.yml`) antes de merge.
- **Hook local não substitui proteção de branch/CI:** pre-commit/gates locais reduzem risco local, mas não impedem bypass por push/merge remoto sem proteção configurada.
- **Evidência administrativa necessária:** este repositório não prova a configuração ativa do GitHub. Exigir evidência administrativa verificável (print/config export/API/registro do mantenedor) antes de declarar enforcement ativo. Sem evidência: registrar `[LACUNA operacional]` e bloquear GO de publicação Classe C (gate G4 em `docs/PUBLISHING_CLASS_C.md`).
