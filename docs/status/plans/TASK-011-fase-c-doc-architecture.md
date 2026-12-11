# TASK-011 - Fase C: sincronizar ARCHITECTURE §5.3 com canônicos/aliases Makefile

- Status: concluído
- Owner: maintainer
- Atualizado em: 2026-12-11
- Plan ref: `docs/status/plans/TASK-011-fase-c-doc-architecture.md`
- Task ref: `TASK-011` em `docs/status/project-tasks.json`

## Objetivo
Sincronizar `docs/ARCHITECTURE.md` §5.3 (matriz canônica de gates P0) com o estado real do Makefile, sem alterar semântica de gates/bloqueio.

## Escopo
- `docs/ARCHITECTURE.md` §5.3 (ajustes mínimos/cirúrgicos)
- `docs/status/project-tasks.json` (RMT-1)
- `docs/status/plans/TASK-011-fase-c-doc-architecture.md` (este plano)

## Fora de escopo
- `.github/workflows/ci.yml`, `Makefile`, `scripts/githooks/pre-commit`, `GUIA.md`
- Mudança de semântica de gates/bloqueio ou required checks
- Promoção de report-only a bloqueante

## Critérios de aceite
- [x] §5.3 reflete canônicos/aliases atuais sem mudar semântica de gates
- [x] CI/hook/Makefile inalterados
- [x] `python3 -m pytest -q` passa
- [x] `make docs-check` passa

## Passos executados
1. Confirmados targets canônicos/aliases no Makefile (help dinâmico).
2. Atualizada matriz §5.3: pytest -> `make test` (canônico) + nota `PRECOMMIT_FULL=1`; SoT -> `make sot-check` (canônico) / alias `make validate`; shellcheck -> `make shellcheck` (primitivo) ou `make security` (agregador best-effort); secret-scan -> `make secrets` (primitivo) / `make security` (agregador best-effort) / gitleaks, gate determinístico mantido no CI.
3. Removidas referências de linha frágeis do Makefile/pre-commit/CI nas linhas P0 da matriz.
4. Adicionada nota curta de convenção de menu (canônicos/aliases, help dinâmico, `make check`, `make reports`, `make status-check` report-only/efêmero; sem promoção a bloqueante).
5. Validações executadas.

## Evidências
- `docs/ARCHITECTURE.md:229-242` (matriz §5.3 atualizada + nota convenção menu)
- `cmd: python3 -m pytest -q | exit=0 | 331 passed, 3 subtests passed in 37.89s`
- `cmd: make docs-check | exit=0 | [OK] snapshot sem drift: /tmp/opencode/operational-snapshot.json ; [OK] status sem drift: /tmp/opencode/STATUS-OPERACIONAL.md`
- `cmd: python3 scripts/validate-gates-matrix.py --root . --verbose | exit=0 | OK: matriz §5.3 consistente com Makefile/CI/pre-commit (checks B1)`
- `cmd: rg -n "Sem target dedicado|make validate" docs/ARCHITECTURE.md | confirma SoT=make sot-check (canônico)/alias make validate; "Sem target dedicado" permanece apenas R12/R13 (real)`

## Riscos / Bloqueios
- Sem bloqueios. Risco residual baixo: refs textuais de evidência (README/AGENTS) permanecem como já existiam; sem impacto de semântica de gate.
