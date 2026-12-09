```yaml
nexus_state:
  v: "3.2.2"
  etapa: consolidacao
  dominio: operacional
  sinal: "Guia pratico para o mantenedor conduzir agentes na evolucao do opencode-orchestrator usando o proprio framework de forma profissional"
  objetivo_extraido: "Fornecer proximos passos ordenados e um guia operacional para o mantenedor orquestrar agentes e evolucoes do repositorio opencode-orchestrator sem drift, com gates Classe C, D3, R1-R11, A-015 e report-only -> gate"
  lacuna: "Conteudo integral dos arquivos em references/*.md, contracts/architecture-anchors.v1.json, scripts/*.py, Makefile e metricas reais de execucao no repositorio nao exibidos neste turno"
  hipoteses:
    - id: H1
      relacao: complementar
      descricao: "Sequenciar primeiro a deliberacao Classe C (L1, L3, L4, L5) via question e a inspecao local/report-only antes de editar SoTs ou validadores evita retrabalho e drift em master"
      teste_discriminador: "SE combinacao H1+H2 -> o guia separa claramente decisoes Classe C de execucao operacional, respeitando master protegida, PR+squash e ausencia de push direto"
    - id: H2
      relacao: complementar
      descricao: "Traduzir a especificação v3 em rotinas de delegacao com dispatch_plan, mission_contract de 7 campos, regra D3 e validacao R1-R11/A-015 faz o proprio framework governar sua evolucao"
      teste_discriminador: "SE combinacao H1+H2 -> cada etapa do guia explicita estados F_IN..F_SYN, contratos/gates aplicaveis e criterios de aceite verificaveis por comandos/validadores do repo"
    - id: H3
      relacao: complementar
      descricao: "Rotular explicitamente o que e [POLITICA ATUAL], [PROPOSTA] e [LACUNA] mantem o guia fiel aos fatos confirmados do repositorio sem inventar schemas ou limiares"
      teste_discriminador: "SE combinacao H2+H3 -> todo comando, estado, campo ou regra do guia corresponde aos fatos fornecidos do repositorio ou vem marcado como [PROPOSTA] / [LACUNA]"
  refutacao:
    - "RISCO: O guia tratar itens em [PROPOSTA] ou [DECISAO NECESSARIA] como se ja fossem norma vigente | MITIGACAO: Manter rotulos explicitos de [POLITICA ATUAL], [PROPOSTA] e [LACUNA] e exigir aprovacao Classe C antes de alterar SoTs"
    - "RISCO: Sobrecarregar o mantenedor com burocracia em tarefas triviais | MITIGACAO: Preservar fast-path para tarefas triviais A/B sem risco e aplicar o protocolo completo nas evolucoes nao-triviais e Classe C"
  criterio_sucesso: "Guia profissional completo com proximos passos imediatos, fluxo operacional no framework opencode-orchestrator, regras de delegacao/validacao/seguranca e metricas de maturidade para o mantenedor"
  ausencia_evidencia:
    - "Inspecao direta no turno dos arquivos SoT, Makefile, .github/workflows/*.yml e scripts/*.py do repositorio"
    - "Resultados de execucao em tempo real dos validadores e baselines de metricas/latencia do repo (L6)"
  guardrails:
    voltas: 1
    max: 6
    sem_progresso_n: 0
    aguardando_insumo_n: 0
    risco: baixo
payload:
  criterio_sucesso: "Guia profissional completo com proximos passos imediatos, fluxo operacional no framework opencode-orchestrator, regras de delegacao/validacao/seguranca e metricas de maturidade para o mantenedor"
  ausencia_evidencia:
    - "Inspecao direta no turno dos arquivos SoT, Makefile, .github/workflows/*.yml e scripts/*.py do repositorio"
    - "Resultados de execucao em tempo real dos validadores e baselines de metricas/latencia do repo (L6)"
  evidencia_e_check:
    status: passou
    evidencia: "Guia estruturado de proximos passos e operacao profissional do opencode-orchestrator alinhado as SoTs e rotulado com [POLITICA ATUAL], [PROPOSTA] e [LACUNA]"

```

---

> **Revisão 2026-12-09:** o bloco YAML acima é proveniência histórica da criação deste guia (estado `v3.2.2`) e não descreve o estado atual; o estado verificado em 2026-12-09 está nas seções seguintes. Rótulos (`[POLÍTICA ATUAL]`, `[PROPOSTA]`, `[DECISÃO REGISTRADA]`, `[LACUNA]`, `[LACUNA runtime]`) seguem a legenda de [`spec-routing-observability-proposta.md`](spec-routing-observability-proposta.md); nada aqui é `approved`/`accepted` nem prova enforcement runtime.

---

## Guia do Mantenedor: Evoluindo o `opencode-orchestrator` com o Próprio Framework

Este guia define como conduzir a evolução do repositório `opencode-orchestrator` de forma disciplinada, usando as próprias regras do framework (`F_IN..F_SYN`, autonomia `A/B/C`, `D3`, `R1-R11`, `A-015`, orçamentos `C0-C6` e gates do `Makefile`) para que a governança do sistema seja testada na prática em cada entrega.

---

### 1. Estado atual verificado (2026-12-09)

Fonte primária de normas: [`ARCHITECTURE.md`](ARCHITECTURE.md) §5.3 (matriz canônica de gates P0) e [`CONTROLS_MATRIX.md`](CONTROLS_MATRIX.md). A [`spec-routing-observability-proposta.md`](spec-routing-observability-proposta.md) permanece `[PROPOSTA]` (não-SoT); em conflito prevalecem os SoTs de `references/` e contratos validados.

#### 1.1 Implementado (com evidência)

| Item | Estado | Evidência |
|---|---|---|
| Decisões L1/L3/L4/L5 | `[DECISÃO REGISTRADA]` em sessão (2026-12-08, opção A, via `question`); materialização canônica/PR onde aplicável ainda pendente | spec §2 (L1), §7 (L4), §9 (L3), §12 (L5) e "Pendências explícitas" |
| L2 catálogo/amostra/validador | `[PROPOSTA]` materializado report-only; calibração/promoção `[LACUNA]` | [`../contracts/routing-catalog.v1.schema.json`](../contracts/routing-catalog.v1.schema.json), [`routing-catalog-sample.proposta.json`](routing-catalog-sample.proposta.json), [`../scripts/validate-routing-catalog.py`](../scripts/validate-routing-catalog.py), `make validate-routing-catalog` |
| L5 evento de roteamento | `[PROPOSTA]` materializado report-only, fail-open | [`../contracts/routing-event.v1.schema.json`](../contracts/routing-event.v1.schema.json), [`../scripts/validate-routing-event.py`](../scripts/validate-routing-event.py), `make validate-routing-event` |
| Gates P0 | matriz canônica (lint, shellcheck A-009, R12, R13, SoT manifest, pytest, secret-scan) | [`ARCHITECTURE.md`](ARCHITECTURE.md) §5.3; `Makefile`; `.github/workflows/ci.yml` (`p0-contracts`, `secret-scan`) |
| Validadores report-only | contratos/A-013, subagente A-014/A-015, gates, fsm-guards, event-log, ext-registry, routing-catalog/event | `make validate-contracts`, `make validate-gates`, `make validate-fsm-guards`, `make validate-event-log`, `make validate-ext-registry`, `make validate-routing-*` |
| Event log + emissão F_SYN | `[POLÍTICA ATUAL]` geral, fail-open | [`event-log-spec.md`](event-log-spec.md), [`../scripts/append-event-log.py`](../scripts/append-event-log.py), [`../scripts/emit-fsyn-event.py`](../scripts/emit-fsyn-event.py), [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md) §5 |
| Prontidão de promoção | [`../scripts/gate-readiness.py`](../scripts/gate-readiness.py) (READY/NOT_READY; 0 runs ⇒ "sem dados") + artifact semanal `gate-metrics` (30 dias) | [`../scripts/gate-readiness.py`](../scripts/gate-readiness.py), `.github/workflows/gate-metrics.yml` |
| S1 schemas | `done` | [`proposals/s1-schemas-decision.md`](proposals/s1-schemas-decision.md) |
| S4 fsm-guards | `done` (report-only) | [`../scripts/validate-fsm-guards.py`](../scripts/validate-fsm-guards.py), `tests/test_wired_validators.py` |
| S5 event log | `done` | [`proposals/adr-event-log-emission.md`](proposals/adr-event-log-emission.md), `references/fsm-orchestrator.md` §5 |
| S6 work-item-trace | `done` (A-013 aceita o tipo; piloto) | [`../scripts/validate-contract-schemas.py`](../scripts/validate-contract-schemas.py), [`proposals/pilots/s1-work-item-trace.v1.json`](proposals/pilots/s1-work-item-trace.v1.json), ARCHITECTURE §5.3 (PR #17) |
| S7 sdlc-systems-analyst | `done` (roteável/listado) | [`../orchestrator-agent.md`](../orchestrator-agent.md) §2/§4 |
| S3 corpus report-only + B2 | `partial`: 14 `representative`, **0 `real`**; cadência semanal; protocolo B2 | [`../scripts/validate-s3-corpus-report.py`](../scripts/validate-s3-corpus-report.py), [`proposals/s3-real-payload-calibration.md`](proposals/s3-real-payload-calibration.md) (PR #16), `.github/workflows/s3-cadence.yml` |
| Ajustes da spec v3 | 3 de 4 aplicados (deltas classificados; rotas `F_ROUTE` explícitas; afirmação de drift restrita às SoTs lidas) | spec §5/§10 e "Deltas v2 → v3" |

#### 1.2 Pendências conhecidas (não implementadas)

1. **B2 — payload real do corpus S3** `[LACUNA]`: ≥24 entradas `real` com revisão humana; hoje 0 `real` (ver protocolo B2).
2. **Calibração e eventual promoção do L2** `[LACUNA]`: validador existe report-only; sem janela/baseline nem decisão de SoT.
3. **Baseline L6** `[LACUNA]`: sem histórico de subuso/falsos positivos/latência; template de medição previsto em `docs/observability/roteamento-mensal.md` (owner `[LACUNA]`). Não existe em `origin/master`: `docs/observability/` só aparece em branch local não mesclada (`docs/improve-architecture-visualizer`); materializar no `master` cria diretório novo = Classe C (ver §1.3 item 2).
4. **Materialização do índice L1** `[DECISÃO REGISTRADA]` (2026-12-08, opção A): índice ponteiro (ponteiro, não SoT) em `docs/README.md` **ou** `docs/ARCHITECTURE.md`; cada `SKILL.md`/`references/*` permanece SoT (spec §2/§4). A decisão **não fixou** qual dos dois arquivos: escolher o alvo é `[DECISÃO NECESSÁRIA]` (Classe C) antes de materializar. `docs/README.md` não existe hoje.
5. **Rótulo por linha nos Golden paths** `[PROPOSTA]`: falta `[POLÍTICA ATUAL]`/`[PROPOSTA]` por linha na coluna "Controle mínimo" dos 5 fluxos (spec §10).
6. **Alinhamento opcional de `scripts/README.md`**: a lista descritiva do `validate-contract-schemas.py` ainda omite `work-item-trace`; a norma vigente está em [`ARCHITECTURE.md`](ARCHITECTURE.md) §5.3. Enquanto não alinhado, `scripts/README.md` é **descritivo, não normativo**; em divergência, vale a §5.3.
7. **GAP-02 Degrau B / S8** `[LACUNA runtime]`: sem evidência de enforcement técnico em runtime (ACL/sandbox/tool-permission, bloqueio/auditoria). Ver [`proposals/s8-runtime-enforcement-lacuna.md`](proposals/s8-runtime-enforcement-lacuna.md) e [`CONTROLS_MATRIX.md`](CONTROLS_MATRIX.md).

> **Higiene operacional (fora do escopo de código):** `master` local pode estar atrás de `origin/master`; sincronizar via backup + `git reset --hard origin/master` (nunca `pull --ff-only` após squash).

#### 1.3 Próximos passos recomendados (ordem de execução)

| # | Ação | Classe | Concluído quando (evidência) | Depende de |
|---|---|---|---|---|
| 1 | **Sincronizar checkouts locais com `origin/master`** | Classe C (reset destrutivo local) | `git rev-parse --short master` == `origin/master` após backup; commit citado em `git log -1`. Não use `git pull --ff-only` após squash | Decisão do mantenedor |
| 2 | **Materializar template de medição `docs/observability/roteamento-mensal.md`** (cria o diretório `docs/observability/`, inexistente em `origin/master`; há cópia em branch local não mesclada) | Classe C (novo diretório/estrutura) | Arquivo existe em `origin/master` com normalização D3, query read-only e template de registro; `make lint` verde; diff revisado | Decisão do mantenedor |
| 3 | **B2 — corpus real do S3** (≥24 entradas `real` anonimizadas, revisão humana, re-baseline via `make s3-baseline`) | Classe B na coleta/validação; C se mudar baseline/SoT | `real_entries >= 24`, `real_payload_status != [LACUNA]`, FP/FN = 0 ou justificados, protocolo [`proposals/s3-real-payload-calibration.md`](proposals/s3-real-payload-calibration.md) seguido | Item 2 (janela/registro) e revisão humana |
| 4 | **L6 — primeira amostra de baseline** (subuso, falsos positivos, latência; ler artifact `gate-metrics` e rodar [`../scripts/gate-readiness.py`](../scripts/gate-readiness.py)) | Classe B | 1ª linha do template preenchida com janela, máquina, owner e `gate-readiness` produzindo `READY`/`NOT_READY`/`sem dados` | Item 2 |
| 5 | **L2 — calibração e decisão de promoção** (`make validate-routing-catalog`) | Classe B na calibração; C na promoção | Janela com baixo ruído registrada e decisão explícita (promover ou manter `[PROPOSTA]`) | Item 4 (janela) |
| 6 | **L1 — materializar índice ponteiro de capacidades** (`docs/README.md` ou seção em [`ARCHITECTURE.md`](ARCHITECTURE.md)) | Classe C (estrutura) | Índice existe, aponta para SoTs sem duplicar norma, e [`CONTROLS_MATRIX.md`](CONTROLS_MATRIX.md)/§5.3 sem drift (`make validate-gates`) | Decisão do mantenedor |
| 7 | **GAP-02 Degrau B / S8 — enforcement runtime** | Classe C/externo (owner runtime OpenCode) | Evidência técnica reproduzível de ACL/sandbox/tool-permission ou bloqueio/auditoria em runtime; até lá `[LACUNA runtime]` | Owner externo; não bloqueia 1–6 |

**Sequência prática:** (a) itens 1–2 são de baixo esforço técnico e desbloqueiam 3–5, mas o item 2 é Classe C e depende de decisão prévia do mantenedor (novo diretório); (b) após o item 2, **itens 3 (B2) e 4 (L6) podem rodar em paralelo**; o item 5 (L2) depende do item 4 (janela); (c) o item 3 (B2) é a maior pendência de valor; (d) o item 7 é bloqueado externamente e não deve travar os demais.

#### 1.4 Direção futura `[PROPOSTA]` (não é decisão nem promessa)

> **`[PROPOSTA]`** — registrar direção, não iniciar trabalho: após os itens 1–6 concluídos, avaliar a extração do kernel determinístico (serviço de FSM com superfície HTTP/OpenAPI) como caminho para promover validadores report-only a bloqueantes por chamada de serviço, em vez de reimplementar regras em cada cliente. Pré-requisitos: itens 1–2 concluídos, L1–L5 materializados e calibração L2/L6 registrada. **Hoje:** nenhum artefato do repositório descreve `fsm-service`/OpenAPI; qualquer início é Classe C, exige decisão explícita do mantenedor e ADR, e **não** altera a ordem de execução da §1.3.

---

### 2. Rotina de trabalho do mantenedor na FSM (`F_IN..F_SYN`)

Use a FSM canônica única `F_IN → F_CTX → F_PLAN → F_ROUTE → F_EXEC → F_VAL → F_SYN` (sem `F_RECON`) como cadência de gestão de cada mudança:

* **`F_IN` (Classificação e gate de entrada):** Defina objetivo, escopo e classe de autonomia (`A`, `B` ou `C`). Qualquer alteração que toque decisão arquitetural/ADR, promoção de status, artefatos selados/`append-only`, `push` ou ação destrutiva exige parada com `question` para o mantenedor.
* **`F_CTX` (Curadoria de contexto com orçamento `C0-C6`):** Monte o `context_pack` preservando prioridades `P0-P2` sem truncamento silencioso, aplicando `[PREMISSA] tokens_est=ceil(chars/4)` e o teto efetivo `min(teto_classe,8192,contexto_disponivel_runtime)` `[POLÍTICA ATUAL]`. Registre `itens_omitidos[]` e `lacunas[]` em vez de saturar o contexto com arquivos inteiros.
* **`F_PLAN` (Decomposição, risco e paralelismo `D3`):** Estruture o `task_graph` (`trivial|media|alta`) e o `delegation_plan` gerencial quando houver subtarefas. Se `complexidade == alta`, **exija aprovação explícita antes de `F_ROUTE`**.
* **`F_ROUTE` (Despacho preciso por tarefa):** Emita `dispatch_plan` por tarefa (`tarefa_id`, `agente`, `prompt_minimo`, `paths_ids[]`, `timeout`, `evidencia_esperada[]`, `skill_path?`, `episode_id?`, `context_budget?`). Respeite a rota: especialista antes de `@general`; `skill_path` conhecido vai direto para `@general`; `@skill-library-manager` atua apenas na descoberta.
* **`F_EXEC` (Execução controlada):** Garanta `WIP=1` por subagente e timeouts (`10s/60s/300s`). Em consultas externas (`external-agent-consultation`, `kimi-webbridge` como fallback com limitação comprovada), aplique `P1-P5`, peça confirmação via `question` antes de envio externo e trate todo retorno externo como `externa_nao_validada`.
* **`F_VAL` (Validação antes de aceitar):** Avalie `expected_evidence` e `R1-R11` antes de qualquer veredito (`aceitar`, `redelegar_1x`, `escalar`, `continuar`, `replanejar`, `bloquear`). Resumo inválido implica `redelegar_1x` e, persistindo o problema, `escalar`. Aplique `G-H1..G-H10`, `P9` e `A-015` (nenhum dado externo vira `done` sem validação local com `file:`/`cmd:`/`test:`).
* **`F_SYN` (Consolidação e fechamento):** Entregue `resposta_final` mantendo a distinção estrita entre `done`, `completed` e `approved`, bem como entre `human_gate_status=recorded` e `value_acceptance=accepted`. Nunca infira aprovação humana.

---

### 3. Regras de ouro para delegar a agentes e skills

* **Aplique `D3` sem exceção:**
* `1-2` tarefas independentes: **serial por padrão**.
* `3-5` tarefas independentes sem arquivos/artefatos em comum: **paralelo (máximo 5)**.
* `>5` tarefas: **lotes sequenciais de 3-5**.
* **Zero overlap** de `paths`, arquivos ou saídas entre tarefas paralelas, e nunca escreva sobre leitura ambígua não reconciliada (`R7` protege efeitos persistidos).


* **Exija o contrato de 7 campos para `@general` não-trivial `[POLÍTICA ATUAL]`:**
* Verifique `objetivo`, `skill_path` (quando aplicável), `allowed_inputs`, `expected_outputs`, `forbidden_actions`, `local_validation_required` e `expected_evidence`. Contrato ausente ou incompleto não deve ser despachado (`blocked/[LACUNA]`).


* **Use payload sob demanda `[POLÍTICA ATUAL] + [PROPOSTA]`:**
* Envie `skill_path` e apenas as seções/recortes relevantes do `SKILL.md` ou das referências, reduzindo custo de contexto e latência.


* **Respeite `R1-R11` no resumo de subagente `[POLÍTICA ATUAL]`:**
* Exija `status ∈ {done,blocked,partial}`, evidência verificável para `done`, `bloqueios/riscos` + `próxima ação` para `blocked/partial`, e `[LACUNA]` explícito para qualquer dado ausente.



---

### 4. Como evoluir o próprio framework com segurança (`Report-Only → Gate`)

1. **Uma SoT por capacidade `[POLÍTICA ATUAL]`:** Toda regra nova pertence a uma única fonte canônica (`references/*.md`, `contracts/architecture-anchors.v1.json`, script/validador ou `SKILL.md`). Documentos auxiliares apenas referenciam e resumem; o `README.md` / índice de 1 linha `[PROPOSTA]` funciona como ponteiro, nunca como norma duplicada.
2. **Comece sempre em `report-only` e `fail-open` `[POLÍTICA ATUAL] + [PROPOSTA]`:** Novas checagens de roteamento, gatilhos ou telemetria devem rodar primeiro em modo observacional (`report-only` / `fail-open`), sem quebrar fluxos legítimos enquanto não houver evidência local de estabilidade e baixo falso positivo (`L6` `[LACUNA]`).
3. **Promova a gate bloqueante apenas com critério objetivo `[PROPOSTA]`:** use [`../scripts/gate-readiness.py`](../scripts/gate-readiness.py) (READY/NOT_READY; 0 execuções ⇒ "sem dados") sobre o artifact semanal `gate-metrics` (`.github/workflows/gate-metrics.yml`, retenção 30 dias) e a matriz de promoção de [`ARCHITECTURE.md`](ARCHITECTURE.md) §5.3. Os thresholds ficam nesses artefatos (aqui não se duplicam); a promoção em si é Classe C.
4. **Publique sempre via PR + squash `[POLÍTICA ATUAL]`:** Mantenha `master` protegida, sem `push` direto, com revisão do diff e execução dos validadores aplicáveis antes do merge.

---

### 5. Sinais de saúde operacional para o mantenedor acompanhar

* **Gates verdes:** `make audit` agregado + `make validate-*` aplicáveis (report-only não bloqueiam), com a matriz de [`ARCHITECTURE.md`](ARCHITECTURE.md) §5.3 como referência.
* **Corpus/validador estável:** `make s3-baseline` e o relatório S3 report-only sem drift regressivo (hoje 14 `representative`, 0 `real`).
* **Prontidão de promoção:** artifact semanal `gate-metrics` lido por [`../scripts/gate-readiness.py`](../scripts/gate-readiness.py) (READY/NOT_READY; "sem dados" sem runs).
* **Zero drift entre `references/*` e execução:** Nenhuma tarefa delegada inventa estados fora de `F_IN..F_SYN`, viola `D3` ou marca `externa_nao_validada` como `done` sem prova local (`A-015`).
* **Baixo retrabalho de resumo (`R11`):** Poucas redelegações por resumo inválido porque `prompt_minimo`, `expected_evidence` e `done_when` foram definidos com clareza em `F_PLAN`/`F_ROUTE`.
* **Contexto limpo e previsível:** Uso disciplinado de `C0-C6`, `P0-P2`, `skill_path` + seções e registro explícito de truncamentos/lacunas.
* **Evolução mensurável (L6 `[LACUNA]`):** template de medição previsto em `docs/observability/roteamento-mensal.md` (owner `[LACUNA]`; ver §1.2/§1.3); sem baseline histórico até coleta em janela definida. `tokens_est=ceil(chars/4)` é **proxy `[PREMISSA]`, não medição**; baseline comparável por classe segue `[LACUNA] L-BL008-04` ([`../references/orcamento-contexto-adaptativo.md`](../references/orcamento-contexto-adaptativo.md)).

---

### 6. Histórico de revisões

- 2026-12-09 — revisão de estado pós-PRs #16/#17; decisões L1–L6 e S1–S8 reconciliadas; pendências explicitadas.
- 2026-12-09 (revisão 2) — repõe próximos passos ordenados (§1.3) sem alterar 1.1/1.2; escopo doc-only.
- 2026-12-09 (revisão 3) — precisão: L1 com decisão verbatim + alvo `[DECISÃO NECESSÁRIA]`; item 2 reclassificado para Classe C (novo diretório); paralelismo 3‖4 explicitado; `scripts/README.md` marcado descritivo; `L-BL008-04` em §5; nova §1.4 `[PROPOSTA]`.
