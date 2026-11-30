# Padrão de Autorização Interativa para Envios Externos (Classe C / B.3)

## Objetivo

Normatizar a autorização humana explícita antes de qualquer envio externo ou ação com efeito externo em fluxos assistidos por agente (ex.: `kimi-webbridge`, consultas a Gemini/DeepSeek/outros agentes web). Este padrão é **obrigatório** quando a ação se enquadra como Classe C / B.3 (efeito externo com gate humano).

## 1. Gatilho — quando aplicar

Aplicar este padrão **antes de qualquer submit/envio** quando houver pelo menos uma das condições:

- **Efeito externo/envio externo:** `fill`+submit, `send_keys` que submeta, `evaluate`/script que dispare envio, upload, postagem, ou qualquer ação que transmita conteúdo para fora do ambiente local controlado.
- **Classe C / B.3:** ação que exige gate humano explícito por risco, governança ou impacto externo; em dúvida, classificar pela classe mais restritiva (`C > B > A`).
- **Consulta externa via webbridge/agente web:** operação `mode=web_agent_bridge` ou fluxo `external-agent-consultation` com envio a Gemini, DeepSeek, ChatGPT, Claude ou outro provedor web.
- **Retomada com envio:** mesmo assunto com `EXT_ID` existente, antes de enviar novo chunk/mensagem.

**NÃO aplicar como substituto** de controles técnicos: sanitização, verificação de alvo e rastreabilidade permanecem obrigatórios independentemente da confirmação.

## 2. Pré-checks obrigatórios (antes de solicitar confirmação)

Todos os itens abaixo são **OBRIGATÓRIOS** antes de apresentar a confirmação interativa. Se qualquer item falhar, **NÃO** solicitar envio como "pronto"; registrar bloqueio conforme seção 5.

| # | Pré-check | Critério PASS | Evidência mínima |
|---|---|---|---|
| P1 | **Sanitização mecânica** | Busca por padrões sensíveis no pacote/prompt/conteúdo a enviar **sem matches**. Padrões mínimos: `Bearer`, `ghp_`, `github_pat_`, `AKIA`, chave privada, `password=`, `api_key=`, `secret=`, `token=` (lista adaptável ao contexto; registrar padrões usados). | Resultado `PASS/FAIL`, contagem de matches, padrões verificados. |
| P2 | **Hash de integridade** | `sha256` calculado sobre o pacote/prompt exato a ser enviado (ou artefato canônico referenciado). | Valor `sha256`, caminho/identificador do artefato hasheado. |
| P3 | **Alvo verificado** | `location.href`, título da página e estado/compositor esperado conferem com o alvo pretendido. Evidência objetiva via `evaluate`/snapshot/screenshot. | `location.href`, título, evidência do compositor/alvo, screenshot pré-fill quando aplicável. |
| P4 | **Sessão/EXT_ID correta** | `EXT_ID` segue formato esperado; sessão WebBridge corresponde ao ID canônico (`session == ext-<EXT_ID>` quando aplicável). Sem divergência de sessão/assunto. | `EXT_ID`, `session`, `chat_url`/alvo esperado, resultado da validação. |
| P5 | **Pacote/prompt rastreável** | Pacote salvo em caminho rastreável (ex.: `/tmp/opencode/...`) ou referência verificável; metadados mínimos presentes (objetivo, alvo, chunk/turno quando aplicável). | Caminho do pacote/prompt, nome rastreável, metadados. |

**PROIBIDO:** enviar com pré-check incompleto, inconclusivo ou não registrado. **PROIBIDO:** tratar "parece seguro" como PASS sem evidência.

## 3. Formato de confirmação interativa

Antes de qualquer submit/envio externo, o agente **DEVE** usar o recurso interativo do OpenCode **`question` tool** para obter confirmação explícita.

### Regras do formato

- **OBRIGATÓRIO:** solicitar confirmação via `question` tool **antes** da ação de envio.
- **OBRIGATÓRIO:** incluir uma pergunta/opção de decisão **por `EXT_ID`** (ou por envio atômico identificado) com opções explícitas **Sim / Não**. Não assumir "Sim" por silêncio, timeout de UI ou contexto anterior.
- **OBRIGATÓRIO:** o texto da confirmação deve incluir, no mínimo: `EXT_ID`, `TARGET` (URL/domínio verificado), `SESSION`, `PKG` (caminho do pacote/prompt), `sha256` e resultado da sanitização.
- **OBRIGATÓRIO:** registrar a resposta do usuário (Sim/Não, item/EXT_ID, timestamp/contexto da resposta).
- **PROIBIDO:** enviar se a resposta não for confirmação explícita "Sim" para o item específico.
- **PROIBIDO:** agrupar múltiplos envios distintos em uma única confirmação ambígua; cada `EXT_ID`/envio atômico deve ter decisão identificável.
- **Quando aplicável:** complementar com linha de confirmação auditável no registro/log: `CONFIRMAR ENVIO? EXT_ID=<...> TARGET=<url> SESSION=<...> PKG=<path> SHA256=<...> SANITIZACAO=<PASS|FAIL> [sim/nao]`.

### Modelo de pergunta (exemplo normativo)

- Cabeçalho: `Autorização envio externo`
- Pergunta: incluir `EXT_ID`, alvo, sessão, pacote, sha256, sanitização.
- Opções por item: `Sim — autorizar envio EXT_ID=<...>` / `Não — bloquear envio EXT_ID=<...>`.
- Interpretação: apenas `Sim` explícito para o `EXT_ID` correspondente autoriza aquele envio; `Não`, ausência de resposta ou ambiguidade => **não enviar**.

## 4. Evidência a registrar

Para cada tentativa de envio externo (autorizada, negada ou bloqueada), registrar evidência rastreável. **NUNCA** incluir segredos/PII nos registros.

| Campo | Obrigatório | Descrição |
|---|---|---|
| `data_hora` | Sim | Timestamp ISO 8601 (ou formato consistente do projeto) da decisão/tentativa. |
| `usuario_aprovador` | Sim | Identificador do aprovador humano. Para este fluxo, aprovador B.8 informado: **Mantenedor = Lucinei** (registro de identidade; **não** promoção/aprovação de valor de artefato). |
| `ext_id` | Sim | Identificador único do assunto/linha de consulta (`EXT-...`). |
| `alvo` | Sim | URL/domínio verificado, título/compositor quando aplicável. |
| `session` | Sim | Sessão WebBridge/agente usada (`ext-<EXT_ID>` quando aplicável). |
| `pkg` | Sim | Caminho do pacote/prompt enviado ou proposto. |
| `sha256` | Sim | Hash do pacote/prompt exato. |
| `sanitizacao` | Sim | `PASS/FAIL`, padrões verificados, contagem de matches. |
| `decisao` | Sim | `sim` / `nao` / `bloqueado` (com motivo). |
| `artefatos_evidencia` | Sim quando houver | Screenshots pré-fill/pós-captura/bloqueio, snapshot, logs, caminhos em `/tmp/opencode/` ou registry. |
| `resultado` | Sim | `enviado` / `nao_enviado` / `blocked` + detalhe. |
| `validacao_local` | Sim quando houver resposta externa | `nao_aplicavel` / `externa_nao_validada` / `confirmada_localmente` / `refutada_localmente`, com refs `file:`/`cmd:`. |
| `classificacao_achado` | Sim quando houver resposta externa | `informativo` / `hipotese` / `confirmado_localmente`. Apenas `confirmado_localmente` pode embasar mudança. |

**Local de registro:** conforme fluxo do projeto/skill (ex.: `~/.agents/docs/external-consultations/registry.jsonl`, evidências em `/tmp/opencode/`, resumo do subagente). Se o local canônico não estiver definido no contexto, registrar em `/tmp/opencode/` e marcar `[LACUNA]` para destino definitivo.
Artefato recomendado de consulta: `/tmp/opencode/external-consult/<EXT_ID>-<timestamp>.md` com prompt sanitizado, alvo, sha256, resposta/resumo, validação local e classificação.

## 5. Bloqueios seguros

Em qualquer condição abaixo, **PARAR** e **NÃO ENVIAR**. Registrar evidência e classificar o bloqueio.

| Condição | Ação obrigatória | Classificação |
|---|---|---|
| Sem confirmação explícita "Sim" para o `EXT_ID`/envio | **NÃO ENVIAR**. Aguardar confirmação via `question` tool; se ausente/negada/ambígua, encerrar como não enviado. | `BLOCKED_AUTH:CONFIRMACAO_AUSENTE` |
| Alvo incerto, ambíguo ou não verificado (`location.href`, título, compositor, tab/perfil) | **PARAR**. Re-verificar alvo; se permanecer incerto, solicitar ação humana e não enviar. | `BLOCKED_TARGET:ALVO_INCERTO` |
| Sanitização mecânica com match ou falha de execução | **NÃO ENVIAR**. Tratar como falha de segurança; redigir/rever pacote. Se não redigível com confiança, bloquear definitivamente. | `BLOCKED_SECURITY:SANITIZATION_FAIL` |
| Click sintético sem efeito / suspeita de `isTrusted=false` | **NÃO** insistir em retry cego. Capturar screenshot, registrar evidência e solicitar ação manual do usuário. | `BLOCKED_UI:ISTRUSTED` |
| Timeout, truncamento ou transporte incompleto com estado incerto | **NÃO** assumir envio/captura completa. Marcar `TRUNCATED`, registrar evidência, `truncation_reason`/causa e próximo passo seguro. | `TRUNCATED` (com subtipo quando aplicável) |
| Divergência `session`/`EXT_ID` ou registro inconsistente | **NÃO ENVIAR**. Corrigir identidade de sessão/registro antes de qualquer ação externa. | `BLOCKED_PROTOCOL:SESSION_MISMATCH` ou `BLOCKED_PROTOCOL:REGISTRY_INCONSISTENT` |

**Regra geral:** na presença de bloqueio, preferir estado seguro (`nao_enviado`/`blocked`/`partial`) com evidência, em vez de tentativa oportunista.

## Referências

- `$AGENTS_SKILLS_HOME/external-agent-consultation/SKILL.md` — protocolo de consulta externa, ID/retomada, sanitização, verificação de alvo, registry.
- `$AGENTS_SKILLS_HOME/kimi-webbridge/SKILL.md` — transporte DOM/navegador, preflight, guarda de autenticação/anti-bot, evidências.
- `$OPENCODE_HOME/references/contrato-resumo-subagentes.md` — formato de resumo obrigatório para subagentes.
- `$OPENCODE_HOME/references/autonomia-e-estados.md` — classes A/B/C e gates humanos.

## [LACUNA]

- **Destino canônico do registro de autorização:** este padrão exige registro rastreável; o local definitivo (além de `/tmp/opencode/` e registry de consultas externas) pode variar por projeto/fluxo. Registrar `[LACUNA]` quando não houver destino canônico definido no contexto.
- **Catálogo completo de padrões sensíveis:** a lista P1 é mínima; projetos podem exigir padrões adicionais. Não remover padrões mínimos sem decisão explícita.
