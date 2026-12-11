# Status de tarefas (project-tasks)

## Propósito
Fonte versionada (input curado) para acompanhamento mínimo de tarefas do projeto. Não substitui evidências de gates/CI nem decisões de governança.

## RMT-1 — Registro Mínimo de Tarefa (antes de F_EXEC)
**Regra:** antes de qualquer `F_EXEC` que altere código, scripts, testes, CI, Makefile ou docs operacionais, criar/atualizar o registro mínimo da tarefa em `docs/status/project-tasks.json`.

- **Sem registro mínimo válido => não despachar implementação.** Registrar `blocked`/`[LACUNA]` no contexto da decisão e criar o registro antes de executar.
- Ao iniciar: status `em_andamento`, escopo/aceite definidos.
- Ao concluir/bloquear: atualizar `status`, `evidence`, `blocked_by` (se bloqueado), `notes` e `updated_at`.

## RMT-2 — Plano de implementação (antes de F_EXEC não trivial)
**Regra:** antes de implementação **não trivial** (`F_EXEC`), criar/atualizar plano em `docs/status/plans/<TASK-ID>-<slug>.md` e referenciar o path relativo em `plan_ref` no `docs/status/project-tasks.json`.

- **Trivial:** aplicar somente RMT-1 (sem plano obrigatório).
- **Não trivial:** RMT-1 + RMT-2 (plano + `plan_ref`).
- Ao iniciar/concluir/bloquear a execução, atualizar o `Status do plano` e manter link/evidência coerentes com a task.

**Template mínimo do plano:**
- Objetivo/contexto
- Escopo (inclui/fora)
- Passos (dependências/dono)
- Critérios de aceite/evidência esperada
- Riscos/[LACUNA]/rollback
- Status do plano (`rascunho | aprovado | em_execucao | concluido | bloqueado`)
- Link da task

## Campos mínimos obrigatórios (por tarefa)
- `id` (único, ordenado por id no arquivo)
- `title`
- `status` (`pendente | em_andamento | concluido | bloqueado`)
- `owner`
- `scope`
- `acceptance` (lista)
- `evidence` (lista; pode conter `[LACUNA]` antes de executar)
- `blocked_by` (lista; obrigatória quando bloqueado; vazia caso contrário)
- `notes` (texto; pode usar `[LACUNA]`/`[PREMISSA]`)
- `updated_at` (YYYY-MM-DD)
- `plan_ref` (opcional; path relativo para `docs/status/plans/...` ou `""`/`null`; preencher quando houver plano RMT-2)

## Estados e transições
- `pendente` -> `em_andamento` (quando despacho/execução iniciar)
- `em_andamento` -> `concluido` (aceite atendido + evidência registrada)
- `em_andamento` -> `bloqueado` (impedimento real; preencher `blocked_by` + evidência/[LACUNA])
- `bloqueado` -> `em_andamento` (impedimento removido, com nota/evidência)
- `pendente` -> `bloqueado` (impedimento conhecido antes de iniciar)

## Regras operacionais
- Ordenar tarefas por `id`.
- Sem segredos/tokens/credenciais.
- Evidência deve ser verificável (comando, arquivo, log, PR/CI) ou `[LACUNA]` explícita.
- `blocked_by` deve identificar dependência/decisão/gate concreto.

## Check de encerramento (RMT-1)
- Ao final de cada Tn: atualizar a task em `docs/status/project-tasks.json` (`status`, `evidence`, `updated_at`, `blocked_by`/`notes` quando aplicável) **antes** de sintetizar `F_SYN`.
- Rodar `make docs-status` para regenerar o snapshot/STATUS efêmero e confirmar contagens/estado.
- Lembrete semântico: `docs-check`/geração sem drift = Geração OK; **não** indica saúde operacional PASS/WARN (ver `health` no snapshot/STATUS).

## Retenção/arquivamento
- **Ativo** (`docs/status/project-tasks.json`): mantém `pendente` / `em_andamento` / `bloqueado` + últimas **10** tasks `concluido`.
- **Excedente concluído**: mover para `docs/status/archive/project-tasks-YYYY-MM.json` (lote mensal, `schema_version: project-tasks-archive.v1`). Não reescrever meses fechados; se o arquivo do mês já existir, criar novo lote determinístico com sufixo `-2`, `-3` etc. (ex.: `project-tasks-2026-12-2.json`).
- **Planos**: planos de tasks arquivadas movem para `docs/status/plans/archive/` e o `plan_ref` da task no archive deve apontar para o caminho arquivado.
- **Soft limits (recomendação)**: ativo <= 100KB ou <= 60 tasks; `evidence` por task <= 5 itens.
- **Efêmeros**: `/tmp/opencode/*` nunca versionados.
- **Comandos**:
  - `make tasks-check` (canônico, report-only): valida contrato mínimo do `project-tasks.json`.
  - `make tasks-archive` (dry-run por padrão): calcula arquivamento sem escrever.
  - Aplicar: `make tasks-archive TASKS_ARCHIVE_APPLY=1` (ou `python3 scripts/archive-project-tasks.py --input docs/status/project-tasks.json --apply --json`).

## Derivação (não-SoT)
- `docs/status/project-tasks.json` = input curado versionado.
- Saída de `make docs-status` = derivada efêmera e **não-SoT** (não editar manualmente como fonte).
- Schema: `project-tasks.v1` (campo `schema_version` no JSON).
