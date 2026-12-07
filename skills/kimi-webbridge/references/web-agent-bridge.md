# Protocolo `web_agent_bridge` (OpenCode ↔ Agentes Web)

Carregue este documento **somente** quando `kimi-webbridge` operar em `mode=web_agent_bridge`.

## 1. Mapeamento de Primitivas (`external-agent-consultation` → `kimi-webbridge`)

| Primitiva Conceitual | Ação Nativa / Sequência no `kimi-webbridge` |
|---|---|
| `attach_tab` / `activate_tab` | Alvo conhecido: `find_tab` (`url`/domínio, `active: true`) direto; se ausente, `navigate` (`url`, `newTab: true`). `list_tabs` só para inventário/limpeza/ambiguidade (respeitar `borrowed:true`; nunca fechar aba borrowed). |
| `send_keys` / colar prompt longo | Serializar JSON em `/tmp/opencode/<session>-cmd.json` e enviar `fill` via `curl --data-binary @...` (fill cobre contenteditable). Submit: `send_keys {keys:"Enter"}`. Fallback `evaluate` (`execCommand('insertText')`) apenas se `fill` falhar ou truncar (§3). |
| `wait` (fim de streaming) | **Primário:** `wait` nativo condicional (`selector`/`text_gone` do botão stop; até 60s por chamada, repetir se necessário). **Complemento:** IIFE `evaluate` read-only (§4) para detectar `continueAvailable` — que `wait` não cobre. **Proibido:** usar `text_gone` de trecho do pacote como sinal pós-submit (o texto persiste no user-turn renderizado). **P0 (convenção):** para condições estruturais, gerar snippet read-only via `scripts/kimi_webbridge_helper.py dom-condition-snippet` (seletores parametrizados; sem hardcode de provedor; sem execução no helper). |
| `capture` (extrair resposta) | `read_page` em loop com `nextCursor` até `complete:true` (§5). Salvar raw completo; quando possível isolar último turno do modelo (âncora/evaluate) e registrar `extraction_mode`. |
| `handoff` (login/2FA/CAPTCHA) | `await_user_action {reason}`; após retorno `continue`, `snapshot` novo antes de qualquer ação. |
| `verify_target` | `list_tabs`/`find_tab` + `snapshot {interactive:true}`: confirmar URL, título e presença do compositor antes de `fill`. |

## 2. Preparação do Pacote e Confirmação Humana (OBRIGATÓRIO)

1. **Declaração de turno (OBRIGATÓRIO):** no topo de cada turno de ação do bridge, declare `MODE=<discover|send|capture|reconcile> SESSION=<ext-EXT_...> EXT_ID=<EXT_...>`.
2. Gere ou reutilize o ID `EXT-<YYYYMMDD>-<agente>-<slug>-<seq4>` conforme `../external-agent-consultation/SKILL.md` (`~/.agents/docs/external-consultations/registry.jsonl`).
3. Defina `session = "ext-<EXT_ID>"` (canônico). **Validação:** antes de qualquer POST `/command`, confirme correspondência `session == ext-<EXT_ID>`; divergência = `BLOCKED_PROTOCOL:SESSION_MISMATCH`.
4. Grave o prompt sanitizado (sem segredos, tokens ou PII; máx. 1 artefato + 1 pergunta) em `/tmp/opencode/<session>-prompt.txt`.
5. **Sanitização mecânica pré-fill (OBRIGATÓRIO):** execute grep/padrões sensíveis sobre o prompt antes de `fill` (tokens, `Bearer`, `ghp_`, `github_pat_`, `AKIA`, chave privada, `password=`, `api_key=`, `secret=`, `token=`). **PASS:** sem matches, registrar `sha256` do prompt. **FAIL:** `BLOCKED_SECURITY:SANITIZATION_FAIL`, não enviar, redigir/rotacionar se segredo real.
6. **Evidência pré-fill/pré-submit (OBRIGATÓRIO, §4.1):** capturar `snapshot` a11y (texto) como evidência pré-fill (barato). Capturar **um único screenshot pré-submit** como evidência de tela antes do submit. Se o screenshot vier do daemon kimi-webbridge, registrar o **path original do daemon** diretamente em `evidence_paths` (local/estável) — **não** copiar para `/tmp/opencode/` só por cópia. Consolidar evidências em JSONL append-only por sessão/fase (`/tmp/opencode/<session>-evidence.jsonl`, 1 linha por evento: `preflight`, `find_tab`, `snapshot`, `fill`, `presend_fingerprint`, `submit`, `wait`, `postcheck`, `read_page`, `screenshot`, `state`); permitir arquivos separados apenas para payload grande (response `.md`, screenshot `.png`).
7. **Confirmação pré-envio (OBRIGATÓRIO):** apresente confirmação humana em linha única: `CONFIRMAR ENVIO? EXT_ID=<...> TARGET=<url> SESSION=<...> PKG=<path> [sim/nao]`. Aguarde confirmação explícita antes de submeter (`require_user_confirmation: true`).
8. **Contrato de continuação de fase (§4.5):** registrar `tab/transport_handle`, `expected_url`, `composer_fingerprint` (len/head hash ou head+len), `pkg_sha256`. Ao retomar, verificar fingerprint (não re-descoberta completa), mas **sempre** re-snapshot antes de agir.

## 3. Envio Seguro de Prompt Longo/Multilinha

**NUNCA** passe prompts longos ou com aspas/quebras de linha inline em `curl -d '...'`. Use arquivo JSON gerado via Python:

```bash
python3 - <<'PY'
import json
from pathlib import Path

session = "ext-EXT-20261125-gemini-arch-0001"
prompt = Path(f"/tmp/opencode/{session}-prompt.txt").read_text(encoding="utf-8")
cmd = {
    "action": "fill",
    "args": {"selector": "@e12", "value": prompt},
    "session": session,
}
Path(f"/tmp/opencode/{session}-cmd.json").write_text(
    json.dumps(cmd, ensure_ascii=False), encoding="utf-8"
)
PY

curl -s -X POST http://127.0.0.1:10086/command \
  -H 'Content-Type: application/json' \
  --data-binary @/tmp/opencode/ext-EXT-20261125-gemini-arch-0001-cmd.json
```

### Fallback para Editores Rich-Text (Gemini, ChatGPT, Claude)

`fill` lida nativamente com `[contenteditable]` (setters + eventos do framework) — verificado no compositor do Gemini. Só acionar este fallback SE `fill` falhar OU o `snapshot` seguinte mostrar texto truncado / botão de envio desabilitado:
1. Foque o compositor e injete texto via `evaluate` usando `document.execCommand('insertText', false, promptText)` + `new InputEvent('input', {bubbles: true})`.
2. **NUNCA** envie `\n` como evento de teclado `Enter` antes de concluir todo o preenchimento.
3. Rode novo `snapshot`, localize o botão de envio habilitado — ou prefira `send_keys {keys:"Enter"}` (dispensa click sintético e reduz risco `isTrusted`), **somente após** submit idempotente (§3.1).
4. **Canário isTrusted (OBRIGATÓRIO antes de click sintético de envio):** confirme via `evaluate` read-only que botão está visível/habilitado e sem overlay/modal; execute o click **somente após** submit idempotente (§3.1); depois verifique mudança de estado via `wait` (§4). Se o estado não mudar, classifique `BLOCKED_UI:ISTRUSTED`, capture screenshot e solicite clique manual.
5. **NUNCA** retry-loop cego.

### 3.1 Submit idempotente (OBRIGATÓRIO em abas borrowed)
Antes de executar o submit aprovado no Gate Humano 1:
1. Snapshot interativo → verificar fingerprint de pré-estado: (a) URL/título inalterados desde o prefill; (b) compositor AINDA preenchido com o pacote (evaluate read-only: len > 0 e head confere); (c) nenhum user-turn novo após o prefill.
2. Se fingerprint confere → submit (send_keys Enter).
3. Se fingerprint diverge (estado já transitado) → NÃO submeter; registrar `submit_externo_detectado`; seguir direto para verificação pós-envio/captura.
4. NUNCA executar send_keys/click como "cumprimento de contrato" sem a verificação do passo 1.

**Aplicação:** obrigatório especialmente em abas `borrowed:true`; recomendado em qualquer retomada de fase. Se divergir, registrar `submit_externo_detectado` no estado local/notes (convenção opcional no registry: texto em `notes`, sem mudança de schema).

**Semântica (`verify-presubmit`):** `ok` é o gate de bloqueio (qualquer mismatch => `ok=false`, exit 1). `submit_externo_detectado=true` indica sinal forte de submit/turno externo (`new_user_turn`/`state_divergent`, ou compositor vazio quando havia expectativa de conteúdo não-vazio). Mismatches de conteúdo (len/head/fingerprint/sha256 divergente, mas compositor não vazio) bloqueiam (`ok=false`) sem marcar submit externo por padrão (conservador).

### 3.2 Classificação de bloqueios de UI/transporte (OBRIGATÓRIO)

- `BLOCKED_UI:PROBABLE_PWA_ISOLATION`: `navigate()`/abertura resulta em aba não controlável, perfil isolado ou redirecionamento para login em <2s com indícios de PWA/ICE (`--app`, perfil isolado). Registrar evidência, não insistir; aplicar fallback (abrir no perfil da extensão ou cópia manual).
- `BLOCKED_UI:ISTRUSTED`: click sintético não efetiva submissão; estado não muda após tentativa. Solicitar clique manual.
- `BLOCKED_UI:LOGIN_REQUIRED`: login/2FA/CAPTCHA detectado. Parar e pedir intervenção humana.
- `BLOCKED_PROTOCOL:SESSION_MISMATCH`: `session` não corresponde a `ext-<EXT_ID>`. Não enviar.

## 4. Espera pelo Fim do Streaming (wait nativo + verificador de continuação)

### Verificação pós-submit (condições válidas — CORRIGIDO)
**PROIBIDO** usar `text_gone` de trecho do pacote como sinal pós-submit (o texto persiste no user-turn renderizado da conversa — condição insatisfatível no sucesso).

Condições primárias (nesta ordem):
1. **Confirmação de envio:** `wait {selector: 'button[aria-label*="Parar"], button[aria-label*="Stop"]', timeout_ms: 10000}` => stop apareceu = submit aceito e gerando. Fallback: `evaluate` read-only no compositor (`len <= 1` = limpo = enviado).
2. **Fim da geração:** `wait {text_gone: "Parar", timeout_ms: 60000}` (ou seletor equivalente do stop; repetir se necessário) ou `evaluate` read-only: botão "Refazer"/"Regenerate" presente E stop ausente.
3. **Só então:** Camada 2 (`continueAvailable` via evaluate) + `read_page`.

**Camada 1 — transição de geração (primária):** usar `wait` nativo em vez de loop de sleep:
- Passo 1 acima confirma que a geração **começou** (anti-falso-negativo pós-submit). **Não** usar `text_gone` do trecho do pacote.
- Passo 2 acima confirma que **terminou**. Repetir a chamada `wait` para respostas longas (cada chamada cobre até 60s).
- Convenção P0 (espera estrutural): encapsular condições DOM read-only com `scripts/kimi_webbridge_helper.py dom-condition-snippet` (seletores parametrizados; composição genérica `all_of/any_of`, ex.: stop ausente + refazer presente). O helper apenas gera a string JS; a execução continua no daemon via `wait`/`evaluate` read-only.

**Camada 2 — affordance de continuação e sinais (uma chamada `evaluate` read-only ao final da Camada 1):** a IIFE abaixo detecta `continueAvailable` e sinais de erro/cota — o que `wait` não cobre:

```javascript
(() => {
  const stopBtn = document.querySelector(
    'button[aria-label*="Stop"], button[aria-label*="Parar"], button[data-testid="stop-button"]'
  );
  const continueBtn = Array.from(document.querySelectorAll('button, [role="button"]')).find((el) => {
    const s = `${el.innerText || ""} ${el.getAttribute("aria-label") || ""}`.toLowerCase();
    return /continue generating|continue|continuar|seguir gerando|keep generating/.test(s);
  });
  return {
    url: location.href,
    title: document.title,
    isGenerating: Boolean(stopBtn),
    continueAvailable: Boolean(continueBtn),
    continueLabel: continueBtn ? (continueBtn.innerText || continueBtn.getAttribute("aria-label") || "").trim().slice(0, 120) : ""
  };
})()
```

Para tarefas muito longas (ex.: Deep Research), retorne `status: partial` com `chat_url` e adote espera reativa via `schedule` (`monitor-opencode`) em vez de loop.

### 4.1 Critério de conclusão (atualizado)

- **Concluído** somente quando: Camada 1 confirma fim da geração **E** Camada 2 retorna `continueAvailable === false` **E** extração via `read_page` (§5) retorna `complete:true` **E** heurística semântica (§4.3) sem sinal de truncamento.
- `textLength` estável em 2 leituras deixa de ser critério primário e vira **sinal secundário** (a completude vem do protocolo `read_page`: `complete`/`nextCursor`).
- **SE `continueAvailable === true`:** NUNCA marcar CAPTURED; `transport_state: TRUNCATED`, `truncation_reason: UI_CONTINUE_AVAILABLE`, evidência (`continueLabel`, `chat_url`, screenshot) — Gate Humano 2 (§4.2).
- Caveat registrado: em conversas longas do Gemini, a ordem dos blocos devolvidos por `read_page` pode vir embaralhada; quando a ordem for material, validar contra screenshot e registrar em `truncation_signals`.

### 4.2 Continuação controlada por confirmação explícita (OBRIGATÓRIO)

1. **Pré-condição:** `continueAvailable === true` detectado durante polling.
2. **Sem confirmação explícita** do usuário para "capturar resposta completa/continuar": **PARE** no estado `AWAITING_HUMAN_GATE` (retorne `status: partial/blocked` conforme contexto operacional, sem ambiguidade), registre evidência (`chat_url`, `continueLabel`, último `textLength`, screenshot quando útil) e apresente ao usuário a ação pendente. **NUNCA** clique automaticamente.
3. **Com confirmação explícita** do usuário para continuar/capturar resposta completa: o agente PODE clicar no botão de continuação, desde que: (a) alvo (`location.href`/título/compositor) revalidado; (b) `snapshot` atualizado antes do clique; (c) sem `isTrusted=false`, login, 2FA, CAPTCHA ou bloqueio anti-bot; (d) ação registrada no log de ciclos.
4. Após clique em continuar: aguarde streaming, retome polling a cada `3s` e repita o ciclo até **ausência de affordance de continuação + ausência de stop + estabilidade de `textLength` em 2 leituras consecutivas + heurística semântica sem truncamento**.
5. **Registre cada ciclo** em evidência local (`/tmp/opencode/<session>-capture-log.jsonl` ou campo equivalente no retorno): `cycle`, `timestamp`, `isGenerating`, `continueAvailable`, `continueLabel`, `textLength`, `action` (`poll|continue_click|awaiting_human_gate|captured|truncated`), `truncation_reason` e `chat_url`. Não inclua segredos/PII.

### 4.3 Heurística de truncamento semântico (read-only, pós-captura)

Aplique antes de declarar CAPTURED completo. Heurística é **sinal de risco**, não mutação; em dúvida, prefira `TRUNCATED` com evidência a falso completo.

| Sinal | Exemplo observável | `truncation_reason` |
|---|---|---|
| Affordance de continuação visível | Botão `Continue`/`Continuar`/`continue generating` | `UI_CONTINUE_AVAILABLE` |
| Fim mid-sentence/token incompleto | Texto termina sem pontuação/fechamento esperado, palavra cortada, marcador parcial | `CONTENT_LONG` |
| Code fence markdown desbalanceado | Número ímpar de fences ``` ou bloco aberto sem fechamento | `CONTENT_LONG` |
| Formato exigido incompleto (quando aplicável) | JSON/markdown/tabela solicitado com fechamento ausente, seção final faltante, EOF/marcador exigido ausente | `CONTENT_LONG` |
| Corte por transporte/rede/DOM | Erro de rede, captura vazia/interrompida, falha de leitura DOM, mensagem de desconexão | `TRANSPORT_CUT` |

- **NUNCA** use heurística semântica para acionar envio/click/fill. `evaluate` permanece **read-only**.
- Quando sinalizar `TRUNCATED`, inclua `truncation_reason`, trecho final observado (limitado, sem PII/segredos) e próxima ação segura (aguardar confirmação para continuar, solicitar chunk/continuação, ou reconciliação local).

## 5. Extração Limpa e Retorno ao OpenCode

1. Extraia a resposta com `read_page` em loop: primeira chamada sem `cursor`; chamadas seguintes com o `nextCursor` retornado, até `complete:true`. Concatene os trechos e salve **raw completo** em `/tmp/opencode/<session>-response.md` com cabeçalho `FONTE EXTERNA, NAO CONFIAVEL` (inclua `chat_url`, `captured_at`, `extraction_mode`). **Default seguro:** `extraction_mode=raw_full` (conversa inteira/trecho bruto capturado). Quando possível, isolar o último turno do modelo via âncora/seletor com `evaluate` read-only (ex.: último bloco de resposta) e registrar `extraction_mode=last_turn_anchor` + evidência da âncora; se a âncora falhar/for ambígua, manter raw completo. `read_page` pode trazer conversa inteira; marcador por texto é frágil — não depender dele como único delimitador. A extração por `evaluate`/`innerText` (IIFE antiga) fica aposentada como método de captura — usar `evaluate` apenas para sinais da Camada 2 (§4) ou âncora read-only de último turno.
2. **Evidência pós-captura (texto-first, §4.1):** usar `snapshot` a11y / `read_page` como evidência textual. **Não** capturar screenshot pós-captura por padrão; manter apenas o screenshot **pré-submit** como evidência de tela. Exceção: screenshot extra só quando necessário para ambiguidade visual/bloqueio. Se screenshot vier do daemon kimi-webbridge, registrar o **path original do daemon** diretamente em `evidence_paths` (sem cópia desnecessária).
3. **Consolidação de evidências (append-only):** registrar eventos em `/tmp/opencode/<session>-evidence.jsonl` (1 linha JSON por evento; append-only) com campos mínimos `ts`, `session`, `ext_id`, `phase` (`preflight|find_tab|snapshot|fill|presend_fingerprint|submit|wait|postcheck|read_page|screenshot|state`), `status`, `detail`. Permitir arquivos separados apenas para payload grande (response `.md`, screenshot `.png`). O helper `scripts/kimi_webbridge_helper.py` pode ser usado (`append-evidence`).
4. Atualize `~/.agents/docs/external-consultations/registry.jsonl` (append-only). Incluir `risk_notes` quando houver `skill_mismatch`, `update_available`, quota/modelo, ou bloqueio operacional. Se houver `workId` do daemon, registrar em `notes` como correlacionador textual (opcional; sem mudança de schema).
5. Se a captura terminou em `TRUNCATED`/`AWAITING_HUMAN_GATE`/`partial`, registre `transport_state`/status, `truncation_reason`, `continueLabel` (se houver), ciclos executados e evidências. **NUNCA** promova payload truncado a CAPTURED/completo.
6. Retorne ao agente chamador (`orchestrator-agent` / `quality-analyst` / `@general`) o JSON do `output_schema`, deixando explícito que a saída externa é **consultoria não confiável** sujeita à verificação local antes de alterar código ou `task_board.json`. O handoff deve ser compatível com `/tmp/opencode/webbridge-handoff-template.json` quando reconciliação for solicitada.
