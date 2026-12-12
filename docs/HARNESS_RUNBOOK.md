# HARNESS RUNBOOK — Consulta/Envio Externo (B mínima)

## Objetivo
Runbook operacional determinístico para consulta/envio externo com gates executáveis (RC-A..D) e wrapper canônico (`external_send_harness.py`). O modelo propõe; o script bloqueia por exit code. **Nenhum envio real sem Gate Humano 1.**

## Pré-requisitos

- Repo: `opencode-orchestrator` (branch de trabalho, ex.: `feat/harness-pilot`); Python 3 disponível.
- Scripts presentes: `scripts/enforce-external-send-gates.py`, `scripts/external_send_harness.py`.
- Artefatos do pacote/consulta preparados em dir de trabalho (ex.: `/tmp/opencode/external-consult/<EXT_ID>/`): `package.exact.md` (bytes exatos), `preflight*.json` (capturado), `approval.json` (registro Gate Humano 1), `retry-state.json` (quando aplicável).
- `EXT_ID` e `target_url` definidos e consistentes.
- Aprovação humana registrada (Classe C / Gate Humano 1) antes de qualquer envio externo.
- Sem commit/push/merge/PR sem autorização explícita do mantenedor.

## Sequência canônica (ordem obrigatória)

1. **(Se aplicável) Plan gate (RC-C)** — valida registro plano-aprovado->execução.
2. **Init run** — cria `run_state.json` + `events.jsonl` (estado `INIT`).
3. **Preflight gate (RC-A)** — valida artefato de preflight (`connected==true`, freshness).
4. **Approval record humano (Classe C via `ask`/confirmação explícita)** — obter/registrar `approval.json` vinculante (hash do pacote aprovado, ext_id, target, approved_by, approved_at). **Obrigatório antes do envio.**
5. **Hash gate (RC-B)** — valida `sha256(package.exact.md) == approved_sha256`.
6. **`check-pre-send` (wrapper canônico)** — executa preflight+approval+hash(+retry-guard opcional); só avança para `READY_TO_SEND` em exit 0.
7. **Envio manual assistido** — **somente após gates pass (exit 0 / READY_TO_SEND)**. Registrar transição `SENT` apenas com evidência real.
8. **Capture** — capturar resposta/artefatos pós-envio; registrar `CAPTURED`.
9. **Fingerprint (RC-B suporte)** — anti-duplicata pre/post.
10. **Bundle (RC-D suporte)** — validar bundle mínimo de evidência.
11. **`verify-log`** — verificar cadeia hash do `events.jsonl`.
12. **`status`** — confirmar estado final e ponteiros.

## Comandos exatos (canônicos)

> Substitua placeholders (`<...>`) por valores reais. Use `--now` para determinismo em replay.

```bash
# 0) (Se aplicável) Plan gate (RC-C)
python3 scripts/enforce-external-send-gates.py plan-gate \
  --record /tmp/opencode/external-consult/<EXT_ID>/plan-approval.json \
  --required-scope external-send \
  --max-age-seconds 86400

# 1) Init run (FSM)
python3 scripts/external_send_harness.py init \
  --run-id <RUN_ID> --ext-id <EXT_ID> --target-url <TARGET_URL> \
  --out-dir /tmp/opencode/external-consult/<EXT_ID> --now <ISO8601>

# 2) Preflight gate (RC-A)
python3 scripts/enforce-external-send-gates.py preflight \
  --artifact /tmp/opencode/external-consult/<EXT_ID>/preflight.json \
  --max-age-seconds 1800
# exit 0=pass, 2=blocked

# 3) (HUMANO) Approval record (Classe C / Gate Humano 1 via ask)
# Criar/validar /tmp/opencode/external-consult/<EXT_ID>/approval.json com:
# schema_version, decision="approved", approved_by, approved_at(ISO8601),
# approved_sha256(hex64 do package.exact.md), ext_id, target.
python3 scripts/enforce-external-send-gates.py approval \
  --package /tmp/opencode/external-consult/<EXT_ID>/package.exact.md \
  --approval-record /tmp/opencode/external-consult/<EXT_ID>/approval.json \
  --expected-ext-id <EXT_ID> --expected-target <TARGET_URL>

# 4) Hash gate (RC-B) — redundância explícita (o wrapper também valida)
python3 scripts/enforce-external-send-gates.py hash \
  --package /tmp/opencode/external-consult/<EXT_ID>/package.exact.md \
  --approved-sha256 <APPROVED_SHA256_HEX64> \
  --approval-record /tmp/opencode/external-consult/<EXT_ID>/approval.json

# 5) Transições de preparo + gate pré-envio (wrapper canônico)
python3 scripts/external_send_harness.py transition \
  --run-state /tmp/opencode/external-consult/<EXT_ID>/run_state.json \
  --to PREFLIGHT_OK --now <ISO8601>
python3 scripts/external_send_harness.py transition \
  --run-state /tmp/opencode/external-consult/<EXT_ID>/run_state.json \
  --to APPROVED --note "Gate Humano 1 registrado" --now <ISO8601>

python3 scripts/external_send_harness.py check-pre-send \
  --run-state /tmp/opencode/external-consult/<EXT_ID>/run_state.json \
  --preflight /tmp/opencode/external-consult/<EXT_ID>/preflight.json \
  --package /tmp/opencode/external-consult/<EXT_ID>/package.exact.md \
  --approval-record /tmp/opencode/external-consult/<EXT_ID>/approval.json \
  --expected-ext-id <EXT_ID> --expected-target <TARGET_URL> \
  --max-age-seconds 1800 --now <ISO8601>
# exit 0 => READY_TO_SEND | exit 2 => BLOCKED (fail-closed)

# 6) SOMENTE APÓS EXIT 0: envio manual assistido (humano executa a ação no browser/tool)
# Registrar transição SENT com evidência:
python3 scripts/external_send_harness.py transition \
  --run-state /tmp/opencode/external-consult/<EXT_ID>/run_state.json \
  --to SENT --note "envio manual assistido confirmado" --now <ISO8601>

# 7) Capture + fingerprint + bundle
python3 scripts/enforce-external-send-gates.py fingerprint \
  --pre /tmp/opencode/external-consult/<EXT_ID>/pre-send.json \
  --post /tmp/opencode/external-consult/<EXT_ID>/post-send.json

python3 scripts/enforce-external-send-gates.py bundle \
  --dir /tmp/opencode/external-consult/<EXT_ID> --require-response

# 8) Registrar CAPTURED + verificar cadeia + status
python3 scripts/external_send_harness.py transition \
  --run-state /tmp/opencode/external-consult/<EXT_ID>/run_state.json \
  --to CAPTURED --note "resposta capturada e bundle válido" --now <ISO8601>
python3 scripts/external_send_harness.py verify-log \
  --log /tmp/opencode/external-consult/<EXT_ID>/events.jsonl
python3 scripts/external_send_harness.py status \
  --run-state /tmp/opencode/external-consult/<EXT_ID>/run_state.json
```

## Stop conditions (fail-closed)

Parar imediatamente (não enviar; não avançar) se ocorrer qualquer um:
- **Qualquer exit `2`** de gate/harness (blocked/falha fechada) ou exit `3` (uso/erro).
- **Hash mismatch** (`approved_sha256` != `computed_sha256`) ou hash/formato inválido.
- **Preflight stale/ausente/inválido** ou `connected!=true`.
- **Sem aprovação humana** (approval record ausente/inválido/`decision!=approved`/campos faltando).
- **Retry pós-submit** sem reaprovação humana (`submit_performed==true` ou `attempt>1` sem `human_reapproval==true`).
- **Transição FSM inválida** (estado não muda; exit 2).
- **Divergência de escopo/alvo** (`ext_id`/`target` diferentes do esperado) ou evidência incompleta.

Ação em stop: registrar bloqueio (evento/estado conforme harness), corrigir causa, obter nova aprovação quando payload/alvo mudar, rerun determinístico.

## Onde ficam artefatos/logs

- Estado do run: `/tmp/opencode/external-consult/<EXT_ID>/run_state.json`
- Log hash-chained (append-only): `/tmp/opencode/external-consult/<EXT_ID>/events.jsonl`
- Artefatos de consulta/envio: `/tmp/opencode/external-consult/<EXT_ID>/` (ex.: `preflight*.json`, `package.exact.md`, `approval.json`, `pre-send.json`, `post-send.json`, `response.raw.md`, `sha256.txt`, `evidence.json`, `rerun.md`, snapshots/evals conforme bundle)
- Telemetria do enforcer (JSONL): `.opencode/audit/external-gate-events.jsonl` (default; override `--telemetry-log`)
- Baseline/reconciliação (evidência deste spike): `/tmp/opencode/harness-baseline/` e `/tmp/opencode/harness-reconcile/state-manifest.json`

## Classe C (controle)

- **Classe C (exige autorização explícita do mantenedor + gates):** `git commit`, `git push`, `gh`/PR, merge, configuração remota, publicação/ativação remota, e **envio externo sem Gate Humano 1**.
- **Gate Humano 1:** aprovação humana explícita e registrada (`approval.json`) antes de qualquer envio externo. O harness/enforcer valida o registro, **não substitui** a aprovação humana.
- Sem autorização explícita: não executar ações Classe C.

## Nota de limitação

- **[LACUNA runtime]:** o harness é wrapper canônico por processo/contrato; **não intercepta tool-call interna do OpenCode**. A chamada real ao browser/tool depende de disciplina operacional. O harness prova gates/transições/log; evidência de envio real exige artefatos externos (snapshot/response/fingerprint) e confirmação humana.
- Telemetria do enforcer: escrita JSONL é fail-open de I/O (não mascara decisão do gate).
- Sem dependências externas (stdlib Python 3).

## Referências

- `docs/HARNESS_B_MINIMA.md`
- `docs/EXTERNAL_SEND_GATES.md`
- `docs/HARNESS_SPIKE_F1.md`
- `scripts/external_send_harness.py`
- `scripts/enforce-external-send-gates.py`
