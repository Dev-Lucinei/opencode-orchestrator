# Smoke Browse E2E Playbook (mínimo, factual)

## Objetivo
Validar o transporte primário `browse` (OpenCode) com um smoke neutro, read-only, sem submit externo, gerando bundle de evidência reprodutível.

## Pré-requisitos
- Runtime com tool `browse` disponível.
- `status` com `connected:true` e pairing/instalação já ok (sem auto-instalar/pair).
- Alvo neutro (ex.: `https://example.com/`), sem login, sem PII, sem submit externo.
- Gate 1: **nenhum submit externo** sem confirmação humana explícita; este smoke não realiza submit.

## Sequência canônica
1. `status` (preflight) — capturar raw.
2. `navigate` — abrir alvo neutro; registrar handle/tab.
3. `snapshot` — capturar evidência textual/a11y.
4. `eval` (read-only) — confirmar URL/título/estado esperado.
5. `close` — fechar aba/tab do smoke.

Sequência resumida: `status -> navigate -> snapshot -> eval -> close`.

## Bundle de evidência (formato)
Diretório: `/tmp/opencode/external-consult/<SMOKE_ID>/` (ou equivalente de sessão).

Arquivos mínimos:
- `preflight-status.raw.json` — saída raw do status/preflight.
- `navigate.result.json` — resultado do navigate (tab/handle/url).
- `snapshot.txt` — snapshot/a11y textual.
- `eval.result.json` — resultado do eval read-only.
- `close.result.json` — confirmação de fechamento.
- `evidence.json` — índice/resumo machine-readable do smoke (validado por `schemas/evidence.v1.schema.json`).
- `rerun.md` — nota de rerun seguro.

`evidence.json` (campos mínimos): `schema_version`, `smoke_id`, `ts`, `captured_at` (**seam** de captura ISO8601), `transport_attempted`, `transport_selected`, `connected`, `target{url,title,fingerprint_real_ou_lacuna}`, `steps[]`, `result`, `no_external_submit`, `notes`.

## Critérios (procedimento) e autoridade de pass/fail
- **Pass (procedimental):** `connected:true`, sequência completa ok, alvo neutro confirmado, `no_external_submit:true`, evidências presentes.
- **Fail (procedimental):** tool/ação falha com transporte conectado, alvo inconsistente, ou evidência obrigatória ausente.
- **Blocked:** `connected:false`/pairing ausente/tool browse ausente no runtime. Registrar evidência raw de preflight/ausência, `nextStep` acionável e parar. **Sem install/pair automático**.

**Autoridade de pass/fail do gate:** `docs/EXTERNAL_SEND_GATES.md` (sem 2º PASS). Este playbook define procedimento e bundle; não cria gate paralelo de PASS.

## Rerun seguro
- Rerun seguro para o mesmo `smoke_id` lógico: reutilizar mesmo alvo neutro e mesmo bundle/identificador lógico; registrar novo timestamp/evento se houver trilha de execução.
- Não repetir ações destrutivas; não realizar submit externo.
- Se já `blocked` por preflight, apenas atualizar evidência raw/lacuna (sem loop).

## Exemplo real (bundle local)
- Bundle: `/tmp/opencode/external-consult/SMOKE-BROWSE-NEUTRAL-20261212T005636Z/`
- Evidência (`evidence.json`): `result: "pass"`, `transport_attempted:["browse"]`, `transport_selected:"browse"`, `connected:true`, alvo `https://example.com/` (`Example Domain`), `no_external_submit:true`, `captured_at` registrado (seam).
- Passos registrados: `status`, `navigate`, `snapshot`, `eval`, `close` (todos `ok:true`).
- Observação: `fingerprint_real_ou_lacuna` registrado como lacuna explícita (`lacuna:fingerprint-not-calculated ...`) por ser smoke neutro; sem placeholder inventado.
