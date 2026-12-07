# kimi-webbridge — Referência operacional de comandos (v1, verificada em uso real)

## Descoberta e ciclo de vida de abas
| Comando | Parâmetros | Uso |
|---|---|---|
| list_tabs | — | Inventário; `borrowed:true` = aba do usuário (NUNCA fechar como limpeza) |
| find_tab | url (URL ou domínio nu), active? | Localizar aba existente; active:true prefere a aba em foreground |
| navigate | url, newTab?, tab? | Abre nova aba por padrão; `tab` atua em aba específica |
| mark_tab | keep: deliverable|handoff, tab? | Preservar página-resultado ou página aguardando ação humana |
| close_tab | — | Fecha aba de trabalho; IDEMPOTENTE |
| close_session | mode: "explicit" | Só com mode:explicit quando o usuário pedir; senão limpeza conservadora |
| finish_browser_work | keep_group? | Encerra segmento de pesquisa preservando handoffs/deliverables |

## Leitura (conteúdo)
| Comando | Parâmetros | Uso |
|---|---|---|
| read_page | cursor?, tab? | LEITURA de texto longo (respostas de chat, artigos). Retorna complete, nextCursor; paginar até complete:true |
| find | query, tab? | Localizar/verificar texto ou elemento; mais barato que snapshot; até 20 matches com @ref |
| snapshot | interactive?, ref?, tab? | ÁRVORE PARA AGIR (@ref). interactive:true = só controles. ref = expandir subárvore. Limitada ao viewport — NÃO usar para ler documento |
| screenshot | tab? | Só quando a resposta é visual (layout, cor, gráfico); viewport apenas |
| save_as_pdf | file_name?, landscape?, paper_format? | Cópia arquivística |
| read_video_transcript | start?, transcriptId? | YouTube/Bilibili (legendas); paginar com nextStart |
| network | cmd: start|list|detail|stop, filter?, requestId? | Capturar XHR/fetch; detail ANTES de stop (stop libera os bodies) |

## Ação
| Comando | Parâmetros | Uso |
|---|---|---|
| fill | selector (@ref ou CSS), value, snapshot? | Inputs, textarea E contenteditable (compositor de chats). Dispara input/change |
| click | selector, snapshot? | Click DOM; snapshot:true já devolve árvore nova (refs novos) |
| mouse_click | selector, snapshot? | Só quando o controle exige pointer events reais |
| key_type | text | Texto literal no elemento com foco |
| send_keys | keys, repeat?, snapshot? | "Enter", "Tab", "Mod+A", sequências. SUBMIT de chat = Enter. macOS: Mod+A/C/V não funcionam em inputs nativos → evaluate |
| select_option | selector, values? | <select> nativo (click NÃO abre); sem values = listar opções |
| upload | attachments? | files?, selector? | Anexar arquivo em input file |
| hover | selector, snapshot? | Revelar UI de hover |
| drag | from, to | Drag-and-drop |
| scroll | direction?, selector?, text?, to? | text= rola até texto existir (lida com virtualização) |

## Espera, diálogos e handoff
| Comando | Parâmetros | Uso |
|---|---|---|
| wait | selector?, text?, text_gone?, embedded_document?, timeout_ms? (máx 60000) | Espera CONDICIONAL (OR entre condições). NÃO é sleep. Substitui todo polling manual |
| dialog | action: status|accept|dismiss, text? | Dialog JS aberto BLOQUEIA todas as outras ferramentas — tratar primeiro |
| evaluate | code, tab? | JS na página: sondas DOM, limpar input nativo no macOS, fetch a API da página reusando a sessão |
| await_user_action | reason | Login/2FA/CAPTCHA/consentimento. NUNCA resolver credencial/CAPTCHA. Após retorno "continue": snapshot para confirmar desbloqueio |

## Invariantes
- `@ref` é válido APENAS para o snapshot que o emitiu; após ação, usar os refs do snapshot retornado.
- Ferramenta de leitura ≠ ferramenta de ação: ler → read_page/find; agir → snapshot + ref.
- Nunca fechar abas `borrowed:true`.
- Falha de ação: inspecionar resultado antes de retry; verificar se a ação já executou (evitar submit duplicado).
