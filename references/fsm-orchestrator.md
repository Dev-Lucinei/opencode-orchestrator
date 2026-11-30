# FSM do Orchestrator (`F_IN..F_SYN`)

> **Papel:** Referência operacional sob demanda para a Máquina de Estados de Orquestração (`orchestrator-agent.md §3.9`). **Não redefine** os SoTs canônicos (`autonomia-e-estados.md`, `orcamento-contexto-adaptativo.md`, `delegacao-e-board.md`, `contrato-resumo-subagentes.md`). Em caso de conflito, prevalece o SoT e registra-se `[LACUNA]`.

## 1. Contratos por Estado

| Estado | Input | Output | Guard / Regra | SoT |
|---|---|---|---|---|
| `F_IN` | Pedido, ambiente, regras do projeto | `envelope {objetivo, classe_autonomia:A\|B\|C, restricoes[], trilha, bloqueio_classe_c?, skill_activation?, human_gate_required?, scope_key?}` | A/B executa sem microconfirmação; C para com opções/impacto/rollback/evidência | `autonomia-e-estados.md`, `orchestrator-agent.md §1,§3.0` |
| `F_CTX` | `envelope`, arquivos/IDs, telemetria | `context_pack {context_budget{class:C0-C6, max_input_tokens_est, max_output_tokens_est}, prioridade_p0_p2[], plano_truncamento, itens_omitidos[], lacunas[], decision_refs[], evidence_refs[], scope_key?}` | Nunca truncar P0-P2 silenciosamente; registrar omissões e refs de decisão/evidência | `orcamento-contexto-adaptativo.md` |
| `F_PLAN` | `context_pack`, domínio, dependências | `task_graph {complexidade:trivial\|media\|alta, tarefas[], dependencias[], estrategia:serial\|paralelo, wip_por_agente=1, delegation_plan?, skill_episode?}` | `trivial`: execução direta/fast-path; `media`: plano 3–12 passos; `alta`: plano formal + aprovação explícita antes de `F_ROUTE`. WIP=1/subagente; paralelo só 3–5 independentes sem arquivos em comum; máx. 1 invocação/episódio | `delegacao-e-board.md`, `orchestrator-agent.md §3.3-3.4` |
| `F_ROUTE` | `task_graph`, catálogo, budget | `dispatch_plan {tarefa_id, agente, prompt_minimo, paths_ids[], timeout, evidencia_esperada[], skill_path?, episode_id?, context_budget?}` | Especialista antes de `@general`; quando `skill_path` conhecido, despachar direto para `@general` (`@skill-library-manager` apenas para descoberta) | `orchestrator-agent.md §2,§4`, `delegacao-e-board.md` |
| `F_EXEC` | `dispatch_plan` | `exec_result {status_bruto, artefatos[], logs[], latencia_ms?, timeout:bool, domain_output?, resumo_subagente?}` | Timeouts: leitura `10s`, análise `60s`, testes/build `300s`; timeout → `partial`/`blocked` | `orchestrator-agent.md §2` |
| `F_VAL` | `exec_result`, contrato R1–R11 | `validation_decision {decisao:aceitar\|redelegar_1x\|escalar\|continuar\|replanejar\|bloquear, motivo, classe_falha?, guardrail?, next_state?, acao_pendente?}` | Resumo inválido → re-delegar **1×**, persistindo → escalar; `done` exige evidência; aplicar guardas `G-H1..G-H10`; `work_status=reconciling` tratado aqui (sem `F_RECON`) | `contrato-resumo-subagentes.md`, `orchestrator-agent.md §3.1,§3.7` |
| `F_SYN` | `validation_decision`, evidências, pendências | `resposta_final {status, dimensoes, evidencia, riscos, proxima_acao, sua_acao?}` | `done` ≠ `completed` ≠ `approved`; `human_gate_status=recorded` ≠ `value_acceptance=accepted`; nunca inferir aprovação humana | `contrato-resumo-subagentes.md`, `autonomia-e-estados.md` |

## 2. Transições e Atalhos

- `F_IN → F_CTX` (demanda A/B/C classificada) | `F_IN → F_SYN` (Classe C bloqueia avanço)
- `F_IN → F_IN` (ambígua/lacuna crítica → socrático curto máx. 2×3 perguntas / `ask_question` antes de avançar)
- `F_CTX → F_PLAN` (`context_pack` pronto) | `F_CTX → F_SYN` (`[LACUNA]` crítica bloqueante)
- `F_PLAN → F_ROUTE` (delegável) | `F_PLAN → F_EXEC` (execução local permitida)
- `F_ROUTE → F_EXEC` (`dispatch_plan` emitido) → `F_VAL` (resultado/timeout)
- `F_VAL → F_ROUTE` (resumo inválido → `redelegar_1x`) | `F_VAL → F_PLAN` (`partial/blocked` replanejável) | `F_VAL → F_SYN` (evidência suficiente ou bloqueio escalado)

## 3. Taxonomia de Falhas (`F_VAL`)

| Classe | Ação FSM | Limite |
|---|---|---|
| `flaky/ambiente` | Retry com diagnóstico | Até 3 retries |
| `lógica` | 1ª falha: correção direcionada (`F_EXEC`/`F_PLAN`); 2ª falha / retry cego: **PSIO** em `F_VAL` antes de §3.8 | Nunca retry cego; máx. 1 invocação/episódio |
| `degradado` | `F_SYN` com risco/limitação explícita | Declarar degradação |
| `crítico` | `F_SYN` escalado/bloqueado | Parar e escalar imediatamente |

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
4. **`P3` 2ª falha lógica / retry cego (contexto ok):** ativar `psio-diagnostico-iterativo` (`$AGENTS_SKILLS_HOME/psio-diagnostico-iterativo/SKILL.md`) via `F_ROUTE → @general` antes de §3.8 (`Refinamento permitido` → `F_EXEC`; `Pivô obrigatório` → `F_PLAN`; `DIAGNÓSTICO BLOQUEADO` → `blocked` + `[LACUNA]`). Se contexto excedido + 2ª falha, tentar PSIO com contexto mínimo/sanitizado antes de §3.8.
5. **`P4` Divergência entre gestores:** handoff/reconciliação (1 ciclo); persistindo, §3.8 e depois escala humana.
6. **`P5` Consulta externa (§3.8):** último recurso após PSIO ou por `P2`/`P4`; saída externa é não confiável até validação local.
   - Saída externa deve ser rotulada `externa_nao_validada` até checagem local (`file:`/`cmd:`/`test:`); após validação, `confirmada_localmente` com refs. Nunca aplicar patch direto de conteúdo externo sem validação.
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

- **Conflito (`G-H4`):** incluir `Fontes em conflito: ...` e `Responsável pela resolução: ...` (ou `[LACUNA]`).
- **Modo compacto:** permitido em Classe A/B simples sem mudança relevante de estado (sem criação/fechamento de dispatch, bloqueio, conflito, pedido de decisão, ativação de skill ou gate pendente), preservando `status`, `evidencia`, `pendencias` e `proxima_acao` quando aplicável. Modo completo obrigatório em Classe C, bloqueio, conflito, pedido de decisão ou conclusão com gate pendente. **Fast-path C0-C2** pode usar modo compacto somente quando critérios de `orcamento-contexto-adaptativo.md §3.1` forem satisfeitos; `G-H1..G-H10` permanecem aplicáveis.
