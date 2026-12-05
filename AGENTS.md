# AGENTS.md — opencode-orchestrator

## Escopo do repo
- Repo portátil do ecossistema OpenCode Orchestrator: prompts de agente `*.md` na raiz (exceto docs), `references/` (SoTs), `scripts/`, `skills/` (S3 parcial), `templates/`, `install/`, `docs/`, `tests/`, `Makefile` e workflow de CI (`.github/workflows/ci.yml`). Sem app compilado; sem `package.json`/`pyproject.toml`.
- `tests/ext-registry-v1-smoke.jsonl` é fixture, não suíte executável. Pytest está configurado como gate (`python3 -m pytest -q`).

## Comandos verificados
- Matriz canônica de gates P0 (fonte): [`docs/ARCHITECTURE.md` §5.3](docs/ARCHITECTURE.md#53-matriz-can%C3%B4nica-de-gates-p0-w5-min) — comandos, Makefile/pre-commit/CI, blocking/best-effort, evidências; validadores `validate-contract-schemas.py` e `validate-subagent-summary.py` estão em **report-only** (CI step `continue-on-error` + `make validate-contracts`; pre-commit não bloqueante), com promoção a bloqueante após evidência de baixo ruído.
- Lint prompts: `python3 scripts/lint_prompts.py --root . --verbose` (flags: `--root`, `--verbose`, `--portable`, `--skip-r12`, `--skip-r13`, `--skip-sot`). Exit 0 sem ERRO; AVISO não bloqueia.
- ShellCheck (escopo canônico A-009): `shellcheck -x install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh` (mesmo conjunto em Makefile, pre-commit e CI; requer `shellcheck` instalado).
- Scan de segredos (P2, A-010): `gitleaks detect --source . --redact --exit-code 1` (CI: job `secret-scan`, gitleaks `8.30.1` pinado). Local: binário em `/tmp` sem sudo ou `GITLEAKS_BIN`; pre-commit usa `GITLEAKS_BIN`/`PATH`/`/tmp/opencode/gitleaks/gitleaks`, e se ausente emite aviso determinístico acionável (não bloqueia por onboarding); gate determinístico permanece no CI.
- Pre-commit versionado (A-012, subset P0): `scripts/githooks/pre-commit` executa shellcheck, gitleaks protect (se disponível), `lint_prompts`, `validate-architecture-contract`, `validate-skills`, `validate-sot-manifest`; `pytest -q` opcional com `PRECOMMIT_FULL=1`. `make precommit` alinha com o hook. Política do hook proíbe `--no-verify`. Ative com `git config core.hooksPath scripts/githooks`.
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
- Incluídas: `challenger-premortem`, `clarify-requirements`, `critica-construciva`, `debugger-debate`, `external-agent-consultation`, `kimi-webbridge`, `knowledge-graph-extractor`, `loop-spec`, `monitor-opencode`, `notas-revisao-tecnica`.
- Excluídas do pacote público por decisão do mantenedor: `grill-me`, `writing-for-agents`. Não adicionar ao repo/pacote sem decisão explícita.

## Publicação (Classe C)
- `git push`, `gh repo create`, configurar remote e ações de publicação/ativação remota exigem autorização explícita do mantenedor e gates binários PASS (autorização, secret-scan limpo, CI P0 verde, branch protection verificada/[LACUNA], escopo declarado, sem `--no-verify`). **Nenhuma ação executável sem gate.**
- **Formato de autorização/decisão:** coletar autorizações e decisões do mantenedor em chat preferencialmente via ferramenta interativa `question` do OpenCode, com opções selecionáveis; marcar a opção recomendada com sufixo `(Recomendado)`. Evitar reautorização por formato livre.
- **master protegida:** `master` exige 2 required checks (`p0-contracts`, `secret-scan`); `git push origin master` é rejeitado (`GH006`). Publicação via branch + PR com **squash-merge**, nunca push direto.
- **Pós-squash:** o histórico é reescrito; sincronize com `git reset --hard origin/master` (após backup), **não** `git pull --ff-only`.
- Checklist obrigatório: [`docs/PUBLISHING_CLASS_C.md`](docs/PUBLISHING_CLASS_C.md). Runbook rollout/rollback/smoke: [`docs/RUNBOOK_ROLLOUT_ROLLBACK.md`](docs/RUNBOOK_ROLLOUT_ROLLBACK.md).
