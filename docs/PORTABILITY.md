# Contrato de Portabilidade — `opencode-orchestrator`

Este documento define o contrato de portabilidade do repositório. O objetivo é permitir que o sistema (agentes, referências SoT, scripts, templates e skills empacotadas) seja replicável em outro ambiente sem dependência de caminhos pessoais hardcoded.

## 1. Layout esperado do repositório

```text
.
├── *.md                      # 16 agentes na raiz do repo
├── references/               # Fontes de verdade (SoT), manifestos e contratos
├── scripts/                  # Scripts de validação/lint/githooks
├── skills/                   # Skills versionadas no repo (S3 parcial)
├── templates/                # Exemplos sanitizados (sem segredos)
├── install/                  # Instalador/desinstalador
│   ├── install.sh
│   └── uninstall.sh
├── docs/
│   └── PORTABILITY.md
├── README.md
├── LICENSE
└── .gitignore
```

> Observação: a criação/migração de `references/`, `scripts/`, `templates/`, `skills/` e `install/` é tratada nas fases seguintes do plano de integração. Este contrato descreve o layout e comportamento portável esperado.

## 2. Variáveis de ambiente e defaults

| Variável | Default | Finalidade |
|---|---|---|
| `OPENCODE_HOME` | `$HOME/.opencode` | Raiz do runtime OpenCode. Usada para localizar `agent/`, `references/`, `scripts/` e artefatos do ecossistema. |
| `AGENTS_SKILLS_HOME` | `$HOME/.agents/skills` | Diretório de skills consumido pelo runtime/agentes. O instalador pode criar symlink para `<repo>/skills`. |
| `OPENCODE_CONFIG_DIR` | `$HOME/.config/opencode` | Diretório de configuração do OpenCode (ex.: `AGENTS.md`, `opencode.json`). Usado por templates/validações quando aplicável. |

Regras:
- Em documentação e scripts portáveis, preferir `$OPENCODE_HOME`, `$AGENTS_SKILLS_HOME` e paths relativos à raiz do repo.
- Não hardcodar caminhos pessoais absolutos (ex.: `/home/<usuario>/...`).
- Em contexto de repo, paths de manifesto SoT devem ser interpretados conforme o contrato do validador (preferencialmente relativos à raiz do repo).

## 3. Symlinks de compatibilidade

Para manter compatibilidade com o runtime existente, o fluxo de instalação deve criar symlinks atômicos (`ln -sfn`) apontando do runtime para o repo:

| Alvo no runtime | Origem no repo | Observação |
|---|---|---|
| `$OPENCODE_HOME/references` | `<repo>/references` | Compatibilidade com referências SoT |
| `$OPENCODE_HOME/scripts` | `<repo>/scripts` | Compatibilidade com scripts/githooks |
| `$AGENTS_SKILLS_HOME` | `<repo>/skills` | Padrão D6: symlink do diretório de skills para o repo |

Guardas obrigatórias:
- Não sobrescrever diretório real existente sem confirmação explícita ou flag `--force`.
- Nunca destruir conteúdo real silenciosamente.
- O instalador deve ser idempotente: execuções repetidas não devem corromper o estado.

## 4. Fluxo de instalação

O instalador esperado é `install/install.sh`.

Fluxo recomendado (alto nível):
1. **Pré-checagens:** validar `python3`, `git`, estrutura do repo e variáveis/defaults.
2. **Backup seguro:** antes de substituir diretórios reais por symlinks, criar backup timestamped em `/tmp/opencode/backups/<ts>/` com permissão `0700`.
3. **Validação local:** executar validadores disponíveis (manifesto SoT, lint de prompts) antes de aplicar symlinks.
4. **Aplicação de symlinks:** criar symlinks de compatibilidade com `ln -sfn`, respeitando guardas.
5. **Hooks git:** configurar `git -C <repo> config core.hooksPath scripts/githooks` (path relativo ao repo).
6. **Smoke test:** reexecutar validações pelo caminho instalado/resolvido.
7. **Relatório:** imprimir resumo do que foi criado, preservado ou bloqueado.

## 5. Fluxo de desinstalação

O desinstalador esperado é `install/uninstall.sh`.

Comportamento esperado:
- Remover **apenas** symlinks criados pelo instalador que apontem para este repo.
- Não remover diretórios reais, backups ou arquivos de configuração do usuário.
- Não executar `git push`, não alterar remotes e não apagar histórico.
- Ser idempotente: se o symlink já não existir, sair com sucesso informativo.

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
As 7 skills abaixo são previstas para empacotamento no repo, conforme decisão do mantenedor (provenance declarada, licença MIT declarada):

- `critica-construtiva`
- `external-agent-consultation`
- `kimi-webbridge`
- `knowledge-graph-extractor`
- `monitor-opencode`
- `notas-revisao-tecnica`
- `psio-diagnostico-iterativo`

### Excluídas do repo público
Por decisão do mantenedor, as skills abaixo **não são empacotadas** e não devem ser copiadas para `skills/`, nem referenciadas como empacotadas:

- `grill-me`
- `writing-for-agents`

Motivo registrado no plano: inspiração em repositórios de Matt Pocock; exclusão deliberada do pacote público.

## 8. Troubleshooting

| Sintoma | Causa provável | Ação recomendada |
|---|---|---|
| `validate-sot-manifest.py` falha com path inexistente | Manifesto com path absoluto antigo ou raiz incorreta | Verificar `OPENCODE_HOME`, formato de path (D7: relativo à raiz do repo) e executar validador a partir do repo correto. |
| `lint_prompts.py` acusa erro em `README.md` | Linter antigo sem denylist de docs da raiz | Usar versão do linter com exclusão de docs da raiz; verificar denylist mínima (`README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`). |
| Skill não encontrada em `$AGENTS_SKILLS_HOME` | Symlink ausente, diretório real vazio ou skill excluída | Confirmar `AGENTS_SKILLS_HOME`, estado do symlink e se a skill está na lista de incluídas; skills excluídas não são empacotadas. |
| `install.sh` recusa sobrescrever diretório | Guarda de segurança contra destruição de conteúdo real | Revisar conteúdo existente; usar `--force` somente com confirmação explícita e backup prévio. |
| Hook git não executa | `core.hooksPath` absoluto/antigo | Configurar `git -C <repo> config core.hooksPath scripts/githooks` e validar permissão de execução dos hooks. |
| Validação passa localmente, mas falha em outro ambiente | Dependência de path/config local | Revisar uso de `$OPENCODE_HOME`, `$AGENTS_SKILLS_HOME`, `$OPENCODE_CONFIG_DIR` e ausência de paths pessoais hardcoded. |

## 9. Segurança e publicação

- Antes de qualquer push público: executar gate de segredos (padrões óbvios, arquivos sensíveis rastreados, histórico, revisão de templates sanitizados).
- `templates/*.example` devem ser sanitizados: sem tokens, credenciais, IPs, DBs locais, paths pessoais ou dados sensíveis.
- Publicação remota (`git remote add`, `gh repo create`, `git push`) é **Classe C**: exige autorização explícita do mantenedor.
