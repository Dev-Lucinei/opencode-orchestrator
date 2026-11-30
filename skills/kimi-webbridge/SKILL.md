---
name: kimi-webbridge
type: skill
version: 2.1.0
description: >
  Controla o navegador real do usuário (Chrome/Edge com sessões autenticadas) via daemon HTTP local
  Kimi WebBridge (`http://127.0.0.1:10086/command`) para automação web, testes E2E e ponte com
  agentes externos web. Atua como **transporte fallback/2ª opção** quando OpenCode `browse`
  (`tools.browse.*`) estiver indisponível ou houver limitação comprovada. Use quando o usuário
  pedir "usar kimi-webbridge", "fallback de browser", "controlar navegador via kimi", ou quando
  o preflight do `browse` falhar e houver necessidade de navegação/E2E/consulta web.
tags:
  - browser
  - automation
  - e2e
  - testing
  - web
  - fallback
  - web-bridge
  - external-agent
dependencies:
  requires:
    - references/operations.md
  conflicts: []
  enhances:
    - quality-analyst
    - external-agent-consultation
    - monitor-opencode
outputs:
  - markdown
  - json
  - screenshot
  - pdf
input_schema:
  type: object
  required: [mode, session]
  properties:
    mode:
      type: string
      enum: [e2e_sdlc, web_agent_bridge]
    session:
      type: string
    target_url:
      type: string
    provider:
      type: string
      enum: [gemini, chatgpt, claude, deepseek, other]
    prompt_file:
      type: string
    require_user_confirmation:
      type: boolean
      default: true
output_schema:
  type: object
  required: [status, mode, session]
  properties:
    status: { type: string, enum: [done, blocked, partial] }
    mode: { type: string }
    session: { type: string }
    chat_url: { type: string }
    response_path: { type: string }
    evidence_paths: { type: array, items: { type: string } }
    error: { type: string }
---

# kimi-webbridge

## Positioning (atualizado)

- **Primário para navegação/E2E/consulta externa:** OpenCode `browse` (`tools.browse.*`).
- **Kimi WebBridge:** **fallback/2ª opção** quando `browse` indisponível, desconectado, ou com limitação comprovada (ex.: ambiente sem extensão browse, necessidade específica de CDP/save_as_pdf no fluxo legado).
- **Governança:** em consulta externa, seguir [../external-agent-consultation/SKILL.md](file:///home/lucinei/.agents/skills/external-agent-consultation/SKILL.md) e [../external-agent-consultation/references/transport-selector-and-registry-schema.md](file:///home/lucinei/.agents/skills/external-agent-consultation/references/transport-selector-and-registry-schema.md).

## Description

`kimi-webbridge` controla Chrome/Edge real do usuário via daemon HTTP local `http://127.0.0.1:10086/command`, preservando sessões autenticadas.

Modos:
1. **`e2e_sdlc`** — automação/validação UI/E2E quando `browse` não for utilizável.
2. **`web_agent_bridge`** — ponte com chats web (Gemini/ChatGPT/Claude/DeepSeek) como fallback do `browse`, sob governança EXT-*.

## Ponteiros de contexto
- Falha de daemon/troubleshoot: [references/operations.md](file:///home/lucinei/.agents/skills/kimi-webbridge/references/operations.md)
- Protocolo DOM/streaming/provedores: [references/web-agent-bridge.md](file:///home/lucinei/.agents/skills/kimi-webbridge/references/web-agent-bridge.md)
- Governança consulta externa: [../external-agent-consultation/SKILL.md](file:///home/lucinei/.agents/skills/external-agent-consultation/SKILL.md)

## Tools Overview (14 ações)

Invocação: `POST http://127.0.0.1:10086/command` com `{"action":"...","args":{...},"session":"<session>"}`.

| Ação | Uso principal |
|---|---|
| `navigate` | Abrir URL / nova aba |
| `find_tab` | Localizar aba por URL |
| `snapshot` | A11y tree com refs `@e*` |
| `click` | Clique (cuidado com `isTrusted`) |
| `fill` | Preencher input/textarea/contenteditable |
| `evaluate` | JS no contexto da página |
| `cdp` | Escape hatch CDP (mínimo necessário) |
| `screenshot` | Evidência visual |
| `network` | Inspeção de rede |
| `upload` | Upload de arquivos |
| `save_as_pdf` | PDF da página |
| `list_tabs` | Abas da sessão |
| `close_tab` | Fechar aba |
| `close_session` | Encerrar sessão |

## Behavior

1. **Preflight (OBRIGATÓRIO)**
   - `curl -s http://127.0.0.1:10086/status`.
   - Se `Connection refused`: `~/.kimi-webbridge/bin/kimi-webbridge start` e re-testar **1x**.
   - Se `extension_connected:false`: `blocked`, orientar usuário. **NUNCA** stop/restart/uninstall em loop.
2. **Sessão/Alvo (OBRIGATÓRIO)**
   - Usar `session=ext-<EXT_ID>` em consulta externa.
   - Validar `location.href` e título antes de agir. Re-snapshot após mutação/re-render.
3. **Segurança/Humano (OBRIGATÓRIO)**
   - Login/2FA/CAPTCHA/pagamento => `blocked` + ação manual. Sem bypass.
   - Sem segredos/PII em prompts. Sanitização pré-fill PASS antes de enviar.
   - Em `web_agent_bridge`, confirmação explícita antes de submit.
4. **Envio e verificação (OBRIGATÓRIO)**
   - Prompts longos: `/tmp/opencode/<session>-cmd.json` + `curl --data-binary`.
   - Após click/send, verificar mudança de estado por poll bounded; não declarar falha por leitura imediata única.
   - `isTrusted` ambíguo/sem mudança => gate humano, sem retry cego.
5. **Captura/encerramento (OBRIGATÓRIO)**
   - Salvar resposta/evidência em `/tmp/opencode/`.
   - Rotular resposta externa como **não confiável**.
   - Atualizar registry EXT v1 quando aplicável. Fechar `close_tab/close_session`.

## Error Handling

| Condição | Ação |
|---|---|
| `Connection refused` | Start 1x, retestar 1x; senão `blocked`. |
| `extension_connected:false` | `blocked`; pedir ativação da extensão. |
| Aba/PWA isolada não detectável | Confirmar perfil/extensão; navegar no perfil conectado ou cópia manual; verificar alvo. |
| Login/2FA/CAPTCHA | `blocked`; intervenção humana. |
| `isTrusted=false`/sem mudança de estado | Gate humano; sem retry cego. |
| Ref `@e*` stale | Novo snapshot + revalidação de alvo. |
| Streaming >120s/truncado | `partial`, registrar `truncation_signals/transport_state`; Gate Humano 2 para continuar. |