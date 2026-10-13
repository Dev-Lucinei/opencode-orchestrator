# scripts do repo A

Este diretorio(versionado)contem as ferramentas de manutencao dos prompts de
agente. As duas ferramentas sao somente-leitura sobre os prompts: nenhuma
escreve em disco.

## `lint_prompts.py`

Linter que verifica a consistencia dos prompts `.md` de nivel superior contra o
contrato compartilhado, o mapa do SDLC, a politica de precedencia e o ledger de
premissas. As regras estao documentadas em
`/home/lucinei/Projetos/.agents/standards/lint-prompts.md`.

```bash
python3 scripts/lint_prompts.py                 # usa a raiz do repo como --root
python3 scripts/lint_prompts.py --root /caminho # aponta para outra copia
python3 scripts/lint_prompts.py --verbose       # imprime o resumo
```

O codigo de saida e 0 quando nao ha ERRO e 1 quando ha pelo menos um ERRO. Os
AVISO nao alteram o codigo de saida. Os arquivos `references/` e `.versions/`
ficam fora do alcance: o linter le apenas os `.md` da raiz.

## `githooks/pre-commit`

Hook pre-commit versionado. Ele executa somente o linter, com o `--root` apontado
para a raiz do repo, e propaga o codigo de saida: 0 imprime `lint_prompts: OK` e
deixa passar; 1 imprime o relatorio integral e bloqueia o commit. O hook nao
roda harness, pytest, mypy, ruff, make nem pre-commit.

### Ativacao

O hook e ativado pelo proprio git, com a chave local `core.hooksPath`. Nada e
copiado para `.git/hooks/`, e os arquivos `.sample` que ja estavam la permanecem
intactos.

```bash
git -C ~/.opencode/agent config --local core.hooksPath scripts/githooks
git -C ~/.opencode/agent config --local --get core.hooksPath   # deve imprimir scripts/githooks
```

Depois da ativacao, todo `git commit` no repo A passa pelo linter.

### Desativacao temporaria

```bash
git -C ~/.opencode/agent config --local --unset core.hooksPath
```

Reative com o comando de ativacao acima.

### Proibido: `--no-verify`

`git commit --no-verify` (e as formas `-n`, `SKIP=...`) e proibido pela politica
de commit gate deste workspace. Se o hook bloquear com exit 1, a saida literal
do linter deve ser lida, a causa raiz corrigida e o commit refeito. Desativar o
hook nao resolve o problema, apenas esconde o resultado da verificacao.