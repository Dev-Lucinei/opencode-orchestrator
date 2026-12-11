# Fase 8 — concluída em 2026-12-11

> Status histórico (fase concluída). Estado atual consolidado: ver README.md e STATUS_DOCS.md.

Instalação e smoke em `$OPENCODE_HOME` temporário. O `$HOME` real
nunca foi tocado: antes e depois, `~/.opencode`, `~/.agents/skills` e
`~/.config/opencode/` não existem. O `core.hooksPath` do clone real
continua `/dev/null` (inalterado).

## 1) Smoke do próprio repo
```bash
bash install/smoke-install-portability.sh
# [smoke] PASS=59 FAIL=0
# [smoke] SMOKE OK — sandbox removida
```
O smoke copia o repo para `/tmp`, usa HOME falso, e exercita:
install inicial, idempotência, conflito real sem `--force` (falha
como esperado), `--force` com backup, preservação de entradas
locais em skills/agent, uninstall limpando só o gerenciado.
Também rodei o wrapper pytest do repo:
`/tmp/venv-pytest/bin/python -m pytest -q tests/test_smoke_install_portability.py`
→ **1 passed in 3.17s**.

## 2) Install direto em layout temporário + executor pelo caminho instalado
Cópia do repo em `/tmp/opencode-fase8/repo` (nunca o clone real),
com:
```bash
OPENCODE_HOME=/tmp/opencode-fase8/opencode-home
AGENTS_SKILLS_HOME=/tmp/opencode-fase8/agents-skills
HOME=/tmp/opencode-fase8/fake-home
bash install/install.sh  # exit 0; segunda execução idempotente, exit 0
```
Verificado pelo caminho instalado (`$OPENCODE_HOME/scripts/...`):
- `fsm_cli.py --event classify --state F_IN` → `ok: true`,
  `F_IN → F_CTX`, exit 0.
- `fsm_cli.py --event synthesize --state F_VAL --guards G-H3`
  com `evidence_status=missing` → `ok: false`, estado permanece
  `F_VAL`, erro `guarda_bloqueada:G-H3:repo:G-H3:block_done`, exit 1.
- `CONTRACT_SOURCE = /tmp/opencode-fase8/repo/contracts/fsm.v1.json`
  — o contrato é lido do repo através do symlink, sem fallback.
- `run_tests.py` pelo caminho instalado → `Ran 70 tests, OK`.
- `orchestrator-agent.md` instalado em `$OPENCODE_HOME/agent/`
  contém 2 menções a `fsm_cli.py`; SoT acessível em
  `$OPENCODE_HOME/references/fsm-orchestrator.md`.
- Event-log persistido pelo CLI instalado em
  `/tmp/opencode-fase8/event-log.v1.jsonl` (1 evento válido).

Depois: `bash install/uninstall.sh` → exit 0; `scripts` e
`references` removidos do `$OPENCODE_HOME` temporário. A cópia
`/tmp/opencode-fase8` e os backups do smoke em `/tmp/opencode/`
foram removidos.

## Observação
O primeiro `install.sh` direto reportou exit 141 no meu comando —
artefato do `| head -20` (SIGPIPE ao fechar o pipe), não do
instalador: o layout foi criado e a segunda execução, sem pipe,
retornou exit 0 e "já correto" em todos os symlinks.

## Testes novos do executor
`scripts/deterministic/tests/test_install_smoke.py` (4 testes):
o executor vive sob `scripts/` (exposto por `$OPENCODE_HOME/scripts`),
o contrato resolve pela localização do arquivo, o install respeita
`OPENCODE_HOME`/`AGENTS_SKILLS_HOME` de ambiente e o smoke usa
HOME falso. O smoke em si não é re-rodado na suíte (lento e já
coberto pelo teste do repo).
```bash
make deterministic  # Ran 74 tests, OK, exit 0 (70 da Fase 7 + 4 novos)
```

## O que NÃO foi feito nesta fase
- Nenhuma instalação no `$HOME` real; nenhum `--install-template`
  (não foi criado `~/.config/opencode/AGENTS.md`).
- Nenhuma alteração no `install.sh`, `uninstall.sh` ou smoke.
- Nenhum commit, branch ou push (estado na data da fase; ver HEAD/working tree atual). Nenhum gate promovido.
