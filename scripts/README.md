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

```bash
python3 $OPENCODE_HOME/scripts/lint_prompts.py                 # usa o diretorio atual
python3 $OPENCODE_HOME/scripts/lint_prompts.py --root /caminho # aponta para outra copia
python3 $OPENCODE_HOME/scripts/lint_prompts.py --verbose       # imprime o resumo
python3 $OPENCODE_HOME/scripts/lint_prompts.py --sot-manifest references/sot-manifest.json
```

O codigo de saida e 0 quando nao ha ERRO e 1 quando ha pelo menos um ERRO. Os
AVISO nao alteram o codigo de saida. O linter le apenas os `.md` da raiz e
valida as fontes canonicas externas sem atualiza-las.

## `validate-architecture-contract.py`

Validador estático (somente leitura) dos invariantes de contrato de arquitetura
do Orchestrator. Verifica, com âncoras estruturadas:

- inventário de 17 prompts `*.md` na raiz (denylist de docs), incluindo
  `orchestrator-agent.md` e 16 subagentes; `explore.md`/`general.md` não devem
  existir na raiz;
- `prompt-architect` roteado em `orchestrator-agent.md` (§4/lista de
  especialistas) e listado em `README.md` e `docs/ARCHITECTURE.md`;
- nomenclatura sem ambiguidade: não usar `Categoria B/C` como rótulo de destino;
  `Classe A/B/C` permanece reservada para autonomia;
- presença de âncoras canônicas em SoTs (`fsm-orchestrator.md` §0/§1.1/§3.0/§3.1;
  `delegacao-e-board.md` §4 D3);
- referências cruzadas mínimas (boot matrix §1.1, delegação §4, contadores D4/R11).

```bash
python3 scripts/validate-architecture-contract.py --root . --verbose
```

O código de saída é 0 quando não há ERRO e 1 quando há pelo menos um ERRO.
Achados usam o formato `R12 arquivo:linha [SEVERIDADE] mensagem`.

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

Hook pre-commit versionado. Ele executa `shellcheck` nos scripts shell
(`install/*.sh scripts/githooks/*`), um scan de segredos com `gitleaks protect --staged --redact`
quando `gitleaks` está disponível no `PATH`, e, em seguida, o linter de prompts, com
`--root` apontado para a raiz do repo. Propaga o codigo de saida: falha em
qualquer gate imprime o relatorio e bloqueia o commit. O hook nao roda harness,
pytest, mypy, ruff, make nem pre-commit.

Requisito local: `shellcheck` instalado e disponível no `PATH`. Se ausente, o
hook falha com mensagem acionável (exit 1). Exemplo de instalação:
`apt-get install shellcheck` ou `pip install shellcheck-py`.

```bash
shellcheck -x install/*.sh scripts/githooks/*
```

Scan de segredos (opcional no pre-commit, determinístico no CI): se `gitleaks`
estiver instalado, o hook executa `gitleaks protect --staged --redact --exit-code 1`;
se ausente, emite aviso e não bloqueia. Execução local completa:

```bash
VER="8.30.1"
mkdir -p /tmp/opencode/gitleaks
curl -sSfL "https://github.com/gitleaks/gitleaks/releases/download/v${VER}/gitleaks_${VER}_linux_x64.tar.gz" -o /tmp/opencode/gitleaks/gitleaks.tar.gz
tar -xzf /tmp/opencode/gitleaks/gitleaks.tar.gz -C /tmp/opencode/gitleaks gitleaks
/tmp/opencode/gitleaks/gitleaks detect --source . --redact --exit-code 1
```

### Ativacao

O hook e ativado pelo proprio git, com a chave local `core.hooksPath`. Nada e
copiado para `.git/hooks/`, e os arquivos `.sample` que ja estavam la permanecem
intactos.

```bash
git -C $OPENCODE_HOME/agent config --local core.hooksPath scripts/githooks
git -C $OPENCODE_HOME/agent config --local --get core.hooksPath   # deve imprimir scripts/githooks
```

Depois da ativacao, todo `git commit` no repo A passa pelos gates do hook (`shellcheck` + `gitleaks` quando disponível + `lint_prompts`).

### Desativacao temporaria

```bash
git -C $OPENCODE_HOME/agent config --local --unset core.hooksPath
```

Reative com o comando de ativacao acima.

### Proibido: `--no-verify`

`git commit --no-verify` (e as formas `-n`, `SKIP=...`) e proibido pela politica
de commit gate deste workspace. Se o hook bloquear com exit 1, a saida literal
do linter deve ser lida, a causa raiz corrigida e o commit refeito. Desativar o
hook nao resolve o problema, apenas esconde o resultado da verificacao.