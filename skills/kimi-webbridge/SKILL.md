---
name: kimi-webbridge
type: skill
version: 2.3.0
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
- **Governança:** em consulta externa, seguir [../external-agent-consultation/SKILL.md](../external-agent-consultation/SKILL.md) e [../external-agent-consultation/references/transport-selector-and-registry-schema.md](../external-agent-consultation/references/transport-selector-and-registry-schema.md).

## Description

`kimi-webbridge` controla Chrome/Edge real do usuário via daemon HTTP local `http://127.0.0.1:10086/command`, preservando sessões autenticadas.

Modos:
1. **`e2e_sdlc`** — automação/validação UI/E2E quando `browse` não for utilizável.
2. **`web_agent_bridge`** — ponte com chats web (Gemini/ChatGPT/Claude/DeepSeek) como fallback do `browse`, sob governança EXT-*.

## Ponteiros de contexto
- Falha de daemon/troubleshoot: [references/operations.md](references/operations.md)
- Protocolo DOM/streaming/provedores: [references/web-agent-bridge.md](references/web-agent-bridge.md)
- Governança consulta externa: [../external-agent-consultation/SKILL.md](../external-agent-consultation/SKILL.md)

## Tools Overview (27 ações, verificadas em operação real)

Invocação: `POST http://127.0.0.1:10086/command` com `{"action":"...","args":{...},"session":"<session>"}`.

### Abas e ciclo de vida
| Ação | Args | Uso |
|---|---|---|
| `list_tabs` | — | Inventário com `tabId`, título, URL e flag `borrowed`. `borrowed:true` = aba do usuário: **NUNCA** fechar como limpeza |
| `find_tab` | `url` (URL ou domínio nu), `active?` | Localizar aba existente; `active:true` prefere a aba em foreground |
| `navigate` | `url`, `newTab?`, `tab?` | Abre nova aba por padrão; `tab` atua em aba específica |
| `mark_tab` | `keep: deliverable\|handoff`, `tab?` | Preservar página-resultado ou página aguardando ação humana |
| `close_tab` | — | Fecha aba de trabalho; **idempotente** |
| `close_session` | `mode:"explicit"` | Só com `mode:"explicit"` a pedido do usuário; sem mode, limpeza conservadora |
| `finish_browser_work` | `keep_group?` | Encerra segmento de pesquisa preservando handoffs/deliverables e abas borrowed |

### Leitura
| Ação | Args | Uso |
|---|---|---|
| `read_page` | `cursor?`, `tab?` | **Leitura de texto longo** (respostas de chat, documentos). Retorna `complete`, `chars`, `totalChars`, `nextCursor`; paginar até `complete:true`. Não usar para vídeo |
| `find` | `query`, `tab?` | Localizar/verificar texto ou elemento na árvore a11y; mais barato que snapshot; até 20 matches com `@ref` |
| `snapshot` | `interactive?`, `ref?`, `tab?` | **Árvore para agir** (refs `@e*`). `interactive:true` = só controles; `ref` = expandir subárvore. Limitada ao viewport — NÃO usar para ler documento longo |
| `screenshot` | `tab?` | Só viewport visível; usar apenas quando a resposta é visual |
| `save_as_pdf` | `file_name?`, `landscape?`, `paper_format?` | Cópia arquivística da página |
| `read_video_transcript` | `start?`, `transcriptId?` | Legendas YouTube/Bilibili; paginar com `nextStart` + `transcriptId` |
| `network` | `cmd: start\|list\|detail\|stop`, `filter?`, `requestId?` | Capturar XHR/fetch; **`detail` ANTES de `stop`** (stop libera os bodies) |

### Ação
| Ação | Args | Uso |
|---|---|---|
| `fill` | `selector` (@ref ou CSS), `value`, `snapshot?` | Inputs, textarea **e contenteditable** (compositores de chat). Dispara `input`/`change`; `snapshot:true` já devolve árvore nova |
| `click` | `selector`, `snapshot?` | Click DOM (`.click()`); rápido e confiável para botões/links |
| `mouse_click` | `selector`, `snapshot?` | Pointer events reais — só quando o controle exigir input confiável |
| `key_type` | `text` | Texto literal no elemento com foco |
| `send_keys` | `keys`, `repeat?`, `snapshot?` | `"Enter"`, `"Tab"`, `"Mod+A"`, sequências. **Submit de chat = Enter.** macOS: `Mod+A/C/V` não funcionam em inputs nativos → usar `evaluate` |
| `select_option` | `selector`, `values?` | `<select>` nativo (click NÃO abre dropdown); sem `values` = listar opções |
| `upload` | `attachments?` \| `files?`, `selector?` | Anexar arquivos (ver contrato no Behavior §5) |
| `hover` | `selector`, `snapshot?` | Revelar UI de hover (menus, tooltips) |
| `drag` | `from`, `to` | Drag-and-drop |
| `scroll` | `direction?`, `selector?`, `text?`, `to?` | `text=` rola até o texto existir (lida com conteúdo virtualizado) |

### Espera, diálogos, JS e handoff
| Ação | Args | Uso |
|---|---|---|
| `wait` | `selector?`, `text?`, `text_gone?`, `embedded_document?`, `timeout_ms?` (máx 60000) | **Espera condicional** (OR entre condições). NÃO é sleep — substitui polling manual |
| `dialog` | `action: status\|accept\|dismiss`, `text?` | Dialog JS (alert/confirm/prompt/beforeunload) **bloqueia todas as outras ações** — tratar primeiro |
| `evaluate` | `code`, `tab?` | JS na página: sondas DOM read-only, limpar input nativo no macOS, `fetch` contra API da página reusando a sessão |
| `await_user_action` | `reason` | Login/2FA/CAPTCHA/consentimento. **NUNCA** resolver credencial/CAPTCHA. Após retorno `continue`, fazer `snapshot` para confirmar desbloqueio |

### Invariantes
- Refs `@e*` valem apenas para o snapshot que os emitiu; após qualquer ação, usar os refs do snapshot retornado (passar `snapshot:true` na ação economiza um call).
- Ler ≠ agir: ler → `read_page`/`find`; agir → `snapshot` + `@ref`.
- `evaluate` permanece **read-only** em fluxos de consulta externa (exceção documentada: fallback de preenchimento rich-text, §3 do web-agent-bridge).

## Behavior

1. **Preflight (OBRIGATÓRIO)**
   - `curl -sS --max-time 5 http://127.0.0.1:10086/status`.
   - Prossiga somente com `running:true` e `extension_connected:true`.
   - Se houver `Connection refused` ou `running:false`: `~/.kimi-webbridge/bin/kimi-webbridge start` e re-testar **1x** (para daemon subir) — depois aplicar o poll de `extension_connected` abaixo.
   - Se `running:true` mas `extension_connected:false`: **não** declarar `blocked` imediatamente (amostra única = estado **indeterminado**; extensão/WebSocket pode conectar de forma assíncrona). Fazer poll read-only de `GET /status` a cada 2-3s por até 30s. Se `extension_connected:true` durante o poll => prosseguir. Só após o bound de 30s expirar sem conexão => `blocked`, orientar usuário a ativar extensão/abrir perfil/compartilhar aba e verificar mismatch/versões.
   - **NUNCA** stop/restart/uninstall em loop. Sem upgrade automático.
   - `skill_mismatch` e `update_available` são avisos; **NUNCA** executar automaticamente comandos de upgrade/instalação retornados pelo status.
2. **Sessão/Alvo (OBRIGATÓRIO)**
   - Usar `session=e2e-<tarefa>` em E2E local e `session=ext-<EXT_ID>` em consulta externa.
   - “Nenhuma página compartilhada” no VS Code não prova que a extensão está desconectada. Consultar `/status`; se `list_tabs` estiver vazio e o usuário tiver autorizado o alvo, abrir a página com `navigate`.
   - Validar `location.href` e título antes de agir. Re-snapshot após mutação/re-render.
   - **Contrato de continuação de fase (quando retomar):** carregar `tab/transport_handle`, `expected_url`, `composer_fingerprint` (len/head hash ou head+len), `pkg_sha256`; verificar fingerprint (não re-descoberta completa), mas **sempre** re-snapshot antes de agir.
3. **Segurança/Humano (OBRIGATÓRIO)**
   - Login/2FA/CAPTCHA/pagamento => `blocked` + ação manual. Sem bypass.
   - Sem segredos/PII em prompts. Sanitização pré-fill PASS antes de enviar.
   - Em `web_agent_bridge`, confirmação explícita antes de submit.
4. **Envio e verificação (OBRIGATÓRIO)**
   - Prompts longos: `/tmp/opencode/<session>-cmd.json` + `curl --data-binary`.
   - Preferir `fill { ..., snapshot:true }` para obter árvore nova/refs atualizados no mesmo call; usar `evaluate` read-only apenas para verificar **conteúdo** (len/head/tail) que o snapshot não prova.
   - **Submit idempotente (OBRIGATÓRIO em abas borrowed; recomendado em retomada):** antes de submit aprovado no Gate Humano 1, snapshot interativo + fingerprint de pré-estado (URL/título inalterados; compositor ainda preenchido — len/head confere; nenhum user-turn novo). Se confere → submit (`send_keys {keys:"Enter"}` ou click no botão enviar do snapshot). Se diverge → **NÃO** submeter; registrar `submit_externo_detectado`; seguir para verificação pós-envio/captura. Nunca executar send_keys/click como "cumprimento de contrato" sem essa verificação.
   - Verificação pós-submit (condições válidas — CORRIGIDO): **PROIBIDO** usar `text_gone` de trecho do pacote como sinal pós-submit (texto persiste no user-turn renderizado). (1) Confirmação de envio: `wait {selector: 'button[aria-label*="Parar"], button[aria-label*="Stop"]', timeout_ms: 10000}` (stop apareceu = gerando); fallback `evaluate` read-only no compositor (`len <= 1`). (2) Fim da geração: `wait {text_gone: "Parar", timeout_ms: 60000}` (repetir se necessário) ou `evaluate` (botão Refazer/Regenerate presente E stop ausente). (3) Só então: Camada 2 (`continueAvailable` via evaluate) + `read_page`. Timeout sem mudança + 1 snapshot de confirmação sem mudança => `BLOCKED_UI` + gate humano; sem retry cego. Convenção P0 (espera estrutural): padronizar `wait` nativo + `evaluate` read-only com condição DOM explícita; usar `dom-condition-snippet` para gerar snippet read-only parametrizado por seletores (ex.: `all_of` stop ausente + refazer presente), sem hardcode de provedor.
   - `click` (DOM) é o padrão; escalar para `mouse_click` apenas quando o controle exigir pointer events. `isTrusted` ambíguo/sem mudança => gate humano.
5. **Upload e pós-condição da interface (OBRIGATÓRIO)**
   - Antes do upload, usar `snapshot` e obter o ref atual do input. Refaça `snapshot` se a tela renderizar novamente.
   - Para arquivos locais, enviar caminhos absolutos em `args.files`, por exemplo:
     ```json
     {"action":"upload","args":{"selector":"@e123","files":["/caminho/absoluto/arquivo.png"]},"session":"e2e-minha-tarefa"}
     ```
     `args.attachments` só é alternativa quando há `attachment_ids` disponíveis no bloco de contexto. **NÃO** usar `filePath`.
   - `extension_connected:true` não implica que o Chrome/Edge permita acesso a URLs de arquivo. Se `upload` retornar erro de file access, pedir ao usuário para habilitar manualmente **Kimi → Detalhes → Allow access to file URLs** em `chrome://extensions` ou `edge://extensions`. Não tentar alterar a configuração nem presumir que haverá diálogo no navegador.
   - Após o usuário confirmar a permissão, repetir o upload uma vez. Depois da resposta, fazer poll bounded e novo `snapshot`.
   - `upload.success:true` confirma somente o envio ao input, não a decodificação ou aceitação pela aplicação. Validar a pós-condição visível e registrar o erro exato quando houver falha.
   - Para QR/imagem, usar fixture sintética conhecida e validá-la com um decodificador independente. Não confiar apenas na aparência ou no formato do arquivo. Para separar falha da extensão de falha da aplicação, comparar o mesmo fixture via WebBridge e via seletor manual; não atribuir causa sem essa evidência.
6. **Captura/encerramento (OBRIGATÓRIO)**
   - Consolidar evidências em JSONL append-only (`/tmp/opencode/<session>-evidence.jsonl`, 1 linha por evento: `preflight,find_tab,snapshot,fill,presend_fingerprint,submit,wait,postcheck,read_page,screenshot,state`); arquivos separados só para payload grande (response `.md`, screenshot `.png`). Helper opcional: `scripts/kimi_webbridge_helper.py` (`fill-cmd|save-response|append-evidence|append-evidence-batch|verify-presubmit|dom-condition-snippet|sanitize`). Template de mission contract: `templates/mission_contract_template.json` (submit externo NÃO pré-autorizado por padrão; ver `mandatory_gates`).
   - Extração: `read_page` em loop com `nextCursor` até `complete:true`. Salvar raw completo em `/tmp/opencode/<session>-response.md` com header `FONTE EXTERNA, NAO CONFIAVEL` (`chat_url`, `captured_at`, `extraction_mode=raw_full|last_turn_anchor`). Default `raw_full`; se possível isolar último turno via âncora `evaluate` read-only, senão manter raw completo.
   - Screenshot: manter apenas o **pré-submit** como evidência de tela; pós-captura usar `snapshot` a11y/`read_page` (texto). Se screenshot vier do daemon, registrar path original do daemon diretamente em `evidence_paths` (sem cópia desnecessária).
   - Rotular resposta externa como **não confiável**.
   - Atualizar registry EXT v1 quando aplicável. Fechar `close_tab/close_session`.
7. **Diálogos, abas e encerramento (OBRIGATÓRIO)**
   - Se qualquer ação falhar por dialog aberto, tratar com `dialog` antes de prosseguir.
   - `list_tabs` com `borrowed:true` identifica abas do usuário: usar via `tab`, nunca fechar como limpeza.
   - Preservar páginas-resultado com `mark_tab {keep: deliverable|handoff}` em vez de mantê-las abertas sem registro.
   - Encerrar somente abas/sessões iniciadas pela tarefa (`close_tab` é idempotente). **NUNCA** parar o daemon WebBridge nem apagar dados preexistentes do navegador.

## Error Handling

| Condição | Ação |
|---|---|
| `Connection refused` | Start 1x, retestar 1x; depois poll `/status` 2-3s até 30s aguardando `extension_connected:true`; senão `blocked`. Sem restart/stop/uninstall em loop. |
| `running:false` | Start 1x, retestar 1x; depois poll `/status` 2-3s até 30s aguardando `extension_connected:true`; senão `blocked`. Sem restart/stop/uninstall em loop. |
| `extension_connected:false` (amostra única, daemon `running:true`) | Estado **indeterminado** (reconexão WebSocket async / service worker MV3 pode estar dormente). Poll read-only `/status` 2-3s até 30s; só bloquear após bound. |
| `extension_connected:false` (após 30s) | `blocked`; pedir ativação/compartilhamento da extensão, abrir perfil, verificar mismatch/versões. Sem restart/stop/uninstall em loop. |
| `skill_mismatch`/`update_available` | Tratar como aviso; não executar upgrade/instalação automaticamente. |
| `list_tabs` vazio ou páginas não compartilhadas | Não inferir desconexão; confirmar `/status` e navegar para o alvo autorizado. |
| `upload` informa acesso a file URLs desativado | Pedir habilitação manual em Detalhes da extensão; aguardar confirmação e tentar novamente uma vez. |
| `upload.success:true`, mas interface não muda ou mostra erro | Novo `snapshot`; distinguir falha de transporte, decodificação e validação da aplicação. Comparar o mesmo arquivo via seletor manual antes de atribuir causa. |
| Fixture QR parece válida, mas não decodifica | Trocar por fixture criada com gerador padrão e confirmar com decodificador independente; não repetir gerador manual sem hipótese/evidência nova. |
| Aba/PWA isolada não detectável | Confirmar perfil/extensão; navegar no perfil conectado ou cópia manual; verificar alvo. |
| Login/2FA/CAPTCHA | `blocked`; intervenção humana. |
| Dialog JS aberto | Tratar com `dialog` (status/accept/dismiss) antes de qualquer outra ação. |
| Aba borrowed (usuário) | Não fechar; usar via `tab`; preservar com `mark_tab` se necessário. |
| `isTrusted=false`/sem mudança de estado | Gate humano; sem retry cego. Verificar mudança via `wait` + 1 snapshot. |
| Ref `@e*` stale | Novo snapshot + revalidação de alvo. |
| Streaming >120s/truncado | `partial`, registrar `truncation_signals/transport_state`; Gate Humano 2 para continuar. |