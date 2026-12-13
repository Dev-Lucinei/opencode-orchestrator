# FSM do Orchestrator (`F_IN..F_SYN`)

> **Papel:** Referência operacional canônica para a Máquina de Estados de Orquestração (`orchestrator-agent.md §3.9`), matriz de boot completo vs leve (fast-path) e contadores/retries de execução. **Não redefine** contratos cujo SoT é outro arquivo; em conflito, prevalece o SoT indicado na matriz de canonicidade e registra-se `[LACUNA]`.

## 0. Matriz de canonicidade (Fase 1)

| Contrato | Fonte canônica (SoT) | Papel deste arquivo / outros | Regra de uso |
|---|---|---|---|
| Autonomia A/B/C e taxonomia de falhas | [`autonomia-e-estados.md`](autonomia-e-estados.md) | `orchestrator-agent.md` resume; `fsm-orchestrator.md` aplica guardas/transições; `docs/ARCHITECTURE.md` é visão geral | Em dúvida, classe mais restritiva + `[LACUNA]`. Não duplicar regras normativas fora do SoT. |
| Contexto, C0-C6, P0-P5, truncamento, evidência crítica | [`orcamento-contexto-adaptativo.md`](orcamento-contexto-adaptativo.md) | `fsm-orchestrator.md` consome budget/fast-path; `orchestrator-agent.md` resume; `docs/ARCHITECTURE.md` é visão geral | Budget/truncamento seguem o SoT; este arquivo não redefine classes C0-C6 nem P0-P5. |
| Boot completo vs leve (fast-path) | [`fsm-orchestrator.md`](fsm-orchestrator.md) §1.1 (esta matriz) | `orcamento-contexto-adaptativo.md §3.1` define critérios de elegibilidade de contexto/classe; `orchestrator-agent.md` e `docs/ARCHITECTURE.md` apontam para cá | Fast-path reduz overhead, mas não dispensa A/B/C, restrições aplicáveis, gates e evidência. Incerteza/gate/evidência insuficiente => fluxo completo ou bloqueio. |
| Delegação, `delegation_plan`, `mission_contract`, board | [`delegacao-e-board.md`](delegacao-e-board.md) | `orchestrator-agent.md`/FSM referenciam; `docs/ARCHITECTURE.md` é visão geral | Não inventar campos obrigatórios; `expected_evidence` e WIP seguem SoT. |
| Resumo do Subagente (R1-R11) | [`contrato-resumo-subagentes.md`](contrato-resumo-subagentes.md) | FSM `F_VAL`/`F_SYN` consomem; `orchestrator-agent.md` resume | Resumo inválido => R11. `done` != `completed` != `approved`. |
| FSM `F_IN..F_SYN`, guardas G-H1..G-H10, precedência P0..P5 | [`fsm-orchestrator.md`](fsm-orchestrator.md) (este arquivo) | `orchestrator-agent.md §3.9` é resumo normativo curto; `docs/ARCHITECTURE.md` é navegação/visão geral | Detalhe operacional da FSM vive aqui; prompt/ARCHITECTURE não devem divergir. |
| Loops guiados, `LoopGate v1`, evidência mínima por tipo (P5) | [`loop-spec-conventions.md`](loop-spec-conventions.md) (§5, `evidencia_minima_ref@versao`) | `skills/loop-spec/`, `references/ralph-executor-policy.md`, specs em `docs/loops/*.md` | Gate P3 e P5 são SoT em `loop-spec-conventions.md`; FSM não redefine formato do gate. |
| Template de prompt de delegação (guia textual) | [`prompt-delegacao-template.md`](prompt-delegacao-template.md) | `delegacao-e-board.md §1` continua SoT do JSON/contrato estrutural | Uso opcional como formulário; não substitui SoTs de contrato/delegação. |

### 0.1 Onde editar (SoT por dimensão) — referência rápida

| Dimensão | Editar em (SoT) | Não editar como verdade paralela |
|---|---|---|
| Autonomia A/B/C, estados formais, falhas | `references/autonomia-e-estados.md` | Duplicar tabelas em prompts/docs normativos |
| C0–C6, P0–P2, truncamento, evidência crítica | `references/orcamento-contexto-adaptativo.md` | Redefinir classes em `fsm-orchestrator.md` |
| Boot completo vs fast-path | `references/fsm-orchestrator.md` (§1.1) + elegibilidade em `orcamento-contexto-adaptativo.md §3.1` | Divergências em `orchestrator-agent.md` sem atualizar aqui |
| Delegação, `delegation_plan`, WIP/lotes, `mission_contract` | `references/delegacao-e-board.md`, `references/contrato-missao-general.md` | Inventar campos no prompt do agente |
| Resumo de subagente (R1–R11) | `references/contrato-resumo-subagentes.md` | Regras de `done/partial/blocked` em outros docs |
| FSM, guardas G-H*, precedência P*, contadores D4, teto agregado por episódio P9 | `references/fsm-orchestrator.md` | “Resumos” em ARCHITECTURE como norma |
| Loops guiados, `LoopGate v1`, P5 | `references/loop-spec-conventions.md` | Formato de gate em specs de loop sem atualizar convenções |
| Política do executor Ralph | `references/ralph-executor-policy.md` | Duplicar guardas da FSM; apontar para SoTs |
| Prompts de agentes (`*.md` raiz, exceto denylist) | Arquivo do agente + SoTs referenciados | Embutir regras de SoT como cópia longa |

**Exceção explícita:** **Ralph executor** referencia `fsm-orchestrator.md` e `loop-spec-conventions.md` (e pode ter convenções específicas de runtime/sandbox em `ralph-executor-policy.md`); não consolidar toda política Ralph dentro da FSM. **`docs/ARCHITECTURE.md`** é navegação/visão geral — nunca fonte normativa que contradiga os SoTs acima; ao mudar contrato, atualizar o SoT e, se necessário, o índice/matriz aqui e em `sot-manifest.json`.

## 1. Contratos por Estado

| Estado | Input | Output | Guard / Regra | SoT |
|---|---|---|---|---|
| `F_IN` | Pedido, ambiente, regras do projeto | `envelope {objetivo, classe_autonomia:A\|B\|C, restricoes[], trilha, bloqueio_classe_c?, skill_activation?, human_gate_required?, scope_key?, goal_key?, episode_id?}` | A/B executa sem microconfirmação; C para com opções/impacto/rollback/evidência; `goal_key` obrigatório no envelope/episódio quando P9 aplicável (normalizado de objetivo+scope_key) | `autonomia-e-estados.md`, `orchestrator-agent.md §1,§3.0`, `fsm-orchestrator.md §3.4` |
| `F_CTX` | `envelope`, arquivos/IDs, telemetria | `context_pack {context_budget{class:C0-C6, max_input_tokens_est, max_output_tokens_est}, prioridade_p0_p2[], plano_truncamento, itens_omitidos[], lacunas[], decision_refs[], evidence_refs[], scope_key?}` | Nunca truncar P0-P2 silenciosamente; registrar omissões e refs de decisão/evidência | `orcamento-contexto-adaptativo.md` |
| `F_PLAN` | `context_pack`, domínio, dependências | `task_graph {complexidade:trivial\|media\|alta, tarefas[], dependencias[], estrategia:serial\|paralelo, wip_por_agente=1, delegation_plan?, skill_episode?}` | `trivial`: execução direta/fast-path; `media`: plano 3–12 passos; `alta`: plano formal + aprovação explícita antes de `F_ROUTE`. WIP/lotes/paralelismo: SoT [`delegacao-e-board.md §4`](delegacao-e-board.md) (D3). Máx. 1 invocação/episódio para skill/PSIO (contadores §3.1). | `delegacao-e-board.md §4`, `orchestrator-agent.md §3.3-3.4` |
| `F_ROUTE` | `task_graph`, catálogo, budget | `dispatch_plan {tarefa_id, agente, prompt_minimo, paths_ids[], timeout, evidencia_esperada[], skill_path?, episode_id?, context_budget?}` | Especialista antes de `@general`; quando `skill_path` conhecido, despachar direto para `@general` (`@skill-library-manager` apenas para descoberta) | `orchestrator-agent.md §2,§4`, `delegacao-e-board.md` |
| `F_EXEC` | `dispatch_plan` | `exec_result {status_bruto, artefatos[], logs[], latencia_ms?, timeout:bool, domain_output?, resumo_subagente?}` | Timeouts: leitura `10s`, análise `60s`, testes/build `300s`; timeout → `partial`/`blocked` | `orchestrator-agent.md §2` |
| `F_VAL` | `exec_result`, contrato R1–R11 | `validation_decision {decisao:aceitar\|redelegar_1x\|escalar\|continuar\|replanejar\|bloquear, motivo, classe_falha?, guardrail?, next_state?, acao_pendente?, motivo_fechamento?, episode_budget_state?}` | Resumo inválido → re-delegar **1×**, persistindo → escalar; `done` exige evidência; aplicar guardas `G-H1..G-H10`; `work_status=reconciling` tratado aqui (sem `F_RECON`); orçamento agregado P9 atingido => `F_SYN` `blocked/partial` (`motivo_fechamento=fechado_por_orcamento`, §3.4) | `contrato-resumo-subagentes.md`, `orchestrator-agent.md §3.1,§3.7`, `fsm-orchestrator.md §3.4` |
| `F_SYN` | `validation_decision`, evidências, pendências | `resposta_final {status, dimensoes, evidencia, riscos, proxima_acao, sua_acao?}` | `done` ≠ `completed` ≠ `approved`; `human_gate_status=recorded` ≠ `value_acceptance=accepted`; nunca inferir aprovação humana | `contrato-resumo-subagentes.md`, `autonomia-e-estados.md` |

### 1.1 Boot completo vs leve (fast-path) — matriz canônica

> **SoT desta matriz:** este arquivo (§1.1). Critérios de elegibilidade de contexto/classe: `orcamento-contexto-adaptativo.md §3.1`. O fast-path reduz overhead, mas **não** dispensa classificação de autonomia, restrições aplicáveis, gates e evidência.

**Pré-condições de fast-path (todas obrigatórias):** classe C0-C2; sem gate Classe C; sem ambiguidade semântica crítica; sem conflito `G-H4`; sem envio externo/web bridge; sem alteração de estado formal (`approved/accepted/completed`) nem decisão DEC/ADR; evidência verificável disponível ou obtível localmente. Se qualquer pré-condição falhar, usar fluxo completo.

| verificação | completa | leve | condição | evidência | fallback |
|---|---|---|---|---|---|
| Ambiente/boot base (AGENTS, skills, SoTs) | Executar boot §1 `orchestrator-agent.md` completo | Confirmar pré-requisitos mínimos já conhecidos na sessão/projeto; revalidar SoT apenas se drift/mudança normativa suspeita | Sempre obrigatória; leve só se ambiente já verificado e sem sinal de drift | caminho/comando/saída ou referência verificável ao boot prévio | Fluxo completo se SoT ausente, mismatch, ou contexto de projeto incerto |
| Classificação de autonomia A/B/C | Obrigatória em `F_IN` | Obrigatória em `F_IN` | Sempre obrigatória | classe registrada no envelope/resposta; `[LACUNA]` se incerta | Classe C, ambiguidade crítica ou dúvida => fluxo completo/bloqueio `F_SYN` |
| Restrições/gates aplicáveis (Classe C, DEC/ADR, estado formal, externo) | Verificar todas as guardas aplicáveis | Verificar guardas aplicáveis ao escopo; não pular C/externo/estado formal | Sempre obrigatória | guardas avaliadas, gate registrado, ou "não aplicável" com justificativa | Qualquer gate aplicável ou incerto => fluxo completo/bloqueio apropriado |
| Orçamento/contexto (C0-C6, P0-P2) | `F_CTX` completo com `context_pack` | Classificação rápida C0-C2 + preservação P0-P2; sem `context_pack` completo desnecessário | Sempre obrigatória; completa em C3+ ou quando budget incerto | `contexto_classe`, evidência crítica preservada; truncamento registrado se aplicado | C3+, budget incerto, truncamento de P0-P2 ou evidência insuficiente => fluxo completo |
| Plano/delegação formal | `F_PLAN` + `delegation_plan` quando aplicável | Omitir `delegation_plan` completo em C0-C1; em C2 apenas plano mínimo local | Condicional à complexidade/delegação | task graph/plano mínimo ou justificativa de execução direta | Delegação gerencial, multiagente, dependências ou C3+ => fluxo completo |
| Validação R1-R11 / evidência | `F_VAL` completo | `F_VAL` essencial: status válido, evidência para `done`, bloqueios/próxima ação para `blocked/partial` | Sempre obrigatória quando há subagente/entrega | Resumo do Subagente válido ou evidência local equivalente | Resumo inválido, evidência ausente/insuficiente => R11/redelegar 1x ou fluxo completo |
| Síntese `F_SYN` | Completa com dimensões | Compacta permitida em A/B simples sem mudança relevante de estado | Condicional; ver `fsm-orchestrator.md §5` | `status`, `evidencia`, `pendencias`, `proxima_acao` quando aplicável | Classe C, bloqueio, conflito, decisão/gate pendente => `F_SYN` completa |

**Regra de fallback:** incerteza, gate aplicável, conflito, evidência insuficiente ou falha de contrato força **fluxo completo** ou **bloqueio apropriado**. O fast-path nunca autoriza inferir aprovação humana, pular `F_VAL`, nem declarar `done` sem evidência verificável.

### 1.2 Cadência de Execução por Unidade (Progressive Disclosure + Ler-Editar-Verificar)

Entre `F_CTX → F_EXEC → F_VAL`, toda unidade de alteração (arquivo ou lote) deve seguir a cadência incremental:

1. **Inventariar (progressive disclosure):** delimitar escopo, arquivos afetados e SoTs aplicáveis sob demanda, sem carregar contexto integral desnecessário (`orcamento-contexto-adaptativo.md`).
2. **Ler antes de editar:** ler o arquivo-alvo, os SoTs canônicos pertinentes, as dependências diretas e os testes/validadores relevantes antes de qualquer escrita. **Proibido editar de memória.**
3. **Editar cirurgicamente:** aplicar alterações contíguas e localizadas, respeitando a ordem dependências/contratos antes de interface pública/documentação.
4. **Validar incrementalmente:** executar lint, contrato ou testes pertinentes por arquivo/lote antes de avançar para o próximo lote ou encerrar `F_VAL`.

### 1.3 Demandas iterativas (Estágio S / loop-spec)
- Demandas candidatas a loop iterativo (intenção “até passar”, “loop”, “rodar sozinho até”, “de madrugada”, etc.) exigem **Estágio S** antes de `F_EXEC` prolongado: produzir `docs/loops/<slug>-loop.md` via skill `loop-spec` e seguir `loop-spec-conventions.md`.
- Triagem F0: se não há iteração real, registrar prompt agendado em `F_SYN` (sem spec).
- Execução automatizada longa (Ralph/shell) é **fase posterior**; nesta etapa apenas especificação + protocolo de **voltas guiadas** no doc.
- `F_SYN` deve explicitar artefatos `file://`, estado (apenas spec ou terminal), métrica de saúde quando aplicável e `human_gate_status` se houver gate.

## 2. Transições e Atalhos

- `F_IN → F_CTX` (demanda A/B/C classificada) | `F_IN → F_SYN` (Classe C bloqueia avanço)
- `F_IN → F_IN` (ambígua/lacuna crítica → socrático curto máx. 2×3 perguntas / `ask_question` antes de avançar)
- `F_CTX → F_PLAN` (`context_pack` pronto) | `F_CTX → F_SYN` (`[LACUNA]` crítica bloqueante)
- `F_PLAN → F_ROUTE` (delegável) | `F_PLAN → F_EXEC` (execução local permitida)
- `F_ROUTE → F_EXEC` (`dispatch_plan` emitido) → `F_VAL` (resultado/timeout)
- `F_VAL → F_ROUTE` (resumo inválido → `redelegar_1x`) | `F_VAL → F_PLAN` (`partial/blocked` replanejável) | `F_VAL → F_SYN` (evidência suficiente, bloqueio escalado ou `fechado_por_orcamento` P9 §3.4)

## 3. Taxonomia de Falhas (`F_VAL`)

| Classe | Ação FSM | Limite |
|---|---|---|
| `flaky/ambiente` | Retry com diagnóstico | Até 3 novas tentativas além da inicial (total 4 tentativas) |
| `lógica` | 1ª falha: correção direcionada (`F_EXEC`/`F_PLAN`); 2ª falha lógica similar / retry cego: **PSIO** em `F_VAL` antes de §3.8 | Nunca retry cego; máx. 1 invocação PSIO/episódio |
| `degradado` | `F_SYN` com risco/limitação explícita | Declarar degradação |
| `crítico` | `F_SYN` escalado/bloqueado | Parar e escalar imediatamente |

### 3.0 Distinção de conceitos operacionais (D3/D4)

| Conceito | Definição | Contador/limite | Transição/efeito | Não confundir com |
|---|---|---|---|---|
| **Chamada de agente (dispatch)** | Uma invocação de subagente via `F_ROUTE → F_EXEC` para uma tarefa/dispatch. | Não é contador de falha por si; gera `exec_result`. | Pode produzir `resumo_subagente` válido, inválido, timeout ou ausência. | Retry técnico, replanejamento, redelegação R11. |
| **Retry técnico** | Nova tentativa da **mesma** tarefa/dispatch após falha transitória/degradada, com diagnóstico. | `retry_flaky_ambiente`: tentativa inicial = 1; máx. 4 tentativas totais (3 retries). Independente de R11 e skill/PSIO. | `F_VAL → F_ROUTE/F_EXEC` conforme diagnóstico; efeitos persistidos não revertidos (R7). | Correção lógica, PSIO, replanejamento, redelegação R11. |
| **Replanejamento** | Mudança de estratégia, decomposição, rota ou escopo técnico após `partial/blocked` replanejável ou decisão PSIO pivô. | Não consome contador de retry flaky nem R11; pode criar novo dispatch/tarefa. Mudança material de escopo/causa pode exigir novo `episode_id`. | `F_VAL → F_PLAN`; preservar rastreabilidade e refs de efeitos já persistidos. | Retry técnico (mesma estratégia), redelegação R11 (mesmo dispatch, contrato inválido). |
| **Ativação de skill** | Invocação de skill via `F_ROUTE → @general` com gatilho verificável (ex.: PSIO, critica-construciva). | `psio_ativacao` e `skill_ativacao`: máx. 1 invocação/episódio por tipo. Independente de R11 e retry flaky. | `G-H7/G-H8`; novo episódio exige novo `episode_id`. Saída da skill é evidência persistida. | Retry técnico, chamada normal de agente, redelegação R11. |
| **Redelegação por resumo inválido (R11)** | Reenvio do **mesmo dispatch** pedindo correção de resumo ausente/inválido R1-R10. | `redelegacao_resumo_invalido`: máx. 1 re-delegação; persistindo, escalar. Separada de retry flaky e ativação de skill. | `F_VAL → F_ROUTE`; não altera efeitos já persistidos (R7). | Retry técnico por falha de execução, replanejamento, ativação de skill. |
| **Teto agregado por episódio (P9)** | Orçamento agregado de eventos efetivados por `episode_id` (soma controlada de dispatch/retry/redelegação/replan/ativações/arbitragem). | `episode_budget_max=12` [PREMISSA]; warning >=80%; fechamento >=100%. Coexiste com contadores locais; **não** os substitui/consome/reseta/amplia. | Ao atingir max: `F_VAL → F_SYN` com `motivo_fechamento=fechado_por_orcamento` (§3.4). | Contadores locais D4/R11/PSIO/skill (soberanos), retry técnico isolado, gate Classe C. |

**Episódio e rastreabilidade:** `episode_id = "<scope_key>|<skill_or_flow>|<artifact_ref_or_hash>|<attempt_n>"` (§4.2). `attempt_n` é monotônico dentro do episódio. Novo `episode_id` é obrigatório para nova invocação de skill/PSIO no mesmo escopo lógico, nova submissão/gatilho verificável, ou mudança material de causa raiz/artefato. Retries técnicos flaky podem registrar `attempt_n` quando houver `episode_id`, mas não exigem novo episódio por si. Efeitos já persistidos (logs, artefatos, comandos, custos, decisões, evidências externas) nunca são revertidos implicitamente; R7 aplica-se a reentregas/redelegações.

**Evidência obrigatória de mudança de abordagem (`attempt_n >= 2`):** a partir da 2ª tentativa na mesma classe de falha ou episódio lógico, é obrigatório registrar `retry_hipotese` (hipótese alterada), `diferenca_vs_anterior` (diferença objetiva em relação à tentativa `N-1`) e referência verificável de evidência (`file:`/`cmd:`/`event:`/`mcp:`). Ausência ou `[LACUNA]` nesse conjunto **bloqueia o retry como cosmético** em `F_VAL` e força reclassificação, acionamento de `critica-construciva` (Modo Diagnóstico/PSIO, se `lógica`) ou escalonamento conforme D4.

### 3.1 Tabela de contadores (D4)

> Contadores são independentes salvo indicação explícita. "Tentativa inicial" conta como tentativa 1; "retry" é nova tentativa além da inicial. **Contadores locais abaixo permanecem intactos e soberanos** (precedência: local/G-H/Classe C > agregado). O teto agregado por episódio (P9, §3.4) **coexiste de forma aditiva** e **nunca** substitui, consome, reseta ou amplia estes contadores.

| tipo_evento | contador | valor_inicial | máximo | reset/episode_id | efeitos_persistidos | ação em exaustão |
|---|---|---:|---:|---|---|---|
| `retry_flaky_ambiente` | tentativas por tarefa/dispatch para falha flaky/ambiente | 1 (tentativa inicial) | 4 tentativas totais (3 retries) | reset ao mudar `scope_key` ou tarefa/dispatch; novo episódio não é obrigatório só por retry, mas registrar `attempt_n` quando houver `episode_id` | logs, artefatos, comandos, custos e efeitos externos já ocorridos **não** são revertidos; R7 | `blocked` ou `partial` com diagnóstico, evidência e próxima ação; escalar se sem alternativa segura |
| `falha_logica_correcao` | falhas lógicas similares na mesma tarefa/episódio | 0 | 1 correção direcionada antes de PSIO; 2ª falha similar/retry cego dispara PSIO | reset em novo `episode_id`/nova causa raiz comprovada; mesma causa = mesmo episódio lógico | correções/commits/artefatos já persistidos permanecem; registrar refs | acionar PSIO em `F_VAL` antes de §3.8; após PSIO, seguir decisão (refinar/pivô/bloquear) |
| `psio_ativacao` | invocações PSIO por episódio | 0 | 1 invocação/episódio | reset somente com novo `episode_id` | diagnóstico PSIO, refs e decisões persistidos | `blocked` + `[LACUNA]` ou escalar; não loopar PSIO no mesmo episódio |
| `skill_ativacao` | invocações de skill por episódio (ex.: `critica-construciva`) | 0 | 1 invocação/episódio | reset somente com novo `episode_id` | saída da skill e refs persistidas | bloquear repetição no mesmo `episode_id`; exigir novo episódio ou escalar (`G-H8`) |
| `redelegacao_resumo_invalido` | re-delegações R11 por dispatch/resumo | 0 | 1 re-delegação | reset por novo dispatch/tarefa; independente de retry_flaky e skill_ativacao | resumo inválido, logs e efeitos do subagente já persistidos; R7 | escalar ao usuário com evidência da falha de contrato; não tentar 3ª delegação |
| `reconciliacao_gestores` | ciclos de reconciliação PO/PM/TL por divergência | 0 | 1 ciclo antes de P4/P5/escalonamento | reset após decisão registrada/reconciliada com `decision_key` válida | handoffs, decisões e evidências persistidos | seguir `P4`/`P5` conforme FSM; escalar se persistir |

### 3.2 Protocolo de Reparo Semântico e Rollback (`F_VAL`)

Aplica-se quando uma mudança normativa ou técnica passa nos validadores estáticos (*lint verde*), mas introduz **regressão semântica**, contradição entre SoTs/prompts ou perda de invariante contratual:

1. **Detecção e classificação:** em `F_VAL`, classificar como falha `lógica` (ou `crítico` se violar segurança/gate Classe C) com evidência verificável (`file:`/`cmd:`/`episode_id`). **Proibido mascarar** a regressão com ajuste textual cosmético sem evidência.
2. **Reparo ou reversão rastreável:** optar explicitamente por:
   - **(a) Reparo com hipótese distinta:** registrar `retry_hipotese`, `diferenca_vs_anterior` e evidência antes de nova edição (`§3.1`); ou
   - **(b) Rollback por patch/diff rastreável:** reverter alterações locais ainda não commitadas via patch/diff documentado com refs (`file:`/`cmd:`/`episode_id`).
3. **Preservação de efeitos persistidos (R7) e gate Classe C:** efeitos já persistidos (logs, artefatos externos, commits, custos, decisões) nunca são revertidos implicitamente. **Não executar `git revert` automático:** commit, push ou reversão de histórico permanecem ações humanas / **Classe C** com gate explícito.

### 3.4 Teto agregado por episódio (P9)

> **Objetivo:** limitar custo agregado por episódio sem substituir controles locais. **Coexistência aditiva:** contadores locais D4/R11/PSIO permanecem intactos e soberanos (precedência: local/G-H/Classe C > agregado). P9 **nunca** substitui, consome, reseta ou amplia `retry_flaky_ambiente`, `retry_correcao_logica` (`falha_logica_correcao`), `redelegacao_resumo_invalido`, `psio_ativacao` ou `skill_ativacao`.

- **Identidade:** `episode_id` canônico existente (§4.2). `goal_key = hash/slug normalizado(objetivo+scope_key)` é **obrigatório** no envelope/episódio (normalização determinística; sem `goal_key` estável => `[LACUNA]` bloqueante para continuidade controlada).
- **Campos mínimos:** `episode_budget_events` (monotônico por `episode_id`), `episode_budget_max=12` [PREMISSA], `episode_budget_state` (`ok` <80% | `warning` >=80% e <100% | `fechado_por_orcamento` >=100%), `episode_budget_by_type` (opcional; quando ausente, mínimo obrigatório ainda é `events/max/state/motivo`).
- **Soma (+1 por evento lógico efetivado):** `dispatch` (novo dispatch efetivo `F_ROUTE->F_EXEC`), `retry` (tentativa adicional D4, não inicial), `redelegacao_r11` (redelegação R11 efetivada), `replan` (`F_VAL->F_PLAN` efetivo), `psio_ativacao`, `skill_ativacao`, `arbitragem_gh4` (dispatch efetivo ao arbiter por `G-H4/P4`).
- **Não soma:** leituras/análises `F_CTX`, `F_VAL` sem redispatch/replan/redelegação/ativação, `F_SYN`, perguntas socráticas/`question`/confirmações, boot checks, falha de pré-condição sem novo dispatch efetivo.
- **Idempotência/contagem:** 1 evento efetivado = 1 tipo. `retry` inclui o redispatch técnico (não soma `+dispatch` separado). `replan` conta no momento do replan efetivo; o dispatch subsequente conta quando efetivado. `arbitragem_gh4` substitui dispatch genérico naquele evento.
- **Efetivação (fail-closed):** conta somente quando transição/ação foi efetivada após gates/pré-condições; bloqueio prévio não soma. Replan conta somente em `F_VAL->F_PLAN` efetivo (não abortado/vetado). Em incerteza de persistência/contagem, tratar como potencialmente contabilizado e registrar `[LACUNA]` com evidência (fail-closed).
- **Fechamento (>=100%):** proibido iniciar novo `dispatch`/`retry`/`redelegacao_r11`/`replan`/`psio_ativacao`/`skill_ativacao`/`arbitragem_gh4` no mesmo `episode_id`; transição obrigatória a `F_SYN` com `status=blocked|partial`, `motivo_fechamento=fechado_por_orcamento`, evidência (`episode_id`, `events/max`, `by_type` opcional, snapshot dos contadores locais, refs), `proxima_acao` (A: encerrar/aceitar parcial **ou** B: novo `episode_id`) e `human_gate_required=yes` para B.
- **Anti-bypass (mesmo `goal_key` após fechamento):** continuar somente com **novo `episode_id`** + **mudança material objetiva** + evidência/ref + gate humano. Mudança material objetiva (ao menos uma): (a) causa raiz diferente com evidência nova; (b) artefato-base/alvo diferente; (c) escopo/tarefa diferente; (d) estratégia diferente com `retry_hipotese` + `diferenca_vs_anterior` + evidência objetiva + ref à falha anterior. Sem evidência objetiva verificável => `[LACUNA]` bloqueante (não abrir novo episódio para bypass).
- **Persistência (nota de implementação):** contador append-only/atômico por `episode_id`; não recalcular por inferência opaca. Registrar refs de atualização quando disponíveis (`file:`/`cmd:`/`event:`/`mcp:`).

## 4. Dimensões Ortogonais, Chaves e Guardas (`F_VAL`)

### 4.1 Dimensões ortogonais (dispatch/tarefa/episódio)

```text
work_status:       proposed | planned | ready | executing | validating | done | partial | blocked | reconciling
decision_status:   not_required | pending | recorded | superseded
evidence_status:   missing | current | stale | conflicting
human_gate_status: not_required | pending | recorded | rejected   # gate operacional no fluxo
value_acceptance:  not_applicable | pending | accepted | rejected  # SOMENTE PO/DEC Classe C; nunca inferido
```

- **Regra semântica:** `human_gate_status=recorded` **não** implica `value_acceptance=accepted` nem `approved` PO. `reconciling` é dimensão tratada dentro de `F_VAL` (não criar estado `F_RECON`).
- **Refs observáveis (`tipo:valor`):** tipos mínimos `file:`, `cmd:`, `event:`, `mcp:`. Sem identificador verificável, usar `[LACUNA]`.

### 4.2 Chaves de rastreabilidade

- `scope_key: "<projeto>|<task_or_dispatch>|<artifact_or_contract_ref>"`
- `decision_key: "<scope_key>|<decision_topic>|<version_or_hash>"`
- `episode_id: "<scope_key>|<skill_or_flow>|<artifact_ref_or_hash>|<attempt_n>"` (`attempt_n` monotônico; `timestamp` isolado não basta).
- **Reuso de decisão:** apenas no contexto corrente ou via ref persistente verificável (board/MCP/projeto) para a mesma `decision_key`. Sem persistência verificável ou sem chave estável: `[LACUNA]`, sem dedupe automático.

### 4.3 Guardas normativas (`F_VAL`)

| Guarda | Condição | Resultado |
|---|---|---|
| `G-H1` | Decisão registrada, sem execução | Não promover `work_status`; reportar separado |
| `G-H2` | Execução concluída, gate/aceite pendente | `work_status=done` possível; `human_gate_status=pending`; não inferir aceite |
| `G-H3` | Evidência `missing`/`stale`/`conflicting` | Bloquear `done`; `blocked`/`partial` ou `reconciling` |
| `G-H4` | Conflito material entre fontes | `work_status=reconciling`, `evidence_status=conflicting`; `F_VAL` escalona/bloqueia sem escolha silenciosa; `F_SYN` lista fontes/valores, `conflict_owner` (ou `[LACUNA]`) e ação binária; orchestrator pode despachar `arbiter` para mediação/recomendação rastreável, decisão humana permanece explícita |
| `G-H5` | Mesma `decision_key` válida (contexto/ref) | Reusar decisão; não re-perguntar |
| `G-H6` | `decision_key` versão diferente ou ausente | Não reusar; `[LACUNA]` se instável |
| `G-H7` | Skill sem gatilho verificável | Não ativar |
| `G-H8` | Repetição de skill no mesmo `episode_id` | Bloquear loop; exigir novo episódio ou escalar |
| `G-H9` | Resumo subagente inválido | R11: re-delegar 1×; persistindo, escalar |
| `G-H10` | Classe C | Parar antes de ação irreversível com opções/impacto/rollback/evidência |

### 4.4 Precedência normativa e ativação de skills (`P0` > `P1` > `P2` > `P3` > `P4` > `P5`)

1. **`P0` Crítico/segurança/dado sensível:** bloquear e escalar (`F_SYN`); proibido continuar ou enviar dados sensíveis a consulta externa.
2. **`P1` Gate Classe C / autoridade pendente:** parar com opções/impacto/rollback/evidência.
3. **`P2` Contexto excede janela local (sem 2ª falha lógica):** §3.8 consulta externa sanitizada e confirmada → validar localmente.
4. **`P3` 2ª falha lógica / retry cego (contexto ok):** ativar `critica-construciva` (Modo Diagnóstico/PSIO, `$AGENTS_SKILLS_HOME/critica-construciva/SKILL.md`) via `F_ROUTE → @general` antes de §3.8 (`Refinamento permitido` → `F_EXEC`; `Pivô obrigatório` → `F_PLAN`; `DIAGNÓSTICO BLOQUEADO` → `blocked` + `[LACUNA]`). Se contexto excedido + 2ª falha, tentar PSIO com contexto mínimo/sanitizado antes de §3.8. Após PSIO, se o bloqueio persistir e houver gatilho verificável/opt-in, `debugger-debate` (`$AGENTS_SKILLS_HOME/debugger-debate/SKILL.md`) pode ser escalonamento controlado pós-PSIO (P3, G-H8, `episode_id`, custo visível, P0 preservado), sem precedência acima de PSIO; nunca automático.
5. **`P4` Divergência entre gestores:** handoff/reconciliação (1 ciclo); orchestrator pode despachar `arbiter` como mediador opcional para produzir recomendação rastreável antes de §3.8/escalonamento humano; persistindo, §3.8 e depois escala humana.
6. **`P5` Consulta externa (§3.8):** último recurso após PSIO ou por `P2`/`P4`; saída externa é não confiável até validação local.
   - Saída externa deve ser rotulada `externa_nao_validada` até checagem local (`file:`/`cmd:`/`test:`); após validação, `confirmada_localmente` com refs. Nunca aplicar patch direto de conteúdo externo sem validação.
   - **Consulta externa não possível (lacuna obrigatória, sem retry cego/loop):** se `browse` indisponível/sem conexão E `kimi-webbridge` indisponível/bloqueado, registrar lacuna explícita: `motivo`, `transport_attempted`/`transport_selected`, `preflight_snapshot` raw + bound, `nextStep` acionável, `evidence_paths`, `transport_state=BLOCKED`; registrar evento EXT v1 `blocked` quando houver EXT_ID/preflight (`transport:null`, `transport_handle:null`, `transport_state` não vazio — decisão C / schema v1). Fingerprint real observado ou lacuna explícita (`lacuna:no-target-page-opened-preflight-blocked` quando aplicável; nunca placeholder). Rerun canônico (mesmo EXT_ID + mesmo pacote sanitizado/`PKG`/`SHA256`): `preflight -> gate/sanitização -> send (com confirmação) -> capture -> append real` via `append-ext-registry-v1.py` (dry-run só teste); novo estado de lifecycle = `revision+1` + novo `event_id`. Decisão local permanece `[LACUNA]`/bloqueio honesto.
- **`critica-construciva`:** ativada apenas com gatilho verificável via `F_ROUTE → @general` (`$AGENTS_SKILLS_HOME/critica-construciva/SKILL.md`), máx. 1 invocação/episódio (nova submissão = novo `episode_id`), máx. 5 fraquezas, sem fabricar lacuna.

## 5. Template `F_SYN` (Resposta Final)

```markdown
## Estado FSM
- estado_final: F_SYN
- decisao_fsm: aceitar | escalar | parcial | bloqueado
- classe_autonomia: A | B | C

## Dimensões
- Decidido: <não requerida/pendente/registrada/superseded; ref>
- Executado: <proposed/planned/ready/executing/validating/done/partial/blocked/reconciling; ref>
- Evidência: <missing/current/stale/conflicting; refs>
- Aceite/Gate humano: <não requerido/pendente/registrado/rejeitado; nunca inferir approved PO>

## Resultado
- status: done | blocked | partial
- evidencia: [refs verificáveis tipo:valor ou [LACUNA]]
- pendencias: [decisões/itens abertos]
- riscos: [riscos residuais]
- proxima_acao: [ação objetiva; obrigatória se blocked/partial]
- Sua ação: [somente se necessária; omitir se não houver]
```

- **Emissão de event log (fail-open):** em `F_SYN`, emitir `python3 scripts/emit-fsyn-event.py --event-type fsyn --status <status> --scope-key <scope_key>` (delega a `append-event-log.py`). Falha de append vira aviso em stderr e **nunca** bloqueia a resposta; não registrar segredos.
- **Conflito (`G-H4`):** incluir `Fontes em conflito: ...` e `Responsável pela resolução: ...` (ou `[LACUNA]`).
- **Modo compacto:** permitido em Classe A/B simples sem mudança relevante de estado (sem criação/fechamento de dispatch, bloqueio, conflito, pedido de decisão, ativação de skill ou gate pendente), preservando `status`, `evidencia`, `pendencias` e `proxima_acao` quando aplicável. Modo completo obrigatório em Classe C, bloqueio, conflito, pedido de decisão ou conclusão com gate pendente. **Fast-path C0-C2** pode usar modo compacto somente quando critérios de `orcamento-contexto-adaptativo.md §3.1` forem satisfeitos; `G-H1..G-H10` permanecem aplicáveis.
