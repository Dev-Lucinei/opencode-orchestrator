# AGENTS.md — opencode-orchestrator

## Escopo do repo
- Repo portátil do ecossistema OpenCode Orchestrator: prompts de agente `*.md` na raiz (exceto docs), `references/` (SoTs), `scripts/`, `skills/` (S3 parcial), `templates/`, `install/`, `docs/`, `tests/`. Sem app compilado.
- Sem `Makefile`, `package.json`, `pyproject.toml`, workflows de CI ou runner de testes configurado. `tests/ext-registry-v1-smoke.jsonl` é fixture, não suíte executável.

## Comandos verificados
- Lint prompts: `python3 scripts/lint_prompts.py --root . --verbose` (flags: `--root`, `--verbose`, `--portable`). Exit 0 sem ERRO; AVISO não bloqueia.
- ShellCheck: `shellcheck -x install/*.sh scripts/githooks/*` (gate em CI e pre-commit; requer `shellcheck` instalado).
- Scan de segredos (P2): `gitleaks detect --source . --redact --exit-code 1` (CI: job `secret-scan` em `.github/workflows/ci.yml`, gitleaks pinado; local: instalar binário em `/tmp` sem sudo, ver README.md).
- Pre-commit versionado: `scripts/githooks/pre-commit` executa `shellcheck`, `gitleaks protect --staged --redact` (se `gitleaks` no `PATH`; ausente => aviso, sem bloqueio) e o linter; bloqueia commit em falha. Política do hook proíbe `--no-verify`. Ative com `git config core.hooksPath scripts/githooks` (o instalador configura isso).
- Validar manifesto SoT: `python3 scripts/validate-sot-manifest.py --manifest <path>`. `--update` recalcula `sha256` e `last_verified_at`.
- Instalar: `bash install/install.sh [--force] [--install-template]` a partir do repo clonado **fora** de `$OPENCODE_HOME/agent`. Idempotente.
- Desinstalar: `bash install/uninstall.sh`.

## Layout runtime (pós-install)
- `$OPENCODE_HOME/references` e `$OPENCODE_HOME/scripts`: symlinks para o repo.
- `$OPENCODE_HOME/agent/`: dir real com symlinks individuais para `*.md` do topo do repo, exceto docs raiz (`README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `AGENTS.md`).
- `$AGENTS_SKILLS_HOME/` (default `~/.agents/skills`): dir real com symlinks individuais para skills empacotadas; preserva entradas locais.
- `--force` move conflitos para backup `/tmp/opencode/install-backup-<ts>/`.
- `--install-template` copia `templates/AGENTS.md.example` para `~/.config/opencode/AGENTS.md` somente se inexistente.

## Gotchas
- `scripts/lint_prompts.py` lintava todo `*.md` do topo exceto `README.md, CONTRIBUTING.md, CHANGELOG.md`; `AGENTS.md` está na `ROOT_DOCS_DENYLIST` para não ser tratado como prompt. Não remova sem ajustar o linter.
- `lint_prompts.py` resolve SoT manifesto em `$OPENCODE_HOME/references/sot-manifest.json`, fallback `<root>/references/sot-manifest.json`.
- `install.sh` seleciona agentes `*.md` do topo excluindo denylist de docs raiz (`README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `AGENTS.md`), coerente com `ROOT_DOCS_DENYLIST` do linter; ao adicionar novo doc raiz, atualizar ambas as deny lists e a documentação afetada.
- Executar instalador com repo dentro de `$OPENCODE_HOME/agent` (caminho canônico/pré-migração) falha por guarda de segurança; clone o repo fora desse caminho.

## Portabilidade
- Não hardcodar paths pessoais absolutos; preferir `$OPENCODE_HOME`, `$AGENTS_SKILLS_HOME`, `$OPENCODE_CONFIG_DIR` e paths relativos ao repo.
- Docs versionados usam links relativos; exceção de portabilidade deve ser consciente e documentada.

## Skills empacotadas (S3 parcial)
- Incluídas: `challenger-premortem`, `clarify-requirements`, `critica-construciva`, `debugger-debate`, `external-agent-consultation`, `kimi-webbridge`, `knowledge-graph-extractor`, `loop-spec`, `monitor-opencode`, `notas-revisao-tecnica`, `psio-diagnostico-iterativo`.
- Excluídas do pacote público por decisão do mantenedor: `grill-me`, `writing-for-agents`. Não adicionar ao repo/pacote sem decisão explícita.

## Publicação (Classe C)
- `git push`, `gh repo create`, configurar remote e ações de publicação remota exigem autorização explícita do mantenedor e gate de segredos antes da execução.
