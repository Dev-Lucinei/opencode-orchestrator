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

## Guia do Mantenedor: Evoluindo o `opencode-orchestrator` com o Próprio Framework

Este guia define como conduzir a evolução do repositório `opencode-orchestrator` de forma disciplinada, usando as próprias regras do framework (`F_IN..F_SYN`, autonomia `A/B/C`, `D3`, `R1-R11`, `A-015`, orçamentos `C0-C6` e gates do `Makefile`) para que a governança do sistema seja testada na prática em cada entrega.

---

### 1. Próximos passos imediatos (ordem recomendada)

1. **Fechar as decisões Classe C (`L1`, `L3`, `L4`, `L5`) via `question` `[POLÍTICA ATUAL] + [DECISÃO NECESSÁRIA]`:**
* Antes de editar SoTs, contratos ou estrutura documental em `master` (sempre via `PR+squash`, sem push direto), apresentar opções claras com recomendação marcada como `(Recomendado)` para:
* `L1`: onde ficará o índice ponteiro de capacidades e aliases.
* `L3`: onde `alternativas_consideradas[]` (extensão `[PROPOSTA]`) pode aparecer fora de `R1-R11`.
* `L4`: como tratar os 4 campos extras fora do `mission_contract` canônico de 7 campos para `@general`.
* `L5`: como tratar o evento de roteamento `[PROPOSTA]` (`fail-open`, retenção e integração com logs).




2. **Rodar baseline local de leitura e validação `[POLÍTICA ATUAL]`:**
* Executar as checagens do repositório antes de introduzir mudanças (`make validate`, `make lint`, `make validate-contracts`, `make validate-gates`, `make validate-fsm-guards`, `make validate-event-log`, `make secrets` / `make shellcheck` conforme o ambiente) para registrar o ponto de partida real (`[LACUNA]` anterior vira evidência local).


3. **Aplicar os 4 ajustes finos na especificação v3 `[PROPOSTA]`:**
* Atualizar na tabela `Deltas v2 → v3` os blocos com comportamento misto (`[POLÍTICA ATUAL] + [PROPOSTA]`).
* Rotular explicitamente o que é `[POLÍTICA ATUAL]` vs. `[PROPOSTA]` na coluna de controle mínimo dos 5 `Golden paths`.
* Deixar explícita em `F_ROUTE` a fronteira entre execução direta permitida, `@skill-library-manager` (só descoberta), especialista e `@general` (com `skill_path` quando aplicável).
* Restringir a afirmação de ausência de drift às regras das SoTs consultadas, mantendo `L2` e `L6` explícitos.


4. **Abrir PR incremental em modo `report-only` `[POLÍTICA ATUAL] + [PROPOSTA]`:**
* Implementar primeiro o índice/gatilhos/telemetria como extensão não-bloqueante (`report-only` / `fail-open`), preservando a SoT canônica e validando com `git diff` + suites de validação.



---

### 2. Rotina de trabalho do mantenedor na FSM (`F_IN..F_SYN`)

Use a FSM canônica única `F_IN → F_CTX → F_PLAN → F_ROUTE → F_EXEC → F_VAL → F_SYN` (sem `F_RECON`) como cadência de gestão de cada mudança:

* **`F_IN` (Classificação e gate de entrada):** Defina objetivo, escopo e classe de autonomia (`A`, `B` ou `C`). Qualquer alteração que toque decisão arquitetural/ADR, promoção de status, artefatos selados/`append-only`, `push` ou ação destrutiva exige parada com `question` para o mantenedor.
* **`F_CTX` (Curadoria de contexto com orçamento `C0-C6`):** Monte o `context_pack` preservando prioridades `P0-P2` sem truncamento silencioso, aplicando `[PREMISSA] tokens_est=ceil(chars/4)` e o teto efetivo `min(teto_classe,8192,contexto_disponivel_runtime)` `[POLÍTICA ATUAL]`. Registre `itens_omitidos[]` e `lacunas[]` em vez de saturar o contexto com arquivos inteiros.
* **`F_PLAN` (Decomposição, risco e paralelismo `D3`):** Estruture o `task_graph` (`trivial|media|alta`) e o `delegation_plan` gerencial quando houver subtarefas. Se `complexidade == alta`, **exija aprovação explícita antes de `F_ROUTE**`.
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
3. **Promova a gate bloqueante apenas com critério objetivo `[PROPOSTA]`:** Só promova uma regra nova a bloqueio quando a SoT estiver atualizada, a regra for determinística e a calibração local mostrar redução de ruído/omissões sem falsos positivos excessivos.
4. **Publique sempre via PR + squash `[POLÍTICA ATUAL]`:** Mantenha `master` protegida, sem `push` direto, com revisão do diff e execução dos validadores aplicáveis antes do merge.

---

### 5. Sinais de saúde operacional para o mantenedor acompanhar

* **Zero drift entre `references/*` e execução:** Nenhuma tarefa delegada inventa estados fora de `F_IN..F_SYN`, viola `D3` ou marca `externa_nao_validada` como `done` sem prova local (`A-015`).
* **Baixo retrabalho de resumo (`R11`):** Poucas redelegações por resumo inválido porque `prompt_minimo`, `expected_evidence` e `done_when` foram definidos com clareza em `F_PLAN`/`F_ROUTE`.
* **Contexto limpo e previsível:** Uso disciplinado de `C0-C6`, `P0-P2`, `skill_path` + seções e registro explícito de truncamentos/lacunas.
* **Evolução mensurável (`[LACUNA L6]`):** Coleta gradual de logs/métricas reais no repositório para calibrar gatilhos, anti-triggers e gates ao longo dos ciclos.
