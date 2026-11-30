---
name: consultar-agente-externo
type: workflow
description: >
  Executa uma consulta a agente externo (Gemini/DeepSeek/outro) via kimi-webbridge
  de forma determinística: classifica o ambiente UMA vez antes de agir, elimina
  cascatas de tentativa-erro (find_tab → navigate → fallback) e mantém só os dois
  gates humanos que o protocolo de segurança exige (confirmar envio, confirmar
  continuação). Use quando o orchestrator/agente local precisar despachar um
  pacote factual para Gemini, DeepSeek ou outro provedor web.
tools:
  - kimi-webbridge (daemon http://127.0.0.1:10086/command)
  - filesystem (/tmp/opencode/, ~/.agents/docs/external-consultations/registry.jsonl)
---

# Consultar Agente Externo (determinístico)

## Objetivo
Obter uma resposta `CAPTURED` (completa, não truncada) de um provedor web externo,
com evidência auditável e registry atualizado, gastando no máximo **uma tentativa
por decisão** — nenhum passo deve ser repetido por "ver se dessa vez funciona".

## Gatilho
Pedido de consulta externa com `objective` + `question` definidos, ou retomada de
`EXT_ID` existente no registry.

## Pré-condições
- [ ] `~/.agents/docs/external-consultations/registry.jsonl` acessível (cria se ausente)
- [ ] Pacote factual já sanitizado de referências a segredos antes deste workflow começar
- [ ] Provedor alvo definido (`gemini` | `deepseek` | `other`)

## Estado
```yaml
ext_id: null
session: null              # ext-<ext_id>
agente: null                # gemini|deepseek|other
daemon_status: null         # up|down
ambiente_classe: null       # A_pronto|B_sem_aba|C_perfil_isolado|D_bloqueado
reclassificado: false       # trava contra loop de reclassificação
tab_alvo_confirmado: false
sanitizacao: null           # PASS|FAIL
transport_state: null       # CAPTURED|TRUNCATED|PARTIAL|BLOCKED
truncation_reason: null
evidence_paths: []
```

## Tabela de Decisão Única (substitui a cascata tentativa-erro)

Avaliada **uma vez** no Passo 2. O resultado determina um único caminho no Passo 3 —
nenhuma outra alternativa é tentada depois.

| Sinal observado (1 chamada `list_tabs` + `evaluate`) | `ambiente_classe` | Caminho único no Passo 3 |
|---|---|---|
| Aba do domínio alvo presente e ativa | `A_pronto` | `find_tab` direto |
| Domínio alvo conhecido, nenhuma aba aberta, perfil não-isolado | `B_sem_aba` | `navigate(newTab:true)` direto |
| Indício de PWA/perfil isolado (ICE, `--app`, `--user-data-dir` dedicado) sem detecção por `find_tab`/`list_tabs` | `C_perfil_isolado` | 1 pergunta única ao usuário com as 2 opções válidas (ativar extensão no perfil isolado / copiar manualmente) — não tenta as duas |
| Daemon down, extensão desconectada, ou domínio desconhecido | `D_bloqueado` | Abortar com `status: blocked`, sem tentar nada mais |

## Passos

### Passo 0 — resolver_id_sessao (action)
**Objetivo:** obter `ext_id` e `session` únicos para este assunto.
**Input:** `topic` (do pedido) ou `EXT_ID` (se retomada).
**Ação:** 1 leitura de `registry.jsonl`. Se existir registro para o `topic`, reutiliza `ext_id`. Senão, cria `ext_id = EXT-<YYYYMMDD>-<agente>-<slug>-<seq4>`.
**Output:** `{ext_id, session=ext-<ext_id>}`.
**Em caso de falha:** registry ilegível → abortar, não inferir ID às cegas.
**Timeout:** não aplicável (operação local).

### Passo 1 — verificar_daemon (action)
**Objetivo:** confirmar daemon ativo e extensão conectada, em **uma única checagem**.
**Ferramenta:** `curl http://127.0.0.1:10086/status`
**Decisão:**
- `running && extension_connected` → Passo 2
- `!running` → executa `start` **uma vez**, repete `/status` **uma vez** → se ainda falhar, `D_bloqueado`
- `running && !extension_connected` → `D_bloqueado` direto (não reinicia o daemon)
**Em caso de falha:** `status: blocked`, orienta o usuário (página de ajuda). **Nunca** `restart`/`stop` automático.
**Timeout:** 5s por chamada.

### Passo 2 — classificar_ambiente (action)
**Objetivo:** decidir `ambiente_classe` **antes** de qualquer tentativa de anexação.
**Ferramenta:** `list_tabs` (1x) + `evaluate` read-only (1x) para checar domínio/título.
**Output:** `{ambiente_classe}` conforme Tabela de Decisão Única.
**Em caso de falha:** sinal ambíguo → `C_perfil_isolado` (trata como caso que precisa decisão humana, nunca como "vamos tentar e ver").
**Timeout:** 10s.

### Passo 3 — anexar_ou_abrir (action)
**Objetivo:** obter aba alvo seguindo **o único caminho** definido por `ambiente_classe`.
**Input:** `{ambiente_classe}`
**Ação:**
- `A_pronto` → `find_tab(url, active:true)`
- `B_sem_aba` → `navigate(url, newTab:true, group_title:"OpenCode-Bridge")`
- `C_perfil_isolado` → 1 pergunta única (`wait`, ver Passo 3a)
- `D_bloqueado` → ir direto ao Passo Final (blocked)
**Output:** `tab_id`.
**Em caso de falha:** **não** tenta o próximo caminho da lista — vai para `reclassificar` (Passo 3b), que só roda uma vez.

### Passo 3a — decidir_perfil_isolado (type: wait, só quando `C_perfil_isolado`)
**Aguarda:** resposta do usuário a UMA pergunta com 2 opções: "ativar extensão no perfil isolado" ou "colar manualmente".
**Timeout:** nenhum (decisão humana bloqueante, mas não consome ciclos de polling).
**Se "colar manualmente":** pula Passos 4–9, segue para captura manual do texto colado → Passo 11.

### Passo 3b — reclassificar (type: decision, trava anti-loop)
**Condição:** `reclassificado == false`
- **Verdadeiro:** marca `reclassificado = true`, volta ao Passo 2 **uma única vez**.
- **Falso:** (já reclassificou e falhou de novo) → `status: blocked`, aborta. **Nunca** uma terceira tentativa.

### Passo 4 — verificar_alvo (action)
**Objetivo:** confirmar `location.href`/título batem com o provedor esperado.
**Ferramenta:** `evaluate` read-only.
**Decisão:** match → Passo 5. Mismatch → Passo 3b (reclassificar, respeitando a trava).

### Passo 5 — sanitizar_prompt (action)
**Objetivo:** garantir ausência de segredos/PII no prompt antes de qualquer `fill`.
**Ferramenta:** grep de padrões (`Bearer`, `ghp_`, `AKIA`, `password=`, etc.) + SHA256.
**Decisão:** PASS → Passo 6. FAIL → `status: blocked` (`BLOCKED_SECURITY:SANITIZATION_FAIL`), **sem fallback** — não há caminho alternativo para conteúdo não sanitizado.

### Passo 6 — capturar_evidencia_pre (action)
**Objetivo:** screenshot pré-fill como evidência.
**Output:** `/tmp/opencode/<session>-pre-fill.png` (jpeg leve, não PNG full-page, para reduzir custo de I/O).

### Passo 7 — confirmar_envio (type: wait, HUMAN GATE 1/2)
**Aguarda:** `CONFIRMAR ENVIO? EXT_ID=<...> TARGET=<url> SESSION=<...> PKG=<path> [sim/nao]`
**Timeout:** nenhum — mas o agente **libera o turno** em vez de ficar bloqueado esperando.
**Se "nao":** aborta, registra `notes` no registry, Passo Final.

### Passo 8 — enviar_prompt (action)
**Objetivo:** preencher e submeter, com **um único fallback explícito**, não uma cascata.
**Ferramenta:** `fill` via `/tmp/opencode/<session>-cmd.json` + `curl --data-binary`.
**Decisão:**
- `fill` retorna sucesso explícito → verifica canário `isTrusted` **uma vez** após o click de envio.
  - mudança de estado confirmada → Passo 9
  - sem mudança → `BLOCKED_UI:ISTRUSTED`, pede clique manual (`wait`, sem retry-loop)
- `fill` falha → **um único** fallback via `evaluate`/`execCommand('insertText')`, depois repete a mesma verificação de canário acima (não tenta `fill` de novo).

### Passo 9 — aguardar_resposta (type: wait/loop, reativo — não bloqueante)
**Objetivo:** detectar conclusão sem manter o agente preso em polling síncrono.
**Ferramenta:** `evaluate` read-only a cada 3s, agendado via `monitor-opencode` (não um loop síncrono do agente).
**Critério de conclusão:** `isGenerating=false && !continueAvailable && textLength>0` estável em 2 leituras consecutivas.
**Decisão:**
- concluído → Passo 11 (validação semântica)
- `continueAvailable=true` → Passo 10
- 120s sem conclusão nem continue → `transport_state=PARTIAL`, reagenda via `monitor-opencode` (não reenvia o prompt).

### Passo 10 — continuar_com_confirmacao (type: wait, HUMAN GATE 2/2)
**Aguarda:** confirmação explícita para clicar "Continue"/"Continuar".
**Se sim:** revalida alvo (1x), clica, registra ciclo, volta ao Passo 9 (mesmo loop — não é um caminho novo).
**Se não:** `transport_state=AWAITING_HUMAN_GATE`, Passo Final com `status: partial/blocked`.

### Passo 11 — validar_truncamento_semantico (type: decision)
**Condição:** heurística de truncamento (fence desbalanceado, fim mid-sentence, formato incompleto).
**Verdadeiro (sinaliza incompletude mesmo com `isGenerating=false`):** trata como se `continueAvailable` fosse verdadeiro → volta ao Passo 10.
**Falso:** `transport_state=CAPTURED` → Passo 12.

### Passo 12 — capturar_resposta (action)
**Output:** `/tmp/opencode/<session>-response.md` + screenshot pós-captura.

### Passo 13 — atualizar_registry (action)
**Ação:** append em `registry.jsonl` (`updated_at`, `agents[]`, `artifacts[]`, `evidence_paths`, `transport_state`, `risk_notes` se houver).

## Passo Final — Critério de Sucesso
O workflow termina com sucesso quando `transport_state=CAPTURED`, resposta salva, registry atualizado, e o resultado foi entregue ao agente chamador rotulado como **consultoria externa não confiável** — reconciliação local fica a cargo de quem chamou este workflow, não deste fluxo.

## Log e Observabilidade
Cada passo com decisão registra: `passo`, `ambiente_classe` (quando aplicável), `resultado`, `timestamp`. Isso permite auditar depois *por que* um caminho foi escolhido, em vez de reconstituir uma sequência de tentativas.

## Notas para o Agente
- **Regra de ouro deste workflow:** cada decisão (Passos 2, 3b, 8) tem no máximo 1 tentativa + 1 fallback explícito. Se ambos falharem, o próximo passo é sempre `blocked`/`wait` humano — nunca uma terceira variação do mesmo caminho.
- A trava `reclassificado` existe especificamente para impedir o padrão antigo de "tenta find_tab, tenta navigate, tenta de novo find_tab" — ela garante que a reclassificação só acontece uma vez por execução.
- Polling (Passo 9) é reativo por padrão, não só para tarefas longas — isso evita o agente ficar consumindo ciclos síncronos esperando geração de texto.
