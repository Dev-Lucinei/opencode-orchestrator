---
name: consultar-agente-externo
type: workflow
description: >
  Executa consulta a agente externo (Gemini/DeepSeek/outro) de forma determinística
  com transporte dual: OpenCode browse primário, kimi-webbridge fallback. Classifica
  ambiente uma vez, aplica gates de segurança, captura evidência rastreável e atualiza
  registry EXT v1. Use quando precisar despachar pacote factual para agente web externo.
tools:
  - opencode-browse (tools.browse.* via execute, primário)
  - kimi-webbridge (http://127.0.0.1:10086/command, fallback)
  - filesystem (/tmp/opencode/, ~/.agents/docs/external-consultations/registry.jsonl)
---

# Consultar Agente Externo (determinístico, transporte dual)

## Objetivo
Obter resposta `captured` (ou estado honesto `partial/blocked/awaiting_human_gate`) com evidência auditável e registry atualizado, usando **browse primário / kimi-webbridge fallback**, sem retry cego.

## Pré-condições
- [ ] Pacote factual preparado (1 artefato + 1 pergunta), sem segredos/PII.
- [ ] `~/.agents/docs/external-consultations/registry.jsonl` acessível (criar se ausente).
- [ ] Confirmação explícita do usuário será obtida antes de qualquer submit.

## Estado mínimo
```yaml
ext_id: null
session: ext-<ext_id>
agent: gemini|deepseek|other
transport: null            # browse|kimi-webbridge
transport_handle: null     # tab:<id>|session:ext-<EXT_ID>
preflight_snapshot: null
ambiente_classe: null      # A_pronto|B_sem_aba|C_auth_ou_handoff|D_bloqueado
reclassificado: false
sanitization: null         # PASS|FAIL
status: prepared
transport_state: null      # CAPTURED|TRUNCATED|PARTIAL|BLOCKED|AWAITING_HUMAN_GATE
truncation_signals: []
evidence_paths: []
```

## Passo 0 — Resolver ID/sessão/registry
- Localizar por `id/topic` em registry; mesmo assunto => reutilizar `EXT_ID`.
- Novo assunto => `EXT-<YYYYMMDD>-<agente>-<slug>-<seq4>`, `session=ext-<EXT_ID>`.
- Append evento `prepared` (schema v1) com `event_id`, `revision`, `target`, `sanitization` pendente/placeholder não enviado.

## Passo 1 — Preflight de transporte (determinístico)
1. **Browse:** `tools.browse.status()`/`browse status --json`.
   - Se `connected==true` => `transport=browse`.
2. **Kimi fallback:** `GET /status`.
   - Se `Connection refused` => `kimi-webbridge start` **1x**, retestar **1x**.
   - Se `running && extension_connected` => `transport=kimi-webbridge`.
3. Se nenhum => `blocked` com `nextStep` acionável; registrar e encerrar.

**Regra:** sem restart/stop/uninstall em loop; sem terceira variação.

## Passo 2 — Classificar ambiente (1 observação)
Obter evidência read-only (tabs/list_tabs + URL/título/snapshot).

| Sinal | Classe | Caminho |
|---|---|---|
| Aba/chat alvo pronto e autenticado | `A_pronto` | anexar/usar aba |
| Domínio conhecido, sem aba no contexto | `B_sem_aba` | abrir nova aba |
| Login/2FA/CAPTCHA/perfil isolado/ambiguidade | `C_auth_ou_handoff` | gate humano/handoff; não bypass |
| Daemon/extensão indisponível ou alvo inválido | `D_bloqueado` | blocked |

`reclassificado` máx. 1x. Falha após reclassificação => `blocked`.

## Passo 3 — Anexar/abrir e verificar alvo
- **Browse:** `navigate`/`tabs`; guardar `tab`.
- **Kimi:** `find_tab` por URL/chat salvo; fallback `navigate newTab` no contexto conectado.
- **OBRIGATÓRIO:** verificar `location.href`, título e presença de compositor antes de fill. Alvo incerto => parar.

## Passo 4 — Sanitização mecânica
- Grep padrões sensíveis + SHA256 no pacote/prompt.
- `PASS` => registrar; `FAIL` => `BLOCKED_SECURITY:SANITIZATION_FAIL`, não enviar.

## Passo 5 — Evidência pré-fill + Gate Humano 1
- Capturar screenshot/pre-fill evidence (path em `/tmp/opencode/<session>-*`).
- Solicitar confirmação explícita: `CONFIRMAR ENVIO? EXT_ID=<...> TARGET=<url> SESSION=<...> PKG=<path> [sim/nao]`.
- Sem `sim` explícito: não enviar.

## Passo 6 — Envio robusto + verificação de estado
- **Browse:** `fill`/`type`/`press`/`click`; preferir seletor/ref estável do snapshot atual.
- **Kimi:** `fill` via `/tmp/opencode/<session>-cmd.json` + `--data-binary`; fallback único `evaluate`+`insertText` se necessário.
- **Pós-envio:** poll bounded (1-2s, janela curta) por sinal de estado: user turn incrementou, composer limpo, stop/isGenerating apareceu, resposta iniciou, URL mudou.
- Sem mudança após bound: não retry cego; classificar bloqueio ambíguo e acionar gate humano.

## Passo 7 — Captura/polling
- Polling read-only (3s, máx 120s por janela) por: `isGenerating/stop`, `continueAvailable`, `textLen` estável 2 leituras, heurística semântica.
- `continueAvailable` => **Gate Humano 2** antes de continuar.
- Concluído => `captured`. Timeout/incompleto => `partial` com `truncation_signals`.

## Passo 8 — Evidência e registry
- Salvar resposta em `/tmp/opencode/<session>-response.md` com cabeçalho `FONTE EXTERNA, NAO CONFIAVEL`.
- Capturar screenshot pós-captura/bloqueio quando útil.
- Gerar evento `ext-registry.v1` e append via wrapper (validação strict + anti-duplicidade):
  - `python3 ~/.opencode/scripts/append-ext-registry-v1.py --event /tmp/opencode/<session>-event.json [--dry-run]`
- Campos: `status`, `from_status/to_status/reason`, `transport`, `transport_handle`, `target`, `preflight_snapshot`, `sanitization`, `evidence_paths`, `risk_notes`, `transport_state`, `truncation_signals`.

## Passo 9 — Encerramento e reconciliação
- Fechar abas/sessões próprias.
- Retornar resumo ao chamador rotulado como **consultoria externa não confiável**.
- Reconciliação local é obrigatória antes de qualquer decisão/mutação.

## Critério de sucesso
`captured` ou estado honesto (`partial/blocked/awaiting_human_gate`) com evidência, registry atualizado e nenhum gate de segurança violado.

## Notas
- **Regra de ouro:** máx. 1 tentativa + 1 fallback explícito por decisão; depois `blocked`/gate humano.
- **Refs:** `e*` (browse) e `@e*` (kimi) são efêmeros; re-snapshot após mutação/navegação/handoff.
- **Perguntas ao usuário:** usar ferramenta `question` do OpenCode para confirmações/gates.