# TASK-013 — Corrigir A1/A2/M1/M3 archive worker + row §5.3

- **Status:** concluido
- **Owner:** maintainer
- **Atualizado em:** 2026-12-11
- **Escopo:** `scripts/archive-project-tasks.py` + `Makefile` + `.github/workflows/ci.yml` + `docs/ARCHITECTURE.md` + `tests` + `docs/status/*`

## Objetivo

Corrigir findings A1 (exit/atomicidade em apply), A2 (validação de contrato antes de mutar), M1 (`archived_at` determinístico, sem `date.today()`), M3 (tasks-check wired no CI report-only) e adicionar row report-only em §5.3.

## Ações executadas

1. **A2 (validação pré-mutação):** `scripts/archive-project-tasks.py` carrega `validate_tasks` de `scripts/validate-project-tasks.py` (import por caminho, mesmo dir; fallback defensivo mínimo). Se contrato inválido: `ok=false`, issues normalizadas, **exit 2**, sem escrita (dry-run/apply).
2. **A1 (exit/atomicidade):** semântica de exit explícita (`0` sucesso/report-only; `1` falha operacional em apply; `2` uso/parse/contrato inválido). Em apply: escreve `archive` e `active` com tmp+`os.replace` **antes** de mover planos; se move falhar, reporta `PLAN_MOVE_ERROR`, `ok=false`, **exit 1** (risco residual de ref mismatch apenas nesse cenário de erro de FS, reportado; não silencioso). Dry-run sem escrita.
3. **M1 (determinismo):** arg `--archived-at YYYY-MM-DD` (opcional). Apply: usa arg ou `max(updated_at)` das tasks movidas (YYYY-MM-DD); fallback `0000-00-00`. Dry-run: `archived_at` omitido/null; sem data atual. `_month_for_archive` não usa `date.today()`.
4. **M3 (CI report-only):** `.github/workflows/ci.yml` step "Operational snapshot/docs drift (report-only)" inclui `python3 scripts/validate-project-tasks.py --input docs/status/project-tasks.json --json` (report-only, `continue-on-error: true`). Sumário CI atualizado. `make docs-check` sem mudança de semântica; `tasks-check` já estava em `make reports`.
5. **§5.3:** adicionada row report-only "Operational snapshot/docs drift (F3) + tasks-check" em `docs/ARCHITECTURE.md` com comando/Makefile/CI/owner/critério de promoção (Classe C, após observação TASK-005). Sem promoção a bloqueante.
6. **Testes:** `tests/test_archive_project_tasks.py` atualizado (copia validate-project-tasks.py; cobre contrato inválido=>exit 2 sem escrita; falha de move=>exit 1 com issue; `--archived-at` determinístico; dry-run sem archived_at).

## Critérios de aceite

- [x] A1: apply falha com exit!=0 e sem estado parcial silencioso
- [x] A2: input validado antes de mutar/arquivar
- [x] M1: archived_at determinístico (sem date.today)
- [x] M3: tasks-check wired em CI report-only/docs-check fluxo (CI step report-only; make reports já continha tasks-check)
- [x] §5.3 tem row report-only para Operational snapshot/docs drift
- [x] pytest/docs-check passam

## Evidências

- `cmd: python3 -m pytest -q tests/test_archive_project_tasks.py tests/test_validate_project_tasks.py tests/test_generate_operational_snapshot.py tests/test_render_operational_status.py` -> 38 passed
- `cmd: python3 -m pytest -q` -> 335 passed, 3 subtests passed
- `cmd: python3 scripts/archive-project-tasks.py --input docs/status/project-tasks.json --json` -> `dry_run=true moved_tasks=0 ok=true issues=[]` (exit 0)
- `cmd: python3 scripts/validate-project-tasks.py --input docs/status/project-tasks.json --json` -> `ok=true tasks_total=11 issues_count=0`
- `cmd: make docs-check` -> `OK: snapshot sem drift.` / `OK: status sem drift.`
- `file: scripts/archive-project-tasks.py` (A1/A2/M1)
- `file: .github/workflows/ci.yml` (tasks-check no step report-only)
- `file: docs/ARCHITECTURE.md` (§5.3 row report-only)
- `file: tests/test_archive_project_tasks.py` (novos casos)

## Riscos/Lacunas

- [LACUNA] RMT-1 foi atualizado no mesmo turno após alterações de código (ordem solicitada era antes de alterar; artefatos e evidências registrados).
- Residual conhecido (aceito pela task): se move de plano falhar após JSONs persistidos, há risco pequeno de ref mismatch; o erro é reportado com `ok=false` e exit 1 (não silencioso).
