# Referência Sob Demanda — Delegação Gerencial, Memória e Board

Carregue este documento **somente** quando houver demanda de **EXECUÇÃO gerencial** (`gerente-projeto`, `gerente-produto`, `tech-lead`), uso de `task_board.json` ou check-in de memória de decisões.

---

## 1. Contrato de Delegação Gerencial (`delegation_plan`)

Em demanda de **EXECUÇÃO** (não consulta simples), o gestor retorna o bloco JSON abaixo além da saída de domínio e do Resumo do Subagente (`$OPENCODE_HOME/references/contrato-resumo-subagentes.md`):

```json
{
  "delegation_plan": {
    "owner_role": "gerente-produto | gerente-projeto | tech-lead",
    "objective": "objetivo da entrega",
    "subtasks": [
      {
        "id": "T1",
        "agent": "nome-do-subagente-existente",
        "objective": "objetivo da subtarefa",
        "scope": "escopo da subtarefa",
        "depends_on": [],
        "deliverable": "entregável esperado",
        "expected_evidence": ["tipo:arquivo|diff|log|comando; localização; critério de verificação"],
        "done_when": ["critério verificável 1"],
        "risks": ["risco ou restrição"],
        "pending_decisions": ["decisão pendente, se houver"],
        "mission_contract": {
          "skill_path": "(obrigatório quando aplicável para @general)",
          "allowed_inputs": ["..."],
          "expected_outputs": ["..."],
          "forbidden_actions": ["..."],
          "local_validation_required": true
        },
        "context_budget": {
          "class": "C0|C1|C2|C3|C4|C5|C6",
          "max_input_tokens_est": 2500,
          "max_output_tokens_est": 600,
          "priority_evidence": ["paths", "arquivo:linha", "comandos", "IDs"],
          "truncation_policy": "P5->P4; registrar truncamento aplicado; preservar P0-P2"
        }
      }
    ],
    "integration_criteria": ["critérios que o gestor verificará ao integrar"],
    "transversal_handoffs": [
      {"from": "gerente-produto", "to": "tech-lead", "payload": "o que será passado"}
    ],
    "scope_key": "(opcional) <projeto>|<task_or_dispatch>|<artifact_or_contract_ref>",
    "episode_id": "(opcional) <scope_key>|<skill_or_flow>|<artifact_ref_or_hash>|<attempt_n>",
    "skill_activation": "(opcional) {skill, trigger, skill_path, episode_id}"
  }
}
```

Regras:
- O gestor **não** invoca subagentes diretamente (limitação do runtime); o Orchestrator despacha cada subtarefa e devolve os resultados ao gestor para integração antes de responder ao usuário.
- `agent` deve existir em `$OPENCODE_HOME/agent/` (ou `@explore`/`@general`). Agente inexistente ⇒ bloqueio.
- `context_budget` é **opcional** por subtarefa (compatível), mas recomendado para delegações C5 e tarefas C2-C6. Quando presente, o Orchestrator/delegado deve respeitar o budget e o delegado deve registrar `truncamento` no Resumo do Subagente (R8-R10 do contrato). Default: C5. Ver `$OPENCODE_HOME/references/orcamento-contexto-adaptativo.md`.
- `expected_evidence` é **obrigatório** por subtarefa (BL-014): declarar tipo, localização esperada e critério de verificação para suportar `done` (R3).
- `mission_contract` é **obrigatório** quando `agent == "@general"` e a tarefa envolver skill externa, web bridge, PSIO, ou output não-trivial; opcional nos demais casos.
- Retorno de subtarefa: `done|blocked|partial` conforme contrato; resumo ausente/inválido ⇒ re-delegação única pelo Orchestrator (R11).
- Não substituir a decomposição do gestor por lista própria, salvo conflito, agente inexistente ou violação de guardrail.

---

## 2. Bridge: Backlog → `task_board.json` (Condicional)

Aplicável **somente** em projetos que utilizam `~/.agents/orchestrator.py` + `task_board.json` (no projeto `sdlc-agentico`, use `sdlc-mcp` / `src.sdlc_cli`):

- Entrada do `planner`: tabela Markdown (`Status | ID | Tarefa | Domínio | O | P | M | C | E`).
- Saída `task_board.json`: lista `tasks[]` com `id`, `title`, `status`, `dependencies`, `domain`, `estimates`, `input_data`, `output_log`, `result_path`.
- Inicialização/ingestão (apenas se `~/.agents/orchestrator.py` existir):
  - `python3 ~/.agents/orchestrator.py --project <nome> init`
  - `python3 ~/.agents/scripts/ticket_ingestor.py --project <nome> --file <caminho_tickets.json>`
- **Nunca** editar `task_board.json` diretamente; usar `orchestrator.py --project <nome> update <task_id> <status> "<log>" "[result_path]"`.

---

## 3. Memória de Decisão e Check-in Proativo

- Se existirem `$AGENTS_DOCS_HOME/operations/decisions.md` e `$AGENTS_DOCS_HOME/adr/core/INDEX.md`, ler antes de aceitar execução para reportar `Decisões abertas: N | ADRs ativos: M` (em `sdlc-agentico`, a fonte canônica é `.agents/DECISIONS.md`).
- **Check-in proativo**: se detectar tasks bloqueadas sem atualização, dependências pendentes ou `[LACUNA]` acumulada, reportar `Status Proativo`; pedir confirmação antes de prosseguir **somente quando `status ∈ {blocked, partial}` ou houver gate Classe C aplicável** (`t8.DP-2=i`), caso contrário prosseguir após reportar.

---

## 4. Lotes, Paralelismo e WIP (D3 — fonte canônica)

> **SoT desta seção:** `delegacao-e-board.md §4`. `fsm-orchestrator.md`, `orchestrator-agent.md` e demais documentos devem referenciar esta seção; não duplicar regras normativas.

### 4.1 Definições

| Conceito | Definição | Critério verificável |
|---|---|---|
| **WIP por subagente** | Máximo de tarefas em execução simultânea atribuídas ao mesmo subagente. | `WIP=1` por subagente. Não iniciar nova tarefa no mesmo subagente antes de `done/blocked/partial` validado (R1-R11) ou replanejamento explícito. |
| **Tarefa independente** | Tarefa cujo resultado não depende de artefato/decisão de outra tarefa do mesmo lote e que pode ser validada isoladamente. | `depends_on` vazio para o lote e sem pré-condição implícita de saída de outra tarefa do lote. |
| **Arquivos em comum / sobreposição** | Duas tarefas tocam o mesmo path, geram saída no mesmo arquivo, ou exigem edição concorrente no mesmo contrato/artefato. | Interseção não vazia entre paths/artefatos alvo, `expected_outputs`, ou arquivos de lock implícito (ex.: mesmo `task_board.json`, mesmo módulo sem merge seguro). |
| **Lote paralelo** | Conjunto de dispatches iniciados na mesma janela de planejamento para subagentes distintos, sem dependência interna. | Somente quando elegível por §4.2; cada dispatch tem `expected_evidence` e budget próprios. |
| **Particionamento** | Divisão de backlog elegível em lotes sequenciais, preservando dependências e rastreabilidade. | Lotes executados em ordem; próximo lote só após validação/síntese do lote anterior ou critério explícito do gestor. |

### 4.2 Elegibilidade e tamanho

| Cenário | Estratégia | Condições |
|---|---|---|
| 1-2 tarefas independentes | **Serial por padrão** | Paralelo só se houver ganho claro e custo de coordenação baixo; manter WIP=1/subagente. |
| 3-5 tarefas independentes, sem arquivos em comum | **Paralelo permitido** | Máx. 5 dispatches paralelos no lote; WIP=1 por subagente; sem sobreposição de paths/artefatos; evidência esperada por tarefa. |
| >5 tarefas independentes elegíveis | **Particionar** | Dividir em lotes de 3-5; executar lotes sequencialmente; reavaliar dependências/arquivos em comum a cada lote. |
| Qualquer dependência ou arquivo em comum | **Serial ou particionado por dependência** | Respeitar `depends_on`; não paralelizar tarefas com sobreposição. |

### 4.3 Regras operacionais

- **Independência declarada:** o plano/`delegation_plan` deve tornar verificável a independência (paths, `depends_on`, artefatos). Na dúvida, tratar como dependente (`[LACUNA]` se necessário) e serializar.
- **Sem paralelismo implícito:** ausência de conflito declarado não autoriza paralelismo quando houver risco plausível de sobreposição; exigir evidência de paths/escopo.
- **Falha em lote:** falha de uma tarefa não cancela automaticamente outras sem avaliação; efeitos já persistidos seguem R7. Replanejar lote seguinte com base em `F_VAL`.
- **Rastreabilidade:** cada tarefa do lote mantém resumo próprio (R1-R11), refs/evidência e, quando aplicável, `episode_id`/`scope_key`.
- **Compatibilidade com K6 do prompt-architect:** K6 trata batching homogêneo dentro de uma execução de subagente no fluxo de prompts; esta seção governa dispatch/paralelismo do orchestrator. Não confundir os conceitos.
