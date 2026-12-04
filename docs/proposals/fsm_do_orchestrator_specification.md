# FSM do Orchestrator (`F_IN..F_SYN`)
Status: proposal-quarantined


> **DOCUMENTO NÃO NORMATIVO — PROPOSTA/ VISÃO**
> Este documento descreve uma visão compatível, não regras canônicas de runtime. Os estados, gates, R1-R11 e contadores vigentes são definidos pelos SoTs relativos em [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md), [`../references/autonomia-e-estados.md`](../references/autonomia-e-estados.md) e [`../references/contrato-resumo-subagentes.md`](../references/contrato-resumo-subagentes.md). A telemetria é opcional, descritiva e read-only.

> **Papel desta visão:** descrição não normativa de uma possível extensão read-only de telemetria. A máquina de estados e os contadores operacionais vigentes continuam canônicos nos SoTs indicados nesta matriz; esta proposta não altera `F_IN..F_SYN` nem cria estados ou gates executáveis.

## 0. Matriz de canonicidade (Fase 1)

| Contrato | Fonte canônica (SoT) | Papel deste arquivo / outros | Regra de uso |
|---|---|---|---|
| Autonomia A/B/C e taxonomia de falhas | [`autonomia-e-estados.md`](../references/autonomia-e-estados.md) | `orchestrator-agent.md` resume; `fsm-orchestrator.md` aplica guardas/transições; `docs/ARCHITECTURE.md` é visão geral | Em dúvida, classe mais restritiva + `[LACUNA]`. Não duplicar regras normativas fora do SoT. |
| Contexto, C0-C6, P0-P5, truncamento, evidência crítica | [`orcamento-contexto-adaptativo.md`](../references/orcamento-contexto-adaptativo.md) | `fsm-orchestrator.md` consome budget/fast-path; `orchestrator-agent.md` resume; `docs/ARCHITECTURE.md` é visão geral | Budget/truncamento seguem o SoT; este arquivo não redefine classes C0-C6 nem P0-P5. |
| Boot completo vs leve (fast-path) | [`fsm-orchestrator.md`](../references/fsm-orchestrator.md) §1.1 (esta matriz) | `orcamento-contexto-adaptativo.md §3.1` define critérios de elegibilidade de contexto/classe; `orchestrator-agent.md` e `docs/ARCHITECTURE.md` apontam para cá | Fast-path reduz overhead, mas não dispensa A/B/C, restrições aplicáveis, gates e evidência. Incerteza/gate/evidência insuficiente => fluxo completo ou bloqueio. |
| Delegação, `delegation_plan`, `mission_contract`, board | [`delegacao-e-board.md`](../references/delegacao-e-board.md) | `orchestrator-agent.md`/FSM referenciam; `docs/ARCHITECTURE.md` é visão geral | Não inventar campos obrigatórios; `expected_evidence` e WIP seguem SoT. |
| Resumo do Subagente (R1-R11) | [`contrato-resumo-subagentes.md`](../references/contrato-resumo-subagentes.md) | FSM `F_VAL`/`F_SYN` consomem; `orchestrator-agent.md` resume | Resumo inválido => R11. `done` != `completed` != `approved`. |
| FSM `F_IN..F_SYN`, guardas G-H1..G-H10, precedência P0..P5 | [`fsm-orchestrator.md`](../references/fsm-orchestrator.md) (este arquivo) | `orchestrator-agent.md §3.9` é resumo normativo curto; `docs/ARCHITECTURE.md` é navegação/visão geral | Detalhe operacional da FSM vive aqui; prompt/ARCHITECTURE não devem divergir. |

## 1. Contratos por Estado

| Estado | Input | Output | Guard / Regra | SoT |
|---|---|---|---|---|
| `F_IN` | Pedido, ambiente, regras do projeto | `envelope {objetivo, classe_autonomia:A\|B\|C, restricoes[], trilha, bloqueio_classe_c?, skill_activation?, human_gate_required?, scope_key?}` | A/B executa sem microconfirmação; C para com opções/impacto/rollback/evidência; validação de entrada conforme contrato/SoT aplicável; entrada inválida/ambígua => `[LACUNA]` ou clarificação | `autonomia-e-estados.md`, `orchestrator-agent.md §1,§3.0` |
| `F_CTX` | `envelope`, arquivos/IDs, telemetria | `context_pack {context_budget{class:C0-C6, max_input_tokens_est, max_output_tokens_est}, prioridade_p0_p2[], plano_truncamento, itens_omitidos[], lacunas[], decision_refs[], evidence_refs[], scope_key?}` | Nunca truncar P0-P2 silenciosamente; registrar omissões e refs de decisão/evidência | `orcamento-contexto-adaptativo.md` |
| `F_PLAN` | `context_pack`, domínio, dependências | `task_graph {complexidade:trivial\|media\|alta, tarefas[], dependencias[], estrategia:serial\|paralelo, wip_por_agente=1, delegation_plan?, skill_episode?}` | `trivial`: execução direta/fast-path; `media`: plano 3–12 passos; `alta`: plano formal + aprovação explícita antes de `F_ROUTE`. WIP/lotes/paralelismo: SoT [`delegacao-e-board.md §4`](../references/delegacao-e-board.md) (D3). Máx. 1 invocação/episódio para skill/PSIO (contadores §3.1). | `delegacao-e-board.md §4`, `orchestrator-agent.md §3.3-3.4` |
| `F_ROUTE` | `task_graph`, catálogo, budget | `dispatch_plan {tarefa_id, agente, prompt_minimo, paths_ids[], timeout, evidencia_esperada[], skill_path?, episode_id?, context_budget?}` | Especialista antes de `@general`; quando `skill_path` conhecido, despachar direto para `@general` (`@skill-library-manager` apenas para descoberta) | `orchestrator-agent.md §2,§4`, `delegacao-e-board.md` |
| `F_EXEC` | `dispatch_plan` | `exec_result {status_bruto, artefatos[], logs[], latencia_ms?, timeout:bool, domain_output?, resumo_subagente?}` | Timeouts: leitura `10s`, análise `60s`, testes/build `300s`; timeout → `partial`/`blocked` | `orchestrator-agent.md §2` |
| `F_VAL` | `exec_result`, contrato R1–R11 | `validation_decision {decisao:aceitar\|redelegar_1x\|escalar\|continuar\|replanejar\|bloquear, motivo, classe_falha?, guardrail?, next_state?, acao_pendente?}` | Resumo inválido → re-delegar **1×**, persistindo → escalar; `done` exige evidência; aplicar guardas `G-H1..G-H10`; `work_status=reconciling` tratado aqui (sem `F_RECON`). | `contrato-resumo-subagentes.md`, `orchestrator-agent.md §3.1,§3.7` |
| `F_META_EVAL` (proposta read-only; não é estado operacional vigente) | `validation_decision` de `F_VAL`, telemetria opcional verificável | `meta_telemetry {episode_key, counters, iep_descriptive?, meta_cause?, evidence_refs, lacunas[]}` | Após `F_VAL`, observa sem alterar R1-R11 ou gates; sempre segue para `F_SYN`. | [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md), [`../references/contrato-resumo-subagentes.md`](../references/contrato-resumo-subagentes.md) |
| `F_SYN` | `validation_decision`, evidências, pendências | `resposta_final {status, dimensoes, evidencia, riscos, proxima_acao, sua_acao?}` | `done` ≠ `completed` ≠ `approved`; `human_gate_status=recorded` ≠ `value_acceptance=accepted`; nunca inferir aprovação humana | `contrato-resumo-subagentes.md`, `autonomia-e-estados.md` |

### 1.1 Boot completo vs leve (fast-path) — matriz canônica

> **SoT desta matriz:** este arquivo (§1.1). Critérios de elegibilidade de contexto/classe: `orcamento-contexto-adaptativo.md §3.1`. O fast-path reduz overhead, mas **não** dispensa classificação de autonomia, restrições aplicáveis, gates e evidência.

**Pré-condições de fast-path (todas obrigatórias):** classe C0-C2; sem gate Classe C; sem ambiguidade semântica crítica; sem conflito `G-H4`; sem envio externo/web bridge; sem alteração de estado formal (`approved/accepted/completed`) nem decisão DEC/ADR; evidência verificável disponível ou obtível localmente. Se qualquer pré-condição falhar, usar fluxo completo.

| verificação | completa | leve | condição | evidência | fallback |
|---|---|---|---|---|---|
| Ambiente/boot base (AGENTS, skills, SoTs) | Executar boot §1 `orchestrator-agent.md` completo | Confirmar pré-requisitos mínimos já conhecidos na sessão/projeto; revalidar SoT apenas se drift/mudança normativa suspeita | Sempre obrigatória; leve só se ambiente já verificado e sem sinal de drift | caminho/comando/saída ou referência verificável ao boot prévio | Fluxo completo se SoT ausente, mismatch, ou contexto de projeto incerto |
| Classificação de autonomia A/B/C | Obrigatória em `F_IN` | Obrigatória em `F_IN` | Sempre obrigatória | classe registrada no envelope/resposta; `[LACUNA]` se incerta | Classe C, ambiguidade crítica ou dúvida => fluxo completo/bloqueio `F_SYN` |
| Restrições/gates aplicáveis (Classe C, DEC/ADR, estado formal, externo) | Verificar todas as guardas aplicáveis | Verificar guardas aplicáveis ao escopo; não pular C/externo/estado formal | Sempre obrigatória | guardas avaliadas, gate registrado, ou "não aplicável" com justificativa | Qualquer gate aplicável ou incerto => fluxo completo/bloqueio apropriado |
| Orçamento/contexto (C0-C6, P0-P2) | `F_CTX` completo com `context_pack` | Classificação rápida C0-C2 + preservação P0-P2; sem `context_pack` completo desnecessário | Sempre obrigatória; completa em C3+ ou quando budget incerto | `contexto_classe`, evidência crítica preservada; truncamento registrado se applied | C3+, budget incerto, truncamento de P0-P2 ou evidência insuficiente => fluxo completo |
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

## 2. Transições e Atalhos

- `F_IN → F_CTX` (demanda A/B/C classificada) | `F_IN → F_SYN` (Classe C bloqueia avanço)
- `F_IN → F_IN` (ambígua/lacuna crítica → socrático curto)
- `F_CTX → F_PLAN` (`context_pack` pronto) | `F_CTX → F_SYN` (`[LACUNA]` crítica)
- `F_PLAN → F_ROUTE` (delegável) | `F_PLAN → F_EXEC` (execução local)
- `F_ROUTE → F_EXEC` (`dispatch_plan`) → `F_VAL`
- `F_VAL → F_ROUTE` (resumo inválido, re-delegação R11 uma vez) | `F_VAL → F_PLAN` (replanejamento permitido) | `F_VAL → F_META_EVAL` (gate R1-R11 finalizado)
- `F_META_EVAL → F_SYN` (extensão proposta, telemetria opcional e read-only; não altera a FSM canônica vigente).

Os estados humanos, A/B/C e R1-R11 permanecem definidos nos SoTs. Telemetria não cria novo estado terminal nem altera a saída canônica `done|blocked|partial`.

## 3. Taxonomia operacional de Falhas (`F_VAL`)

| Classe | Ação FSM | Limite |
|---|---|---|
| `flaky/ambiente` | Retry com diagnóstico | Até 3 novas tentativas além da inicial (total 4 tentativas) |
| `lógica` | 1ª falha: correção direcionada (`F_EXEC`/`F_PLAN`); 2ª falha lógica similar / retry cego: **PSIO** em `F_VAL` antes de §3.8 | Nunca retry cego; máx. 1 invocação PSIO/episódio |
| `degradado` | `F_SYN` com risco/limitação explícita | Declarar degradação |
| `crítico` | `F_SYN` escalado/bloqueado | Parar e escalar imediatamente |

### 3.1 Telemetria Read-only após `F_VAL`

**Entrada explícita:** `validation_decision`, `status`, evidência, `scope_key`, `episode_id`, referências `file:|cmd:|event:|mcp:` e contadores brutos:

- `logical_corrections`: correções lógicas efetivadas no mesmo episódio/causa confirmada;
- `flaky_environment_retries`: novas tentativas de falha flaky/ambiente além da inicial;
- `r11_redelegations`: re-delegação por resumo ausente/inválido, separada de retry técnico;
- `skill_activations`: invocações de skill/PSIO no episódio, contadas por tipo.

**Saída explícita:** `meta_telemetry {episode_key, counters, iep_descriptive?, meta_cause?, evidence_refs, lacunas[]}`. `meta_cause` usa exclusivamente namespace `meta.cause.*` e é diferente da taxonomia operacional D4. Causa meta não substitui, infere ou aciona D4.

**IEP descritivo:** quando retido, $IEP=clamp(0,1,1-N_{logical_corrections}\times0.33)$. O limiar `0.95` não é operacional neste documento: não bloqueia, não aprova e não muda estado. Reportar contadores brutos; não somar contadores heterogêneos. Limitações: IEP mede correções lógicas; não mede flaky, R11 ou skills.

**Contagem auditable e reset:** `scope_key` identifica projeto/tarefa/artefato; `episode_id` identifica fluxo/artefato/tentativa. Correções lógicas resetam em novo episódio ou causa confirmada. Retries flaky resetam ao mudar tarefa/dispatch. R11 reseta em novo dispatch. Ativações de skill resetam em novo episódio. Cada registro deve guardar referências de evidência; sem evidência, usar `[LACUNA]`.

**Dados ausentes/inválidos:** ausência, tipo inválido ou referência não verificável gera `[LACUNA]`. Telemetria não altera status, R1-R11, gates humanos, retries, prompts ou `F_SYN`; falta de telemetria não permite sucesso inferido.

**Cenários concretos:**
- T1 — sem reparo: entrada `logical=0`, `flaky=0`, `R11=0`, `skill=0`, evidência válida e resumo `done`; saída mantém `done`, IEP=`1.00`, sem escrita de prompt.
- T2 — um reparo e contadores independentes: `logical=1`, `flaky=2`, `R11=0`, `skill=1`; a entrega decide `done|partial|blocked` pela evidência/R1-R11, não pela telemetria; IEP descritivo=`0.67`; os quatro contadores permanecem separados.
- T3 — telemetria ausente: resumo R1-R11 válido, evidência suficiente; mantém `done` e acrescenta `[LACUNA]` em metadados; não infere sucesso adicional.
- T4 — telemetria inválida: `logical_corrections="um"`; campos inválidos ficam `[LACUNA]`, o status é decidido somente pela validação operacional e permanece em {done,blocked,partial}.
- T5 — prova de não influência: o campo meta afirma 99 correções, mas R1-R11 estão válidos e há evidência; resultado é `done`; não há alteração de estado, gate, prompt ou arquivo.
### 3.3 Tabela de contadores (D4)

> Contadores são independentes salvo indicação explícita. "Tentativa inicial" conta como tentativa 1; "retry" é nova tentativa além da inicial.

| tipo_evento | contador | valor_inicial | máximo | reset/episode_id | efeitos_persistidos | ação em exaustão |
|---|---|---:|---:|---|---|---|
| `retry_flaky_ambiente` | tentativas por tarefa/dispatch para falha flaky/ambiente | 1 (tentativa inicial) | 4 tentativas totais (3 retries) | reset ao mudar `scope_key` ou tarefa/dispatch; novo episódio não é obrigatório só por retry, mas registrar `attempt_n` quando houver `episode_id` | logs, artefatos, comandos, custos e efeitos externos já ocorridos **não** são revertidos; R7 | `blocked` ou `partial` com diagnóstico, evidência e próxima ação; escalar se sem alternativa segura |
| `falha_logica_correcao` | falhas lógicas similares na mesma tarefa/episódio | 0 | 1 correção direcionada antes de PSIO; 2ª falha similar/retry cego dispara PSIO | reset em novo `episode_id`/nova causa raiz comprovada; mesma causa = mesmo episódio lógico | correções/commits/artefatos já persistidos permanecem; registrar refs | acionar PSIO em `F_VAL` antes de §3.8; após PSIO, seguir decisão (refinar/pivô/bloquear) |
| `psio_ativacao` | invocações PSIO por episódio | 0 | 1 invocação/episódio | reset somente com novo `episode_id` | diagnóstico PSIO, refs e decisões persistidos | `blocked` + `[LACUNA]` ou escalar; não loopar PSIO no mesmo episódio |
| `skill_ativacao` | invocações de skill por episódio (ex.: `critica-construtiva`) | 0 | 1 invocação/episódio | reset somente com novo `episode_id` | saída da skill e refs persistidas | bloquear repetição no mesmo `episode_id`; exigir novo episódio ou escalar (`G-H8`) |
| `redelegacao_resumo_invalido` | re-delegações R11 por dispatch/resumo | 0 | 1 re-delegação | reset por novo dispatch/tarefa; independente de retry_flaky e skill_ativacao | resumo inválido, logs e efeitos do subagente já persistidos; R7 | escalar ao usuário com evidência da falha de contrato; não tentar 3ª delegação |
| `reconciliacao_gestores` | ciclos de reconciliação PO/PM/TL por divergência | 0 | 1 ciclo antes de P4/P5/escalonamento | reset após decisão registrada/reconciliada com `decision_key` válida | handoffs, decisões e evidências persistidos | seguir `P4`/`P5` conforme FSM; escalar se persistir |

---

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
| `G-H4` | Conflito material entre fontes | `work_status=reconciling`, `evidence_status=conflicting`; `F_VAL` escalona/bloqueia sem escolha silenciosa; `F_SYN` lista fontes/valores, `conflict_owner` (ou `[LACUNA]`) e ação binária |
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
4. **`P3` 2ª falha lógica / retry cego (contexto ok):** ativar `critica-construciva` (Modo Diagnóstico/PSIO, `$AGENTS_SKILLS_HOME/critica-construciva/SKILL.md`) via `F_ROUTE → @general` antes de §3.8 (`Refinamento permitido` → `F_EXEC`; `Pivô obrigatório` → `F_PLAN`; `DIAGNÓSTICO BLOQUEADO` → `blocked` + `[LACUNA]`). Se contexto excedido + 2ª falha, tentar PSIO com contexto mínimo/sanitizado antes de §3.8.
5. **`P4` Divergência entre gestores:** handoff/reconciliação (1 ciclo); persistindo, §3.8 e depois escala humana.
6. **`P5` Consulta externa (§3.8):** último recurso após PSIO ou por `P2`/`P4`; saída externa é não confiável até validação local.
   - Saída externa deve ser rotulada `externa_nao_validada` até checagem local (`file:`/`cmd:`/`test:`); após validação, `confirmada_localmente` com refs. Nunca aplicar patch direto de conteúdo externo sem validação.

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
