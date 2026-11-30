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

```bash
python3 $OPENCODE_HOME/scripts/lint_prompts.py                 # usa o diretorio atual
python3 $OPENCODE_HOME/scripts/lint_prompts.py --root /caminho # aponta para outra copia
python3 $OPENCODE_HOME/scripts/lint_prompts.py --verbose       # imprime o resumo
```

O codigo de saida e 0 quando nao ha ERRO e 1 quando ha pelo menos um ERRO. Os
AVISO nao alteram o codigo de saida. O linter le apenas os `.md` da raiz e
valida as fontes canonicas externas sem atualiza-las.

## `githooks/pre-commit`

Hook pre-commit versionado. Ele executa somente o linter, com o `--root` apontado
para a raiz do repo, e propaga o codigo de saida: 0 imprime `lint_prompts: OK` e
deixa passar; 1 imprime o relatorio integral e bloqueia o commit. O linter
valida o manifesto SoT antes de verificar os prompts. O hook nao
roda harness, pytest, mypy, ruff, make nem pre-commit.

### Ativacao

O hook e ativado pelo proprio git, com a chave local `core.hooksPath`. Nada e
copiado para `.git/hooks/`, e os arquivos `.sample` que ja estavam la permanecem
intactos.

```bash
git -C $OPENCODE_HOME/agent config --local core.hooksPath scripts/githooks
git -C $OPENCODE_HOME/agent config --local --get core.hooksPath   # deve imprimir scripts/githooks
```

Depois da ativacao, todo `git commit` no repo A passa pelo linter.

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