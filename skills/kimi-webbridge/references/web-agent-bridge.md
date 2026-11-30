# Protocolo `web_agent_bridge` (OpenCode ↔ Agentes Web)

Carregue este documento **somente** quando `kimi-webbridge` operar em `mode=web_agent_bridge`.

## 1. Mapeamento de Primitivas (`external-agent-consultation` → `kimi-webbridge`)

A skill `external-agent-consultation` utiliza nomes conceituais de ação. Traduza-os exatamente para as 14 ações nativas do daemon:

| Primitiva Conceitual | Ação Nativa / Sequência no `kimi-webbridge` |
|---|---|
| `attach_tab` / `activate_tab` | `find_tab` (`url`, `active: true`); se não encontrada, `navigate` (`url`, `newTab: true`, `group_title: "OpenCode-Bridge"`). |
| `send_keys` / colar prompt longo | Serializar JSON em `/tmp/opencode/<session>-cmd.json` e enviar `fill` via `curl --data-binary @...`; usar fallback `evaluate` (`execCommand('insertText')`) em rich-text. |
| `wait` (fim de streaming) | Loop de polling via `evaluate` a cada `3s` (máx. `40` ciclos = `120s`) verificando botão Stop + estabilidade de texto. |

## 2. Preparação do Pacote e Confirmação Humana (OBRIGATÓRIO)

1. **Declaração de turno (OBRIGATÓRIO):** no topo de cada turno de ação do bridge, declare `MODE=<discover|send|capture|reconcile> SESSION=<ext-EXT_...> EXT_ID=<EXT_...>`.
2. Gere ou reutilize o ID `EXT-<YYYYMMDD>-<agente>-<slug>-<seq4>` conforme `../external-agent-consultation/SKILL.md` (`~/.agents/docs/external-consultations/registry.jsonl`).
3. Defina `session = "ext-<EXT_ID>"` (canônico). **Validação:** antes de qualquer POST `/command`, confirme correspondência `session == ext-<EXT_ID>`; divergência = `BLOCKED_PROTOCOL:SESSION_MISMATCH`.
4. Grave o prompt sanitizado (sem segredos, tokens ou PII; máx. 1 artefato + 1 pergunta) em `/tmp/opencode/<session>-prompt.txt`.
5. **Sanitização mecânica pré-fill (OBRIGATÓRIO):** execute grep/padrões sensíveis sobre o prompt antes de `fill` (tokens, `Bearer`, `ghp_`, `github_pat_`, `AKIA`, chave privada, `password=`, `api_key=`, `secret=`, `token=`). **PASS:** sem matches, registrar `sha256` do prompt. **FAIL:** `BLOCKED_SECURITY:SANITIZATION_FAIL`, não enviar, redigir/rotacionar se segredo real.
6. **Evidência pré-fill (OBRIGATÓRIO):** após alvo verificado e antes de `fill`, capture screenshot em `/tmp/opencode/<session>-pre-fill.png` (ou equivalente rastreável).
7. **Confirmação pré-envio (OBRIGATÓRIO):** apresente confirmação humana em linha única: `CONFIRMAR ENVIO? EXT_ID=<...> TARGET=<url> SESSION=<...> PKG=<path> [sim/nao]`. Aguarde confirmação explícita antes de submeter (`require_user_confirmation: true`).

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

SE `fill` falhar OU o `snapshot` seguinte mostrar texto truncado / botão de envio desabilitado:
1. Foque o compositor (`[contenteditable="true"]` ou `textarea`) e injete texto via `evaluate` usando `document.execCommand('insertText', false, promptText)` + `new InputEvent('input', {bubbles: true})`.
2. **NUNCA** envie `\n` como evento de teclado `Enter` antes de concluir todo o preenchimento.
3. Rode novo `snapshot`, localize o botão de envio habilitado (`Send` / `Enviar` / `aria-label*="Send"`).
4. **Canário isTrusted (OBRIGATÓRIO antes de click sintético de envio):** confirme via `evaluate` read-only que botão está visível/habilitado e que não há overlay/modal bloqueante; execute o click; depois verifique mudança de estado (composer limpo, user turn criado, stop/generating ou `location.href`/DOM mudou). Se o estado não mudar e houver suspeita de `isTrusted=false`, classifique `BLOCKED_UI:ISTRUSTED`, capture screenshot e solicite clique manual do usuário.
5. Se houver rejeição `isTrusted=false`, pare e solicite clique manual do usuário. **NUNCA** retry-loop cego.

### 3.1 Classificação de bloqueios de UI/transporte (OBRIGATÓRIO)

- `BLOCKED_UI:PROBABLE_PWA_ISOLATION`: `navigate()`/abertura resulta em aba não controlável, perfil isolado ou redirecionamento para login em <2s com indícios de PWA/ICE (`--app`, perfil isolado). Registrar evidência, não insistir; aplicar fallback (abrir no perfil da extensão ou cópia manual).
- `BLOCKED_UI:ISTRUSTED`: click sintético não efetiva submissão; estado não muda após tentativa. Solicitar clique manual.
- `BLOCKED_UI:LOGIN_REQUIRED`: login/2FA/CAPTCHA detectado. Parar e pedir intervenção humana.
- `BLOCKED_PROTOCOL:SESSION_MISMATCH`: `session` não corresponde a `ext-<EXT_ID>`. Não enviar.

## 4. Espera Determinística pelo Fim do Streaming

Execute polling via `evaluate` (read-only) a cada `3s` (máximo `40` ciclos = `120s` por janela). A cada ciclo, capture também affordances de continuação e sinais de truncamento. Para tarefas muito longas (ex.: Deep Research), retorne `status: partial` com `chat_url` e adote espera reativa via `schedule` (`monitor-opencode`) em vez de loop infinito.

Exemplo de IIFE de verificação em uma única chamada `evaluate`:

```javascript
(() => {
  const stopBtn = document.querySelector(
    'button[aria-label*="Stop"], button[aria-label*="Parar"], button[data-testid="stop-button"]'
  );
  const continueBtn = Array.from(document.querySelectorAll('button, [role="button"]')).find((el) => {
    const s = `${el.innerText || ""} ${el.getAttribute("aria-label") || ""}`.toLowerCase();
    return /continue generating|continue|continuar|seguir gerando|keep generating/.test(s);
  });
  const turns = document.querySelectorAll(
    '[data-message-author-role="assistant"], message-content, .model-response-text, article'
  );
  const last = turns.length ? turns[turns.length - 1] : null;
  const text = last ? (last.innerText || "").trim() : "";
  return {
    url: location.href,
    title: document.title,
    isGenerating: Boolean(stopBtn),
    continueAvailable: Boolean(continueBtn),
    continueLabel: continueBtn ? (continueBtn.innerText || continueBtn.getAttribute("aria-label") || "").trim().slice(0, 120) : "",
    textLength: text.length,
    text: text
  };
})()
```

### 4.1 Critério de conclusão (binário + guardas de truncamento)

- **Concluído** somente quando `isGenerating === false` **E** `continueAvailable === false` **E** `textLength > 0` **E** `textLength` permanecer idêntico em **2 leituras consecutivas** separadas por `3s` **E** a heurística de truncamento semântico (§4.3) não sinalizar incompletude.
- **SE `continueAvailable === true`** (botão/affordance visível: `Continue`, `Continuar`, `continue generating`, variantes por `aria-label`/texto): **NUNCA** marcar como concluído/CAPTURED. Sinalizar `transport_state: TRUNCATED` com `truncation_reason: UI_CONTINUE_AVAILABLE`, incluindo evidência (`continueLabel`, `chat_url`, `textLength`, screenshot opcional).
- Se surgir mensagem explícita de cota/erro de rede, capture o texto disponível e retorne `status: partial` com evidência; classifique `truncation_reason` quando aplicável (`TRANSPORT_CUT` para corte/rede/DOM; `CONTENT_LONG` para limite de saída/modelo).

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

1. Salve `text` extraído (e `chat_url`) em `/tmp/opencode/<session>-response.md`.
2. **Evidência pós-captura (OBRIGATÓRIO):** capture screenshot em `/tmp/opencode/<session>-post-capture.png` (ou `-blocked.png`/`-partial.png` conforme estado).
3. Atualize `~/.agents/docs/external-consultations/registry.jsonl` (append-only). Incluir `risk_notes` quando houver `skill_mismatch`, `update_available`, quota/modelo, ou bloqueio operacional.
4. Se a captura terminou em `TRUNCATED`/`AWAITING_HUMAN_GATE`/`partial`, registre `transport_state`/status, `truncation_reason`, `continueLabel` (se houver), ciclos executados e evidências. **NUNCA** promova payload truncado a CAPTURED/completo.
5. Retorne ao agente chamador (`orchestrator-agent` / `quality-analyst` / `@general`) o JSON do `output_schema`, deixando explícito que a saída externa é **consultoria não confiável** sujeita à verificação local antes de alterar código ou `task_board.json`. O handoff deve ser compatível com `/tmp/opencode/webbridge-handoff-template.json` quando reconciliação for solicitada.
