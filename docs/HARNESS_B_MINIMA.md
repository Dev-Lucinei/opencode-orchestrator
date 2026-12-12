# HARNESS B MÍNIMA — Envio Externo Determinístico

## Propósito
Camada **B mínima** (harness determinístico) que **envolve** o fluxo de consulta/envio externo.
O modelo propõe; o harness/script bloqueia por exit code. Não navega, não chama API externa.

Princípios (Tamakoshi): contrato por tarefa, artefato com hash, quem faz não valida, gate=exit code, rerun determinístico, handoff por estado/artefato.

## Componentes
- `scripts/external_send_harness.py` — wrapper canônico (FSM + log hash-chained + orquestração de gates).
- `scripts/enforce-external-send-gates.py` — gates RC-A..D (reusado, sem duplicação de lógica).
- `tests/test_external_send_harness.py` — testes do harness.
- `tests/test_enforce_external_send_gates.py` — testes dos gates (existente).
- `docs/EXTERNAL_SEND_GATES.md` — contrato dos gates.

## Mapeamento F-1..F6 (implementado)

| Fase | Objetivo | Implementação B mínima |
|---|---|---|
| F-1 Contrato por tarefa | Entradas/saídas explícitas | `init` exige `--run-id --ext-id --target-url --out-dir`; estado persistido em `run_state.json`; eventos em `events.jsonl`. |
| F-2 Artefato com hash | Evidência verificável | Hash chain SHA-256 por evento (`prev_hash` + `event_hash` sobre JSON canônico sem `event_hash`); `verify-log` recomputa. |
| F-3 Quem faz não valida | Separação proposta/decisão | Gates executados pelo enforcer (`enforce-external-send-gates.py`) via subprocess; harness apenas orquestra e registra decisão. |
| F-4 Gate = exit code | Bloqueio determinístico | `0=ok/pass`, `2=blocked/transição inválida/falha fechada`, `3=uso/erro interno`. JSON stdout em toda invocação. |
| F-5 Rerun determinístico | Mesma entrada => mesma decisão | `--now` fixa timestamps; sequência idêntica em dirs limpos produz mesmos estados/exit codes/seq/from-to/hashes (testado). |
| F-6 Handoff por estado/artefato | Retomada auditável | `run_state.json` (estado atual, last_seq/hash, ponteiro do log) + `events.jsonl` (cadeia append-only) + `status`. |

## FSM mínima (consulta/envio externo)

Estados: `INIT`, `PREFLIGHT_OK`, `APPROVED`, `READY_TO_SEND`, `SENT`, `CAPTURED`, `BLOCKED`, `FAILED`.

Transições permitidas:
- `INIT -> PREFLIGHT_OK | BLOCKED | FAILED`
- `PREFLIGHT_OK -> APPROVED | BLOCKED | FAILED`
- `APPROVED -> READY_TO_SEND | BLOCKED | FAILED`
- `READY_TO_SEND -> SENT | BLOCKED | FAILED`
- `SENT -> CAPTURED | BLOCKED | FAILED`
- `BLOCKED -> PREFLIGHT_OK | FAILED`
- `CAPTURED` terminal
- `FAILED` terminal

Qualquer transição fora da lista: exit `2`, estado não muda.

## Formato do evento (JSONL, hash-chained)

Campos: `seq`, `prev_hash`, `event_hash`, `ts`, `run_id`, `ext_id`, `from_state`, `to_state`, `actor`, `note`, `gate_results`, `artifacts`, `command`.

- `seq`: inteiro contíguo a partir de 1.
- `prev_hash`: `"GENESIS"` no primeiro evento; depois `event_hash` do evento anterior.
- `event_hash`: `sha256(canonical_json(evento_sem_event_hash))`.
- Canonical JSON: `json.dumps(obj, sort_keys=True, separators=(',',':'), ensure_ascii=False)`.

## Comandos canônicos

```bash
# 1) Inicializar run
python3 scripts/external_send_harness.py init \
  --run-id run-001 --ext-id EXT-... --target-url https://chat.deepseek.com/... \
  --out-dir /tmp/opencode/external-consult/EXT-... --now 2026-12-11T22:00:00Z

# 2) Transições explícitas (evidência humana/processo)
python3 scripts/external_send_harness.py transition --run-state /tmp/.../run_state.json --to PREFLIGHT_OK --now 2026-12-11T22:00:01Z
python3 scripts/external_send_harness.py transition --run-state /tmp/.../run_state.json --to APPROVED --note "Gate Humano 1" --now 2026-12-11T22:00:02Z

# 3) Gate pré-envio (wrapper canônico): preflight + approval + hash + retry-guard(opcional)
python3 scripts/external_send_harness.py check-pre-send \
  --run-state /tmp/.../run_state.json \
  --preflight /tmp/.../preflight.json \
  --package /tmp/.../package.exact.md \
  --approval-record /tmp/.../approval.json \
  --expected-ext-id EXT-... --expected-target https://chat.deepseek.com/... \
  --max-age-seconds 1800 --now 2026-12-11T22:00:03Z
# exit 0 => READY_TO_SEND; exit 2 => BLOCKED + gate_results

# 4) Status / verificação de cadeia
python3 scripts/external_send_harness.py status --run-state /tmp/.../run_state.json
python3 scripts/external_send_harness.py verify-log --log /tmp/.../events.jsonl
```

## `check-pre-send` (ordem e semântica)
1. `preflight` (enforcer) — bloqueia se ausente/inválido/stale/`connected!=true`.
2. `approval` (enforcer) — bloqueia se registro inválido/não aprovado/hash/ext_id/target divergente.
3. `hash` (enforcer) — `approved_sha256` **vem do approval-record**; bloqueia em mismatch.
4. `retry-guard` (enforcer, opcional) — bloqueia retry cego após submit sem reaprovação.

- Todos pass => transição `APPROVED -> READY_TO_SEND`, exit `0`.
- Qualquer bloqueio => transição `APPROVED -> BLOCKED` (quando permitido pela FSM), exit `2`, evento registra `gate_results`.
- Estado inválido para a transição resultante => exit `2` fail-closed (sem mascarar).

## Limites / lacunas (explícitas)
- **Não intercepta tool-call interna do OpenCode**: é wrapper canônico obrigatório por processo/contrato; a chamada real ao browser/tool ainda depende de disciplina operacional.
- **Não prova envio real**: prova gates locais e transições de estado; evidência de envio/captura continua exigindo artefatos externos (snapshot/response/fingerprint).
- **Gate Humano 1/Classe C permanecem obrigatórios**: o harness valida registro de aprovação, não substitui aprovação humana.
- **Telemetria do enforcer**: escrita JSONL é fail-open de I/O (não mascara decisão do gate); ver `docs/EXTERNAL_SEND_GATES.md`.
- **Sem dependências externas**: stdlib Python 3.

## Validação
```bash
python3 -m py_compile scripts/external_send_harness.py scripts/enforce-external-send-gates.py
python3 -m pytest -q tests/test_external_send_harness.py tests/test_enforce_external_send_gates.py -v
make validate-harness
```
