# [PROPOSTA][não-normativa] Especificação v3 — Roteamento, Contratos e Observabilidade ("Nexus")

> **Status:** PROPOSTA (não-SoT). Não altera enums, campos canônicos, FSM ou contratos vigentes.  
> **Precedência:** em conflito, prevalecem os SoTs em [`../references/`](../references/) e contratos validados.  
> **Origem:** refino local v2 + 2 iterações Gemini (EXT-20261208-ORCH-ROUTING-REFINE-01, `externa_nao_validada`; pontos incorporados só quando `confirmado_localmente`). Evidência: `/tmp/opencode/external-consult/EXT-20261208-ORCH-ROUTING-REFINE-01.meta.txt`.

## Legenda
- `[POLÍTICA ATUAL]` suportada por SoT/gate do repo.
- `[PROPOSTA]` extensão não-normativa (promover só após atualização de SoT/validador).
- `[DECISÃO NECESSÁRIA]` Classe C (mantenedor decide via `question`).
- `[LACUNA]` evidência/definição ausente (não inferir).

## SoTs de referência
- FSM: [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md)
- Missão @general: [`../references/contrato-missao-general.md`](../references/contrato-missao-general.md)
- Resumo subagente: [`../references/contrato-resumo-subagentes.md`](../references/contrato-resumo-subagentes.md)
- Delegação/board/D3: [`../references/delegacao-e-board.md`](../references/delegacao-e-board.md)
- Autonomia A/B/C: [`../references/autonomia-e-estados.md`](../references/autonomia-e-estados.md)
- Orçamento contexto: [`../references/orcamento-contexto-adaptativo.md`](../references/orcamento-contexto-adaptativo.md)
- Autorização envio externo: [`../references/padrao-autorizacao-envio-externo.md`](../references/padrao-autorizacao-envio-externo.md)

## 1) Modelo mental padrão (Boot/FSM)
- [POLÍTICA ATUAL] Orquestrador não implementa/edita quando houver subagente adequado. Ciclo: **descobrir → rotear → delegar → validar → consolidar** = `F_IN→F_CTX→F_PLAN→F_ROUTE→F_EXEC→F_VAL→F_SYN` (única FSM; **sem `F_RECON`**).
- [POLÍTICA ATUAL] Exceções (registrar evidência): (a) nenhuma capacidade especializada aplicável; (b) tarefa trivial A/B sem risco com custo de delegação desproporcional (fast-path canônico); (c) recurso indisponível => `blocked/[LACUNA]` proporcional.
- [POLÍTICA ATUAL] Invariantes: A/B/C classificado em `F_IN`; R1-R11 em toda entrega/subagente; `done` exige evidência verificável; `done != completed != approved`; `human_gate_status=recorded != approved/accepted`; nunca inferir aprovação humana.

## 2) Redução de redundância (SoT única)
- [POLÍTICA ATUAL] 1 capacidade/regra = 1 SoT canônica (`references/*`, contrato, script/validador, skill). Derivados referenciam, não duplicam norma.
- [POLÍTICA ATUAL] Alias = nome alternativo → `capability_id` canônico, sem lógica paralela. Conflito de escopo => `[LACUNA]` + delimitar fronteira; fusão/mudança estrutural = decisão do mantenedor.
- [PROPOSTA] Tabela de aliases: `alias | capability_id | SoT_path | status`.
- [DECISÃO REGISTRADA (sessão, mantenedor)] L1 = **A (Recomendado) selecionada**: índice ponteiro em `docs/README.md` ou `docs/ARCHITECTURE.md`; cada SKILL.md/references/* continua SoT. (Registro de decisão em chat; promoção a SoT/estrutura exige PR+squash.)

## 3) Gatilhos obrigatórios (se-então + anti-trigger)
- [PROPOSTA] Cada capacidade declara: `capability_id`, `gatilho_observavel` (“quando X, então considerar Y”), `anti_trigger` (“não usar quando Z”), `entrada_min`, `saida_esperada`, `evidencia_min`, `soT_path`.
- [POLÍTICA ATUAL] Aplicação: avaliar gatilho só após A/B/C e restrições; anti-trigger vence em dúvida; sem gatilho aplicável => não forçar ativação e registrar “sem gatilho aplicável”.
- [LACUNA L2] Padronização formal do schema (YAML/MD) e validador report-only. Fechamento: schema + validador report-only + amostra em 3 skills.

## 4) Catálogo acionável (índice ponteiro)
- [PROPOSTA] 1 linha por capacidade: `capability_id(SoT) | gatilho | anti-trigger | entrada mínima | saída esperada | evidência esperada | dono/agent`.
- [POLÍTICA ATUAL] Índice aponta para SoT (`file://`/path relativo); não copia contrato/enums/campos normativos.
- [DECISÃO REGISTRADA] L1=A: local único = índice ponteiro em `docs/README.md`/`docs/ARCHITECTURE.md` (ponteiro, não SoT).

## 5) Gate de seleção no FSM (F_PLAN / F_ROUTE / F_VAL)
- [POLÍTICA ATUAL] **F_PLAN:** `task_graph{complexidade:trivial|media|alta,...,wip_por_agente=1}`; `alta` exige aprovação explícita antes de `F_ROUTE`; WIP/lotes D3; máx. 1 ativação/episódio por skill/PSIO.
- [POLÍTICA ATUAL] **F_ROUTE:** emitir `dispatch_plan` por tarefa `{tarefa_id, agente, prompt_minimo, paths_ids[], timeout, evidencia_esperada[], skill_path?, episode_id?, context_budget?}`. Rotas: (a) especialista antes de `@general`; (b) `skill_path` conhecido => `@general` direto; (c) `@skill-library-manager` só descoberta.
- [POLÍTICA ATUAL] **F_VAL:** validar `expected_evidence` + R1-R11; resumo inválido => `redelegar_1x` depois escalar; aplicar G-H1..G-H10/P9.
- [PROPOSTA] Registro mínimo de seleção (resposta/dispatch/log): `gatilho_avaliado`, `capability_id`, `decisao(usou|nao_usou)`, `motivo`, `alternativas_principais[]` (objetivo). Não cria enum/estado novo.

## 6) Payload sob demanda (contexto)
- [POLÍTICA ATUAL] Passar `skill_path` + recorte/seções necessárias; **não** colar `SKILL.md` integral quando bastar path+seções.
- [POLÍTICA ATUAL] `F_CTX` `context_pack`: budget C0-C6, P0-P2, plano de truncamento, itens omitidos, lacunas/refs. P0-P2 nunca truncados silenciosamente. `[PREMISSA] tokens_est=ceil(chars/4)` sem telemetria. Teto efetivo `min(teto_classe,8192,contexto_disponivel_runtime)` até `[LACUNA] L-BL008-01`.
- [PROPOSTA] Convenção de payload: `skill_path`, `secoes_alvo[]` (âncoras/títulos), `recorte_contexto` (fatos/IDs/paths mínimos), `context_budget`.

## 7) Contrato mínimo de invocação
- [POLÍTICA ATUAL] Qualquer delegação: objetivo, escopo (in/out), paths/IDs, evidência esperada, aceite/`done_when`, timeout/budget quando aplicável.
- [POLÍTICA ATUAL] **Gerencial:** `delegation_plan` (SoT) com `subtasks[].expected_evidence` obrigatório; `mission_contract` obrigatório quando `agent=="@general"` e skill externa/web bridge/PSIO/output não-trivial.
- [POLÍTICA ATUAL] **@general não-trivial (canônico, 7 campos):** `objetivo`, `skill_path` (quando aplicável), `allowed_inputs`, `expected_outputs`, `forbidden_actions`, `local_validation_required`, `expected_evidence`. Ausente/incompleto => não delegar; `blocked/[LACUNA]`.
- [POLÍTICA ATUAL] Externo/web: não confiável; `externa_nao_validada` até validação local; `confirmada_localmente` só com `file:`/`cmd:`/`test:`; A-015; pre-checks P1-P5 + `question` antes de envio.
- [PROPOSTA] Campos extras opcionais (não-normativos): `fontes_permitidas`, `formato_de_saida`, `restricoes_de_risco_reversibilidade`, `tratamento_falha_ou_falta_dado`.
- [DECISÃO REGISTRADA (sessão, mantenedor)] L4 = **A (Recomendado) selecionada**: manter somente os 7 campos canônicos do `mission_contract` @general. Campos extras permanecem [PROPOSTA] não-normativa fora do contrato.

## 8) Paralelismo por padrão seguro (leitura) — D3
- [POLÍTICA ATUAL] WIP=1 por subagente.
- [POLÍTICA ATUAL] 1-2 independentes => **serial por padrão**. 3-5 independentes sem overlap => **paralelo** (máx. 5). >5 => **lotes 3-5** sequenciais.
- [POLÍTICA ATUAL] Condições: leitura/sem mutação/sem side-effect irreversível; sem overlap de paths/artefatos/saídas/`depends_on`; partição explícita; evidência/budget por tarefa.
- [POLÍTICA ATUAL] Consolidação em `F_VAL/F_SYN`; sem escrita sobre leitura ambígua não reconciliada; falha não apaga efeitos persistidos (R7).

## 9) Evidência de consideração (seleção rastreável)
- [POLÍTICA ATUAL] Justificativa de seleção/rastreabilidade na rota/resposta quando houver gatilho aplicável ou delegação não trivial; resumo subagente permanece R1-R11.
- [PROPOSTA] `alternativas_consideradas[]` opcional: `{capability_id, veredito:usada|nao_usada, motivo, evidencia_ref?}`. Local permitido: `F_SYN`/resposta/relatório de orquestração; **não** campo obrigatório de R1-R11.
- [DECISÃO REGISTRADA (sessão, mantenedor)] L3 = **A (Recomendado) selecionada**: `alternativas_consideradas[]` apenas em F_SYN/relatório de orquestração (fora de R1-R11).

## 10) Golden paths (FSM canônica)

| Fluxo | FSM | Controle mínimo | Evidência mínima |
|---|---|---|---|
| Bug | `F_IN→F_CTX→F_PLAN→F_ROUTE→F_EXEC→F_VAL→F_SYN` | A/B/C; P0-P2; leitura paralela só D3 elegível; teste discriminador; correção por especialista; D4/PSIO em lógica repetida | `file:`/`cmd:`/`test:`; resumo R1-R11; risco/rollback |
| Spec | `F_IN→F_CTX→F_PLAN→(F_ROUTE)→F_EXEC→F_VAL→F_SYN` | socrático curto se lacuna (máx.2x3); gate seleção; critérios de aceite verificáveis; `alta` => aprovação antes de F_ROUTE | artefato `file://` + critérios; `[LACUNA]` |
| Debate técnico | `F_IN→F_CTX→F_PLAN→F_ROUTE→F_EXEC→F_VAL→F_SYN` | analistas leitura D3; premissas/dependência; refutação; decisão condicional | matriz trade-offs + refs; decisão humana se Classe C |
| Consulta externa | `F_IN→F_CTX→F_PLAN→F_ROUTE(@general)→F_EXEC→F_VAL→F_SYN` | mission_contract 7 campos; P1-P5 + `question` antes de envio; browse primário, webbridge fallback comprovado; externo não confiável | pacote/hash/sanitização/target/decisão; artefato `/tmp/opencode/external-consult/`; rótulo evidência |
| Validação | `F_IN→F_CTX→(F_ROUTE/F_EXEC)→F_VAL→F_SYN` | checar ausência de evidência antes de veredito; R11 1x; timeout => `partial/blocked` | veredito + evidência; sem inferir aprovação |

## 11) Enforcement leve (report-only → gate)
- [POLÍTICA ATUAL] Gates/validadores reais: `lint_prompts.py`, `validate-sot-manifest.py`, `validate-architecture-contract.py`, `validate-skills.py`, shellcheck/gitleaks (conforme ambiente), validadores report-only (`validate-contract-schemas.py`, `validate-subagent-summary.py`, `validate-gates.py`, `validate-fsm-guards.py`, `validate-event-log.py`).
- [PROPOSTA] Fase 1 (report-only): sinalizar seleção não registrada, mission_contract @general incompleto, payload integral desnecessário, omissão de justificativa com gatilho aplicável.
- [PROPOSTA] Fase 2 (gate): promover só regras determinísticas após calibração (amostra, baixo falso positivo, SoT atualizado).
- [LACUNA L6] Baseline/limiar de subuso, falsos positivos e latência (sem métrica histórica no turno). Fechamento: coleta local em janela definida + critério de promoção registrado.

## 12) Observabilidade e telemetria de roteamento
- [POLÍTICA ATUAL] Rastreabilidade mínima: resumo R1-R11, evidência verificável, `episode_id/scope_key` quando aplicável, `emit-fsyn-event.py`/event log (**fail-open**).
- [PROPOSTA] Evento de roteamento (extensão, fail-open, sem segredo/PII): `ts, episode_id?, scope_key?, etapa_fsm(F_IN..F_SYN), capability_id, decisao(usou|nao_usou), gatilho_avaliado, motivo, evidencia_ref, budget_classe?, truncamento?`.
- [DECISÃO REGISTRADA (sessão, mantenedor)] L5 = **A (Recomendado) selecionada**: evento de roteamento report-only, fail-open, schema mínimo dedicado; calibração antes de qualquer gate. Rollback: desativar emissão/reverter PR.

## Deltas v2 → v3
| Bloco | Delta | Classificação |
|---|---|---|
| 1 | Mapeamento explícito ao F_IN..F_SYN + invariantes de aprovação/A-B-C | [POLÍTICA ATUAL] |
| 2 | Aliases formalizados como ponteiro; local definido por decisão L1 | [POLÍTICA ATUAL]+[PROPOSTA]+[DECISÃO NECESSÁRIA] |
| 3 | Schema gatilho/anti-trigger proposto; anti-trigger vence | [PROPOSTA]+[LACUNA] |
| 4 | Índice 1-linha como ponteiro SoT (não SoT) | [PROPOSTA]+[DECISÃO NECESSÁRIA] |
| 5 | 3 rotas F_ROUTE explícitas + registro mínimo de seleção | [POLÍTICA ATUAL]+[PROPOSTA] |
| 6 | Payload amarrado a C0-C6/P0-P2/truncamento | [POLÍTICA ATUAL]+[PROPOSTA] |
| 7 | 7 campos canônicos fixos; extras isolados como proposta/decisão | [POLÍTICA ATUAL]+[PROPOSTA]+[DECISÃO NECESSÁRIA] |
| 8 | D3 literal (remove “2-4 analistas”) | [POLÍTICA ATUAL] |
| 9 | `alternativas_consideradas[]` só fora de R1-R11 | [POLÍTICA ATUAL]+[PROPOSTA]+[DECISÃO NECESSÁRIA] |
| 10 | Golden paths com controles/evidência canônicos | [POLÍTICA ATUAL]+[PROPOSTA] |
| 11 | Report-only→gate condicionado a calibração | [POLÍTICA ATUAL]+[PROPOSTA]+[LACUNA] |
| 12 | Evento roteamento fail-open com schema proposto | [POLÍTICA ATUAL]+[PROPOSTA]+[DECISÃO NECESSÁRIA]+[LACUNA] |

## Checklist de aceite verificável (por bloco)
| Bloco | Aceite | Evidência/validador |
|---|---|---|
| 1 | Só F_IN..F_SYN; Classe C com `question`; `alta` aprovada antes de F_ROUTE | `validate-fsm-guards.py`/`make validate-fsm-guards` + registro de decisão |
| 2 | Sem duplicação normativa; alias resolve para 1 SoT | `validate-sot-manifest.py`/`make validate` + `git diff` |
| 3 | Gatilho+anti-trigger declarados; anti-trigger bloqueia ativação | revisão de skill/ref + evidência no turno |
| 4 | Índice 1-linha aponta para SoT (7 campos) | revisão + `make lint` (se doc/prompts afetados) |
| 5 | Rota especialista→@general→skill-library-manager correta; R1-R11/G-H1..G-H10/P9 | `validate-fsm-guards.py`, `validate-subagent-summary.py` |
| 6 | Sem SKILL.md integral desnecessário; P0-P2 preservados; truncamento registrado | inspeção de prompt/context_pack + R8-R10 |
| 7 | mission_contract @general tem 7 campos; externo não vira `done` sem validação local | `validate-contract-schemas.py`/`make validate-contracts` + refs `file:`/`cmd:` |
| 8 | WIP=1; 1-2 serial; 3-5 paralelo máx.5 sem overlap; >5 lotes | `validate-fsm-guards.py` + inspeção `depends_on/paths_ids` |
| 9 | R1-R11 intacto; `alternativas_consideradas[]` não obrigatório | `validate-subagent-summary.py` + F_SYN |
| 10 | 5 fluxos percorrem F_IN..F_SYN com evidência mínima | logs/resumos + validadores aplicáveis |
| 11 | Novas regras começam report-only; promoção só após calibração | `make lint shellcheck secrets validate-contracts validate-gates precommit` |
| 12 | Evento fail-open; não bloqueia fluxo | `validate-event-log.py`/`make validate-event-log` + `emit-fsyn-event.py` |

## Artefatos materializados (report-only, proposta)
- Schema catálogo L2 (proposta): [`../contracts/routing-catalog.v1.schema.json`](../contracts/routing-catalog.v1.schema.json)
- Amostra catálogo L2 (3 skills, proposta): [`routing-catalog-sample.proposta.json`](routing-catalog-sample.proposta.json)
- Validador catálogo L2 (report-only): [`../scripts/validate-routing-catalog.py`](../scripts/validate-routing-catalog.py) (`make validate-routing-catalog`)
- Schema evento roteamento L5 (proposta): [`../contracts/routing-event.v1.schema.json`](../contracts/routing-event.v1.schema.json)
- Validador evento roteamento L5 (report-only): [`../scripts/validate-routing-event.py`](../scripts/validate-routing-event.py) (`make validate-routing-event`)
- Nota: artefatos **não-normativos/fail-open**; não promovem SoT nem gate bloqueante.

## Pendências explícitas (não ambíguas)
- **[DECISÃO REGISTRADA em sessão — não-SoT até PR/atualização canônica] L1/L3/L4/L5:** Opção **A** selecionada pelo mantenedor via `question` (2026-12-08). Ainda exige materialização em artefato canônico/PR+squash quando aplicável (Classe C para alterar SoT/contrato/estrutura).
- **[LACUNA] L2:** ~~schema/validador report-only para gatilho/anti-trigger (amostra 3 skills)~~ materializado como **proposta report-only** (schema + amostra + validador); falta calibração/promoção/decisão para eventual SoT.
- **[LACUNA] L6:** baseline de subuso/falsos positivos/latência (sem métrica histórica). Fechamento: coleta local em janela definida.
- **Nenhum drift normativo residual identificado** contra os SoTs lidos; extensões permanecem rotuladas.
