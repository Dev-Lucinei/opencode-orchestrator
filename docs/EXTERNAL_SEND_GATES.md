# EXTERNAL SEND GATES (Degrau B)

## Propósito
Enforcement local executável (fail-closed) para os gates RC-A..D de envio externo.
Este script **não navega**, **não usa browse** e **não substitui** Gate Humano 1 / Classe C.
Ele valida apenas artefatos locais e retorna exit code determinístico.

- Script: `scripts/enforce-external-send-gates.py`
- Testes: `tests/test_enforce_external_send_gates.py`
- Target: `make validate-external-gates`

## Contrato de saída / exit codes
- `exit 0` = `status: pass` (gate satisfeito)
- `exit 2` = `status: blocked` (falha fechada / bloqueio)
- stdout: 1 objeto JSON por invocação (campos incluem `ok`, `gate`, `status`, `reason`, `nextStep` quando bloqueado, `telemetry_log`)

## Telemetria (RC-D)
- Em toda invocação (pass ou blocked), o script anexa 1 linha JSONL no log de telemetria.
- Default: `.opencode/audit/external-gate-events.jsonl` (relativo ao CWD). Override: `--telemetry-log <path>`.
- Campos mínimos do evento: `ts` (ISO8601 UTC), `gate`, `status`, `reason`, `exit_code`, `argv`, `cwd`, `pid`.
- **Fail-open apenas de escrita de telemetria**: se o append falhar, o output JSON inclui `telemetry_error`, mas o **exit code do gate é preservado** (decisão do gate permanece fail-closed).
- O output JSON sempre inclui `telemetry_log`.

## Mapa RC -> gate

| RC | Risco | Subcomando | O que bloqueia (fail-closed) |
|---|---|---|---|
| RC-A | Retry cego / envio sem preflight real | `preflight`, `retry-guard` | preflight ausente/inválido/stale/connected!=true; retry após submit sem reaprovação humana; attempt>1 sem reaprovação |
| RC-B | Hash aprovado != hash enviado / duplicata | `hash`, `approval`, `fingerprint` | hash mismatch/formato inválido/pacote ausente; registro de aprovação inválido/não aprovado/sem approved_by/hash mismatch/ext_id-target divergente; fingerprint 0 (send_unconfirmed) ou >1 (duplicate_risk) |
| RC-C | Sem gate executável plano-aprovado->execução | `plan-gate` | registro ausente/inválido/não aprovado/campos faltando/escopo divergente/stale (quando `--max-age-seconds`) |
| RC-D | Telemetria insuficiente | telemetria JSONL + `bundle` | bundle de evidência incompleto; evento JSONL registrado por invocação |

## Comandos canônicos

### 1) Preflight (RC-A)
```bash
python3 scripts/enforce-external-send-gates.py preflight \
  --artifact /tmp/opencode/external-consult/<ext_id>/preflight-send.raw.json \
  --max-age-seconds 1800
# opcional determinístico: --now 2026-12-11T22:00:00Z
# opcional: --telemetry-log .opencode/audit/external-gate-events.jsonl
```
Passa: `connected==true`, `captured_at` ISO8601 válido, idade <= max-age.
Bloqueia: ausente, JSON inválido, connected!=true, pairingState não conectado, stale, clock skew.

### 2) Hash do pacote (RC-B)
```bash
python3 scripts/enforce-external-send-gates.py hash \
  --package /tmp/opencode/external-consult/<ext_id>/package.exact.md \
  --approved-sha256 <sha256-hex64> \
  --approval-record /tmp/opencode/external-consult/<ext_id>/approval.json
```
Passa: sha256 calculado dos bytes exatos == hash aprovado.
Bloqueia: pacote ausente, hash aprovado formato inválido, mismatch (mostra `approved_sha256` e `computed_sha256`).

### 3) Approval record vinculante (RC-B / Gate Humano 1)
```bash
python3 scripts/enforce-external-send-gates.py approval \
  --package /tmp/opencode/external-consult/<ext_id>/package.exact.md \
  --approval-record /tmp/opencode/external-consult/<ext_id>/approval.json \
  --expected-ext-id EXT-... \
  --expected-target https://chat.deepseek.com/...
```
Registro JSON requerido: `schema_version`, `decision=="approved"`, `approved_by` (não vazio), `approved_at` (ISO8601), `approved_sha256` (hex64), `ext_id` (quando esperado), `target` (quando esperado).
Bloqueia: ausente/inválido/decision!=approved/campos faltando/hash inválido/mismatch/ext_id-target divergente.

### 4) Plan gate (RC-C, plano-aprovado -> execução)
```bash
python3 scripts/enforce-external-send-gates.py plan-gate \
  --record /tmp/opencode/external-consult/<ext_id>/plan-approval.json \
  --required-scope external-send \
  --max-age-seconds 86400
```
Registro requerido: `schema_version`, `decision=="approved"`, `approved_by`, `approved_at` (ISO8601), `plan_id`, `scope`.
Bloqueia: ausente/inválido/não aprovado/campos faltando/escopo divergente/stale (quando max-age informado).

### 5) Fingerprint anti-duplicata (RC-B suporte)
```bash
python3 scripts/enforce-external-send-gates.py fingerprint \
  --pre /tmp/opencode/external-consult/<ext_id>/pre-send.json \
  --post /tmp/opencode/external-consult/<ext_id>/post-send.json
```
Pre: `package_sha256` (hex64), `fingerprint` (string). Post: `user_messages` (lista com `fingerprint` ou `sha256`), `assistant_messages_count` (int opcional).
Regra: count==1 pass; ==0 blocked `send_unconfirmed`; >1 blocked `duplicate_risk`.

### 6) Bundle de evidência (RC-D suporte)
```bash
python3 scripts/enforce-external-send-gates.py bundle \
  --dir /tmp/opencode/external-consult/<ext_id> \
  --require-response
```
Exige no dir: `preflight*.json`, `navigate*.json`, `snapshot*`, `eval*`, (`close*` OU `BLOCKED-*.txt`), `evidence.json`, `rerun.md`. Com `--require-response`: também `package.exact.md`, `response.raw.md`, `sha256.txt`.

### 7) Retry guard (RC-A)
```bash
python3 scripts/enforce-external-send-gates.py retry-guard \
  --state /tmp/opencode/external-consult/<ext_id>/retry-state.json
```
State: `submit_performed` (bool), `human_reapproval` (bool), `attempt` (int>=1), `same_payload` (bool opcional).
Bloqueia: `submit_performed==true` sem reaprovação; `attempt>1` sem reaprovação.

## Exemplos pass/blocked

### Pass (hash)
```json
{"approved_sha256":"0c44...","computed_sha256":"0c44...","gate":"hash","match":true,"ok":true,"reason":"hash match exato: pacote corresponde ao aprovado","status":"pass","telemetry_log":".opencode/audit/external-gate-events.jsonl"}
```

### Blocked (hash mismatch)
```json
{"approved_sha256":"d408...","computed_sha256":"0c44...","gate":"hash","match":false,"nextStep":"Regerar pacote e obter nova aprovação/hashes, ou usar o pacote aprovado exato.","ok":false,"reason":"hash mismatch: pacote não corresponde ao hash aprovado (falha fechada)","status":"blocked","telemetry_log":".opencode/audit/external-gate-events.jsonl"}
```

## Replay do incidente real (comandos exatos)

Artefatos reais (quando presentes localmente):
- preflight: `/tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/preflight-send.raw.json`
- pacote: `/tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/package.exact.md`
- sha256 real do pacote: `0c44b262913d5bb599d39162995c827bf0e981e0504aa29a0e7cf65980593a9e`

```bash
# 1) Preflight real conectado (deve PASSAR)
python3 scripts/enforce-external-send-gates.py preflight \
  --artifact /tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/preflight-send.raw.json \
  --max-age-seconds 999999999 --now 2026-12-12T01:50:00Z
# exit 0

# 2) Hash mismatch (d40821... aprovado != pacote real 0c44b2...) (deve BLOQUEAR)
python3 scripts/enforce-external-send-gates.py hash \
  --package /tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/package.exact.md \
  --approved-sha256 d40821aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
# exit 2, JSON contém approved_sha256 + computed_sha256 + reason mismatch

# 3) Hash correto (0c44b2...) (deve PASSAR)
python3 scripts/enforce-external-send-gates.py hash \
  --package /tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/package.exact.md \
  --approved-sha256 0c44b262913d5bb599d39162995c827bf0e981e0504aa29a0e7cf65980593a9e
# exit 0
```

## Notas de governança
- **Não substitui Gate Humano 1/Classe C**: aprovação humana continua obrigatória; o script apenas valida o registro/artefato.
- **Fail-closed**: ausência/ambiguidade/invalidez => exit 2.
- **Telemetria fail-open de escrita, gate fail-closed**: falha de append no JSONL não mascara a decisão do gate.
- **Integração obrigatória no fluxo**: chamar os subcomandos antes da ação correspondente (preflight antes de navegar/enviar; approval+hash antes de submit; plan-gate antes de transição para execução; fingerprint após tentativa; bundle no fechamento).
- **Determinismo**: mesma entrada + mesmo `--now` => mesma decisão/exit/payload de gate (timestamp do evento de telemetria pode variar).
