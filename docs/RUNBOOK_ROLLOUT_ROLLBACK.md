# Runbook — Rollout, Rollback e Smoke de Portabilidade

Este runbook descreve o fluxo operacional seguro para instalar, verificar, reverter e validar portabilidade do `opencode-orchestrator` em ambiente limpo. Todos os comandos são copiáveis e usam paths portáveis (`$OPENCODE_HOME`, `$AGENTS_SKILLS_HOME`).

## 1. Pré-requisitos

- `bash`, `git`, `python3`
- OpenCode CLI (runtime/consumo)
- Opcional/local: `shellcheck`, `gitleaks` (gates canônicos; ver `README.md`)
- Repo clonado **fora** de `$OPENCODE_HOME/agent` (ex.: `~/src/opencode-orchestrator`)

Variáveis (defaults):

```bash
export OPENCODE_HOME="${OPENCODE_HOME:-$HOME/.opencode}"
export AGENTS_SKILLS_HOME="${AGENTS_SKILLS_HOME:-$HOME/.agents/skills}"
REPO_DIR="$HOME/src/opencode-orchestrator"   # ajuste conforme seu clone
```

## 2. Rollout (instalação)

```bash
git clone <url> "$REPO_DIR"
bash "$REPO_DIR/install/install.sh"
```

Opções:

```bash
# Migra conflitos legados/reais com backup em /tmp/opencode/install-backup-<ts>/
bash "$REPO_DIR/install/install.sh" --force

# Copia template AGENTS.md apenas se ~/.config/opencode/AGENTS.md não existir
bash "$REPO_DIR/install/install.sh" --install-template
```

Comportamento esperado:
- `$OPENCODE_HOME/references` -> symlink para `<repo>/references`
- `$OPENCODE_HOME/scripts` -> symlink para `<repo>/scripts`
- `$OPENCODE_HOME/agent/` -> dir real com symlinks individuais para `*.md` do topo (exceto `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `AGENTS.md`)
- `$AGENTS_SKILLS_HOME/` -> dir real com symlinks individuais para skills empacotadas; preserva entradas locais
- `core.hooksPath=scripts/githooks` quando o repo é git

## 3. Verificação pós-rollout

```bash
# Layout base
test -L "$OPENCODE_HOME/references" && echo OK-references
test -L "$OPENCODE_HOME/scripts" && echo OK-scripts
test -d "$OPENCODE_HOME/agent" && ! test -L "$OPENCODE_HOME/agent" && echo OK-agent-dir
test -d "$AGENTS_SKILLS_HOME" && ! test -L "$AGENTS_SKILLS_HOME" && echo OK-skills-dir

# Amostra de symlinks gerenciados
readlink "$OPENCODE_HOME/references"
readlink "$OPENCODE_HOME/scripts"
find "$OPENCODE_HOME/agent" -maxdepth 1 -type l -name '*.md' | LC_ALL=C sort | head
find "$AGENTS_SKILLS_HOME" -maxdepth 1 -type l | LC_ALL=C sort | head

# Idempotência (segunda execução não deve recriar symlinks gerenciados)
bash "$REPO_DIR/install/install.sh"
```

## 4. Rollback / Uninstall

```bash
bash "$REPO_DIR/install/uninstall.sh"
```

O desinstalador remove apenas artefatos gerenciados que apontam para o repo:
- remove symlinks `references`/`scripts` se apontarem para o repo;
- em `agent/` dir real, remove apenas symlinks `*.md` que apontem para dentro do repo; remove `agent/` somente se ficar vazio;
- em `$AGENTS_SKILLS_HOME/`, remove apenas symlinks cujos alvos resolvidos estejam dentro de `<repo>/skills`; preserva entradas locais e não remove o dir real compartilhado.

## 5. Backup e recuperação (`--force`)

- `--force` move conflitos reais/symlinks conflitantes para backup em `/tmp/opencode/install-backup-<ts>/` (dir com permissão `0700`).
- Nunca usar `--force` sem revisar o conflito reportado.
- Recuperação manual (exemplo):

```bash
# localizar backup
ls -1dt /tmp/opencode/install-backup-* | head

# restaurar entrada específica (ajuste origem/destino)
cp -a /tmp/opencode/install-backup-<ts>/<entrada>.<ts>.<pid> "$OPENCODE_HOME/<destino>"
```

## 6. Smoke em sandbox limpa (/tmp)

Smoke automatizado e seguro (não toca HOME real; usa `OPENCODE_HOME` e `AGENTS_SKILLS_HOME` em `/tmp`):

```bash
bash install/smoke-install-portability.sh
```

O smoke valida:
- install inicial cria layout esperado (references/scripts symlinks, agent dir real + symlinks, skills dir real + symlinks empacotados);
- idempotência (segunda execução sem recriação de symlinks gerenciados);
- conflito sem `--force` falha; com `--force` cria backup e converge;
- preservação de entradas locais em `agent/` e `$AGENTS_SKILLS_HOME/`;
- uninstall remove apenas gerenciados e preserva entradas locais.

Evidência esperada: saída termina com `SMOKE OK` e exit code 0.

## 7. Troubleshooting

| Sintoma | Causa provável | Ação |
|---|---|---|
| "repo git detectado no caminho canônico..." | Repo dentro de `$OPENCODE_HOME/agent` (pré-migração) | Mover repo para fora de `$OPENCODE_HOME/agent` e reinstalar a partir do novo local. |
| "symlink legado..." em agent/skills | Layout antigo | Reexecutar com `--force` após revisar backup/impacto. |
| "alvo existe e não é symlink..." | Conflito real | Revisar conteúdo; usar `--force` para backup+migração controlada. |
| Skill local sumiu | Não esperado; contrato exige preservação | Verificar `/tmp/opencode/install-backup-<ts>/` e reportar bug com evidência do smoke. |
| Hook não executa | `core.hooksPath` ausente/incorreto | `git -C "$REPO_DIR" config core.hooksPath scripts/githooks`. |
| Smoke falha | Regressão de portabilidade/install/uninstall | Rodar com `bash -x install/smoke-install-portability.sh`, preservar sandbox indicada e corrigir antes de rollout. |

## 8. Publicação/ativação remota (Classe C)

Ações de publicação remota (`git push`, `gh repo create`, configurar remote, ativar GitHub Actions/branch protection remota) são **Classe C** e exigem gates binários antes de qualquer execução. Consulte [`PUBLISHING_CLASS_C.md`](PUBLISHING_CLASS_C.md).

### Fluxo PR-based (obrigatório; master protegida)

`master` é **branch protegida** com **2 required status checks** (`ci/p0-contracts (pull_request)` e `ci/secret-scan (pull_request)`). Por isso **NUNCA** execute `git push origin master`: o push direto é rejeitado pela proteção (erro `GH006`), não por flake.

Regra: toda publicação vai por **branch + Pull Request + squash-merge**.

Sequência canônica:

```bash
# 1. Publica os commits locais num branch (não toca master)
git push origin master:refs/heads/<branch>

# 2. Abre o PR contra master
gh pr create --base master --head <branch> \
  --title "<título>" --body "<descrição>"

# 3. Aguarda os 2 required checks verdes (p0-contracts + secret-scan)
gh pr checks <n>

# 4. Merge por squash (remove o branch remoto após merge)
gh pr merge <n> --squash --delete-branch

# 5. Sincroniza o master local após o squash
git fetch origin
git branch -f backup/<slug> master      # (opcional) backup do master local
git reset --hard origin/master           # NÃO use `git pull --ff-only`
```

Notas:
- Gates G1-G6 de [`PUBLISHING_CLASS_C.md`](PUBLISHING_CLASS_C.md) continuam aplicáveis: push de branch, abertura de PR e merge são ações **Classe C**.
- O passo 5 usa `git reset --hard origin/master` porque o squash-merge **reescreve** o histórico: o `master` local diverge do remoto e `git pull --ff-only` falha com `fatal: Not possible to fast-forward`.

Troubleshooting:

| Sintoma | Causa | Ação |
|---|---|---|
| `GH006 ... required status checks` | Branch protection ativa em `master` | Não é flake. Use branch + PR e aguarde `p0-contracts` + `secret-scan` verdes. |
| `fatal: Not possible to fast-forward` após squash | Histórico reescrito pelo squash-merge | Faça backup do `master` local (`git branch -f backup/<slug> master`) e use `git reset --hard origin/master`. |

## 9. Cadência de controles report-only

### Cadência S3 e re-baseline

O relatório S3 (`scripts/validate-s3-corpus-report.py`) é **report-only**: não bloqueia merge. A cadência mantém a baseline observável e sinaliza ruído do corpus.

- **Quando rodar:**
  - Semanalmente, via workflow agendado [`.github/workflows/s3-cadence.yml`](../.github/workflows/s3-cadence.yml) (`schedule` cron `0 6 * * 1` + `workflow_dispatch`). O JSON vira artefato (`s3-corpus-report`, retenção 30 dias).
  - A cada PR que toque o corpus (`tests/fixtures/s3-payload-real/**`) ou os validadores (`scripts/validate-s3-corpus-report.py`, `scripts/validate-subagent-summary.py`, `scripts/validate-contract-schemas.py`).
  - Local/CI adicional: `make validate-s3-report` (JSON) ou o step report-only `S3 corpus report (report-only)` no job `p0-contracts`.
- **Como re-basear (manual):**
  1. `make s3-baseline` (imprime relatório humano + JSON; **não** escreve no manifest).
  2. Compare o resumo com o campo `baseline` atual em `tests/fixtures/s3-payload-real/corpus-manifest.json` (e o `baseline_drift` do relatório).
  3. Se a mudança for esperada e explicada, atualize o campo `baseline` do manifest no **formato estruturado** (objeto JSON):
     ```json
     "baseline": {
       "date": "2026-12-05",
       "entries": 14,
       "runs": 20,
       "matches": 20,
       "false_positives": 0,
       "false_negatives": 0,
       "infra_errors": 0,
       "note": "calibração inicial; formato estruturado (volta 3)"
     }
     ```
     O script ainda lê o formato **legado** (string com pares `chave=valor`, ex.: `entries=14 runs=20 ...`) e o normaliza como `baseline_source=legacy`; prefira migrar para o objeto. Se a baseline não for parseável, o relatório traz `baseline_source=unknown`, `baseline_drift=null` e o motivo em `baseline_note` (sem falhar).
  4. Abra PR (branch + squash-merge; **nunca** push direto em `master`).
- **`baseline_drift` (relatório):** para cada métrica (`entries, runs, matches, false_positives, false_negatives, infra_errors`), `delta = atual - baseline`. `regression=true` quando `false_positives`, `false_negatives` ou `infra_errors` aumentaram, ou `matches` diminuiu. O relatório também expõe `baseline_source` (`structured|legacy|unknown`) e `baseline_known`.
- **Critério de alarme:** `regression=true` (ou `false_positives > 0`, `false_negatives > 0` ou `infra_errors > 0` no resumo) → investigar antes de re-basear (classificar como ruído do validador, fixture mal calibrada ou regra ambígua). Não mascarar mismatch atualizando a baseline sem diagnóstico.

### Rollback — Operational snapshot/docs drift (F3, report-only)

Controle: step `Operational snapshot/docs drift (report-only)` no job `p0-contracts` + targets `state-snapshot`/`docs-status`/`docs-check` (Makefile) + scripts `scripts/generate-operational-snapshot.py` e `scripts/render-operational-status.py`. Artefatos efêmeros em `/tmp/opencode/` (não versionados).

- **Gatilhos de rollback:** ruído recorrente, latência excessiva, flake/falso positivo, ou falha que degrade sinal operacional (mesmo sendo report-only).
- **Ação (reversível, por PR):** abrir PR revertendo o step do workflow, os targets no `Makefile` e, se necessário, os scripts F3; manter o diff mínimo e rastreável.
- **Verificação pós-rollback:** confirmar que os required checks permanecem **inalterados** (`p0-contracts`, `secret-scan`) e que não houve promoção a gate bloqueante.
- **Política:** sem promoção para bloqueante/required check sem decisão Classe C e evidência de baixo ruído (ver `docs/ARCHITECTURE.md` §5.3 e `docs/PUBLISHING_CLASS_C.md`).
