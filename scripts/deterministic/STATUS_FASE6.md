# Fase 6 — concluída em 2026-12-11

> Status histórico (fase concluída). Estado atual consolidado: ver README.md e STATUS_DOCS.md.

## O que mudou
- `Makefile`:
  - Novos targets `deterministic` (`python3 scripts/deterministic/run_tests.py`)
    e `validate-deterministic` (valida `contracts/fsm.v1.json` +
    `schemas/fsm.v1.schema.json` com `json.load` e smoke do `fsm_cli.py`),
    ambos marcados report-only.
  - `audit` ganhou as duas seções em best-effort, com
    `|| echo "[AVISO] ... falhou (report-only; não bloqueia audit)"`,
    no mesmo padrão dos outros validadores report-only.
- `.github/workflows/ci.yml`:
  - Novo step "Deterministic FSM (report-only)" com
    `continue-on-error: true`, rodando
    `make deterministic validate-deterministic`.
  - Linha nova na tabela do step "CI gates summary".
- `docs/ARCHITECTURE.md` §5.3: linha nova `deterministic-fsm
  (Fases 1-5)`, report-only, não bloqueante, com os critérios de
  promoção a bloqueante da matriz.
- `scripts/githooks/pre-commit`: intencionalmente NÃO alterado —
  o executor não é gate bloqueante de commit; `pytest` opcional
  (`PRECOMMIT_FULL=1`) já é o caminho de pre-commit.
- `scripts/deterministic/run_tests.py`: bug corrigido — o discover
  usava caminho relativo `"tests"`, que falhava quando rodado a
  partir da raiz do repo (`make deterministic`). Agora usa caminhos
  absolutos a partir de `__file__`.

## Testes executados
```bash
cd workspace/opencode-orchestrator
make deterministic
make validate-deterministic
python3 scripts/validate-gates-matrix.py --root . --verbose
```
Resultados:
- `make deterministic`: `Ran 63 tests in 3.675s`, `OK`, exit 0
  (58 da Fase 5 + 5 novos da Fase 6).
- `make validate-deterministic`: exit 0 (JSONs OK + CLI classify ok).
- `validate-gates-matrix.py`: exit 0 —
  `OK: matriz §5.3 consistente com Makefile/CI/pre-commit (checks B1).`
- CI YAML validado com `yaml.safe_load` (OK).

Duas falhas intermediárias, ambas no próprio teste novo, não no
sistema: (1) o teste que roda `run_tests.py` em subprocesso
entrava em recursão infinita — corrigido com a variável de
ambiente `DETERMINISTIC_SKIP_RECURSIVE`; (2) o unittest escreve
em stderr, não stdout — corrigido juntando stdout+stderr na
asserção. O `make audit` completo não foi rodado até o fim porque
falha antes, no `lint`, pelo erro ambiental/preexistente de
`~/.config/opencode/AGENTS.md` ausente (Fase 5); as seções
deterministic do audit seguem o mesmo padrão best-effort das
demais.

## O que NÃO foi feito nesta fase
- Nenhum gate promovido a bloqueante. O step de CI e o audit são
  report-only; a promoção segue os critérios da matriz §5.3
  (10 execuções CI ou 14 dias sem falso positivo, decisão registrada,
  atualização sincronizada, Classe C).
- Nenhum commit, branch ou push (estado na data da fase; ver HEAD/working tree atual). O workflow de CI não foi executado
  no GitHub — só validado localmente (YAML + targets + gates-matrix).
