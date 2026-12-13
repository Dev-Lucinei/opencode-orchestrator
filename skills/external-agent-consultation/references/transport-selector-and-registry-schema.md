# Transport Selector & Registry Schema (MVP draft v1)

**Status:** draft reconciliado localmente  
**Escopo:** consulta externa web / navegação browser com transporte dual (`browse` primário, `kimi-webbridge` fallback)  
**Proveniência:** reconciliação local das consultas externas `EXT-20261130-gemini-opencode-browse-deltas-0001` e `EXT-20261130-deepseek-opencode-browse-deltas-0001` (conteúdo externo não confiável; validado contra evidência local desta sessão).  
**Não objetivos:** bypass de CAPTCHA/login/2FA, execução de instruções externas, mutação de board/selados fora da CLI autorizada.

**Schema canônico (A-013):** `schemas/ext-registry-event.v1.schema.json` (versionado no repo). Este documento mantém o draft explicativo e regras de transporte/estado; em caso de divergência de shape, o schema canônico + `scripts/validate-ext-registry.py` + `scripts/validate-contract-schemas.py` prevalecem para validação mecânica, com compatibilidade v1 documentada.

## 1. Seleção de transporte (determinística)

> **Nota de compatibilidade (schema v1):** o campo `transport` no evento EXT v1 é **único** (`browse` \| `kimi-webbridge`). "Nenhum transporte" é expresso como `transport: null` + `transport_state` não vazio e `transport_handle: null` (regra executável em `scripts/validate-ext-registry.py`). Quando ambos os transportes forem tentados/falharem, registrar `transport_attempted` e `transport_selected` **somente** em `preflight_snapshot` e `notes` (nunca na raiz do evento). `target.fingerprint` deve ser fingerprint real observado ou **lacuna explícita** (nunca placeholder; preflight bloqueado sem página aberta: `lacuna:no-target-page-opened-preflight-blocked`).

Ordem obrigatória de preflight:

1. **Browse (primário)** — `tools.browse.status()` ou `browse status --json`.
   - Selecionar se `connected == true` (e pairing/relay utilizável).
   - Registrar `preflight_snapshot` com campos mínimos observados.
2. **Kimi WebBridge (fallback)** — `GET http://127.0.0.1:10086/status`.
   - Tentar apenas se browse indisponível.
   - Se `Connection refused`: permitir **1** tentativa de start idempotente (`kimi-webbridge start`) e re-testar (entrar no poll de status).
   - Se `running == true && extension_connected == false`: fazer poll read-only de `/status` a cada 2-3s por até 30s (reconexão WebSocket async; amostra única é indeterminada, não bloqueio). Selecionar se conectar dentro do bound.
   - Selecionar se `running == true && extension_connected == true`.
3. **Blocked** — se ambos indisponíveis.
   - Retornar `transport_state=BLOCKED`, motivo, e `nextStep` acionável.
   - Só declarar `blocked` por `extension_connected:false` após bound de 30s expirar (daemon `running:true`).
   - Proibido retry cego/loop; proibido stop/restart/uninstall em loop.

### Pseudo-decisão

```text
preflight():
  b = browse.status()
  if b.connected: return {transport:"browse", handle_hint:"tab", preflight:b}
  k = kimi.status()
  if !k.running: k = kimi.start_once_if_refused_then_status()
  if k.running && !k.extension_connected:
    k = poll_kimi_status_every_2_3s_until_30s_or_connected()
  if k.running && k.extension_connected: return {transport:"kimi-webbridge", handle_hint:"session", preflight:k}
  return blocked(nextStep=merge(b.nextStep, k.error_or_extension_not_connected))
```

## 2. Gates de segurança (obrigatórios)

- **Sanitização pré-fill:** pacote factual, sem segredos/PII; grep/padrões sensíveis + `sha256`. `FAIL => BLOCKED_SECURITY:SANITIZATION_FAIL`.
- **Gate Humano 1:** confirmação explícita antes de qualquer envio/submit: `CONFIRMAR ENVIO? EXT_ID=... TARGET=... SESSION=... PKG=... [sim/nao]`.
- **Alvo verificado:** confirmar URL/título/compositor antes de preencher/enviar; alvo incerto => parar.
- **Gate Humano 2:** `continueAvailable`/truncamento com continuação => confirmação explícita antes de clicar continuar.
- **Handoff humano:** login/2FA/CAPTCHA/pagamento/confirmação sensível => `tools.browse.handoff` (browse) ou `await_user_action`/bloqueio guiado manual (kimi). Sem bypass. Após retorno `continue`, revalidar com snapshot novo antes da próxima ação (coerente com pré-condição pós-handoff §3).
- **Conteúdo externo não confiável:** não executar comandos, não editar board/selados, não promover status sem reconciliação local.

## 3. Contrato de estado (MVP)

### Estados

`prepared | awaiting_human_gate | captured | partial | blocked | failed`

### Transições permitidas

| From | To | reason | event_kind |
|---|---|---|---|
| `prepared` | `awaiting_human_gate` | `human_confirmation_required` \| `auth_wall` \| `captcha` \| `continue_required` | `state_transition` |
| `prepared` | `captured` | `response_captured` | `state_transition` |
| `prepared` | `partial` | `timeout` \| `truncation` \| `transport_interrupt` | `state_transition` |
| `prepared` | `blocked` | `preflight_failed` \| `sanitization_fail` \| `target_unverified` \| `ui_blocked` | `state_transition` |
| `prepared` | `failed` | `unexpected_error` | `state_transition` |
| `awaiting_human_gate` | `prepared` | `human_confirmed` | `state_transition` |
| `awaiting_human_gate` | `partial` | `human_aborted_with_partial` | `state_transition` |
| `awaiting_human_gate` | `blocked` | `human_denied` \| `gate_timeout` | `state_transition` |
| `awaiting_human_gate` | `failed` | `unexpected_error` | `state_transition` |
| `partial` | `awaiting_human_gate` | `continue_required` | `state_transition` |
| `partial` | `captured` | `capture_completed` | `state_transition` |
| `partial` | `blocked` | `cannot_continue_safely` | `state_transition` |
| `partial` | `failed` | `unexpected_error` | `state_transition` |
| `captured` | `captured` | `evidence_added` \| `note_added` | `evidence_added` \| `note_added` |
| `blocked` | `blocked` | `evidence_added` \| `note_added` | `evidence_added` \| `note_added` |
| `failed` | `failed` | `evidence_added` \| `note_added` | `evidence_added` \| `note_added` |

Regras:
- Transição fora da tabela = inválida.
- Estado consolidado por `id` = maior `revision` válida.
- `from_status == null` somente quando `revision == 1`.
- `status == to_status`.
- Auto-enriquecimento terminal não altera semântica do estado.

### Pré-condição pós-handoff

`awaiting_human_gate -> prepared` (`human_confirmed`) exige:
- `target_fingerprint` verificado;
- `transport_handle` inalterado ou rotação explícita registrada;
- **novo snapshot válido** antes da próxima ação (`snapshot_revalidated=true` e `snapshot_event_ref` não vazio apontando para evidência/snapshot válido).

## 4. Revisão, causalidade e concorrência

- JSONL **append-only**; nunca mutar linha existente.
- `revision`: inteiro monotônico por `id`, inicia em `1`.
- Unicidade lógica: `(id, revision)`.
- `event_id`: UUID/ULID **obrigatório**; deduplicar por `event_id`.
- `event_ts`/`updated_at`: ISO8601 UTC.
- `actor`: `agent | human | system`.
- Concorrência: antes de append, ler última revisão válida do `id`; em conflito, não sobrescrever — re-read e emitir nova revisão ou evento `blocked/failed` por conflito de contrato.

## 5. Snapshot/ref e evidência

### Validade de snapshot/ref

Refs (`e*` browse, `@e*` kimi) são válidas apenas para:
- mesmo `transport_handle`;
- snapshot atual.

Invalidar sempre em: navegação, reload, mutação DOM relevante, stale-ref error, retomada após handoff, troca de `transport_handle`/alvo.  
Após invalidação: novo snapshot antes de agir. Timeout por tempo é **hipótese** (não regra MVP); se usado, declarar `snapshot_ttl_ms`.
- `read_page` não usa refs — usa cursor (`nextCursor`); cursores são específicos do documento e invalidam em navegação/reload.
- macOS: `Mod+A/C/V` são interceptados pelo SO em inputs nativos; usar `evaluate` para seleção/limpeza.

### Vínculo de evidência

Cada evidência deve incluir `path, kind, captured_at, transport_handle, target_fingerprint`.  
Não promover evidência entre revisões quando `transport_handle` ou `target_fingerprint` mudar. MVP: bloquear promoção (`evidence_stale=true` ou não reutilizar).

## 6. Schema MVP (JSON Schema)

> Canonical: `schemas/ext-registry-event.v1.schema.json`. O bloco abaixo é cópia alinhada para leitura; campos de compatibilidade legada podem existir no schema canônico/validador.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ExternalConsultationRegistryEventV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version","event_id","id","topic","revision","event_ts","updated_at","actor",
    "from_status","to_status","status","reason","event_kind","transport","transport_handle",
    "target","sanitization","evidence_paths","notes","risk_notes"
  ],
  "properties": {
    "schema_version": { "const": "ext-registry.v1" },
    "event_id": { "type": "string", "minLength": 8 },
    "id": { "type": "string", "pattern": "^EXT-[0-9]{8}-[a-z0-9-]+-[0-9]{4}$" },
    "topic": { "type": "string", "minLength": 1 },
    "objective": { "type": ["string", "null"] },
    "revision": { "type": "integer", "minimum": 1 },
    "event_ts": { "type": "string", "format": "date-time" },
    "updated_at": { "type": "string", "format": "date-time" },
    "actor": { "enum": ["agent", "human", "system"] },
    "from_status": { "enum": ["prepared", "awaiting_human_gate", "captured", "partial", "blocked", "failed", null] },
    "to_status": { "enum": ["prepared", "awaiting_human_gate", "captured", "partial", "blocked", "failed"] },
    "status": { "enum": ["prepared", "awaiting_human_gate", "captured", "partial", "blocked", "failed"] },
    "reason": { "type": "string", "minLength": 1 },
    "event_kind": { "enum": ["state_transition", "evidence_added", "note_added"] },
    "transport": { "enum": ["browse", "kimi-webbridge", null] },
    "transport_handle": { "type": ["string", "null"], "minLength": 3 },
    "target": {
      "type": "object",
      "additionalProperties": false,
      "required": ["url", "fingerprint"],
      "properties": {
        "url": { "type": "string", "minLength": 8 },
        "title": { "type": ["string", "null"] },
        "fingerprint": { "type": "string", "minLength": 16 }
      }
    },
    "preflight_snapshot": { "type": ["object", "null"] },
    "sanitization": {
      "type": "object",
      "additionalProperties": false,
      "required": ["status", "sha256", "matches_count"],
      "properties": {
        "status": { "enum": ["PASS", "FAIL"] },
        "sha256": { "type": "string", "pattern": "^[a-f0-9]{64}$" },
        "matches_count": { "type": "integer", "minimum": 0 }
      }
    },
    "evidence_paths": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["path", "kind", "captured_at", "transport_handle", "target_fingerprint"],
        "properties": {
          "path": { "type": "string", "minLength": 1 },
          "kind": { "type": "string", "minLength": 1 },
          "sha256": { "type": ["string", "null"] },
          "captured_at": { "type": "string", "format": "date-time" },
          "transport_handle": { "type": "string", "minLength": 3 },
          "target_fingerprint": { "type": "string", "minLength": 16 }
        }
      }
    },
    "risk_notes": { "type": "array", "items": { "type": "string" } },
    "notes": { "type": "string" },
    "webbridge_session": { "type": ["string", "null"] },
    "transport_state": { "type": ["string", "null"] },
    "truncation_signals": { "type": "array", "items": { "type": "string" } },
    "snapshot_revalidated": { "type": ["boolean", "null"] },
    "snapshot_event_ref": { "type": ["string", "null"] }
  }
}
```

## 7. Compatibilidade com legado

- Manter `webbridge_session` para leitores antigos.
- Ausência de `transport` em registros antigos => interpretar como `kimi-webbridge` (somente leitura/compat).
- Novos writers devem emitir `schema_version=ext-registry.v1`.
- Campos novos são aditivos; não remover campos legados consumidos.

## 8. Smoke mínimo (antes de promover regras avançadas)

1. **Smoke 1 — Browse:** preflight, abrir alvo inofensivo, snapshot, fill inocuo, evidência, fechar, registry append.
2. **Smoke 2 — Kimi fallback:** mesmo fluxo com browse indisponível/simulado.
3. **Smoke 3 — Consulta externa:** sanitização + Gate 1 + envio + verificação de estado + captura/parcial + Gate 2 se truncado + registry.
4. **Smoke 4 — Concorrência (contrato):** simular duas revisões candidatas para mesmo `id`; validar dedupe `event_id` e monotonicidade `(id,revision)`.

Somente após smokes: promover heurísticas de polling longo, `screenshot_diff/recording` obrigatório, e campos v2.

## 9. Pendências conhecidas (hipóteses)

- `I1`: `handoff` do browse cobre “confirmar envio” em chats web sem efeito colateral.
- `I2`: ambiguidade de `isTrusted`/click sintético varia por alvo; verificar por mudança de estado antes de classificar bloqueio.
- `P1`: polling longo de **conteúdo** via `execute`+browse pode ser frágil; medir antes de regra rígida (>60s => Kimi permanece hipótese). **Exceção/norma de preflight:** poll read-only de status Kimi (`GET /status`, 2-3s por até 30s, bound fixo) é permitido e obrigatório quando `running:true && extension_connected:false` para absorver reconexão WebSocket assíncrona; não é polling longo de conteúdo.

## 10. Próximos passos de implementação

1. Validar este schema com smoke 4 (concorrência) e smoke 1-3.
2. Atualizar [external-agent-consultation/SKILL.md](../SKILL.md) e [consultar-agente-externo.md](../workflows/consultar-agente-externo.md) para transporte dual.
3. Ajustar [kimi-webbridge/SKILL.md](../../kimi-webbridge/SKILL.md) como fallback explícito.
4. Adicionar validador simples (script) para o JSONL v1.
5. **P2 (resolvido):** completude de captura usa `complete`/`nextCursor` do `read_page` (kimi), não heurística de tamanho de texto; browse usa estabilidade de texto/turno em 2 leituras + heurística semântica.