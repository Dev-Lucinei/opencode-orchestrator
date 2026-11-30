---
name: monitor-opencode
type: skill
description: >
  Esta skill deve ser usada quando o usuário pede para "monitorar a execução do
  orchestrator-agent", "acompanhar tarefas do opencode", "verificar o progresso
  das tasks", "supervisionar a execução em segundo plano" ou quando um agente
  precisa orquestrar e observar loops de execução do `opencode run` sem bloquear
  o contexto principal.
version: 1.0.0
tags:
  - devops
  - agent
  - workflow
  - cli
  - admin
---

# Monitoramento de Execução do orchestrator-agent via OpenCode

Esta skill codifica o padrão completo de **supervisão não-bloqueante** de sessões `opencode run` para o `orchestrator-agent`, aprendido a partir de execuções reais no projeto `architecture-improvements`.

## Conceito Central: Monitoramento Reativo

O padrão correto de monitoramento é **reativo, não baseado em polling ativo**:

```
opencode run → background task → schedule(timer) → wake → manage_task list → ler log → reportar → schedule(próximo timer)
```

> **Nunca** use loops `while True` ou polling manual em série. O sistema acorda automaticamente via timer `schedule`.

---

## Passo 1 — Iniciar a Execução em Segundo Plano

```bash
opencode run --agent orchestrator-agent "<PROMPT_DA_MISSÃO>"
```

- `WaitMsBeforeAsync: 10000` — aguardar 10 segundos para capturar mensagens iniciais antes de enviar para background.
- Anotar o `TaskId` retornado (ex: `task-106`).
- O processo vai para o background; **não bloqueia** o agente supervisor.

**Exemplo de prompt padrão para o orchestrator:**
```
"Verifique o status do projeto <nome> e execute as tarefas pendentes."
```

---

## Passo 2 — Agendar o Primeiro Timer

Imediatamente após lançar o `opencode run`, agendar um timer de 30–45 segundos:

```
schedule(DurationSeconds="30", Prompt="Verificar se o opencode terminou a execução do projeto <nome>.")
```

- Encerrar o turno atual (não chamar mais ferramentas).
- O sistema desperta automaticamente quando o timer expira **ou** quando o processo envia output.

---

## Passo 3 — Ciclo de Verificação ao Despertar

Ao receber o wake-up, executar **nesta ordem**:

### 3a. Listar tarefas ativas
```
manage_task(Action="list")
```
Confirmar se o task ainda está rodando ou se já terminou.

### 3b. Verificar log do task
```bash
# Caminho canônico dos logs de task:
<appDataDir>/brain/<conversationId>/.system_generated/tasks/<taskId>.log

# Comandos úteis:
wc -l <task>.log && tail -100 <task>.log
tail -150 <task>.log
```

### 3c. Verificar estado real do board
```bash
python3 orchestrator.py --project <nome> status 2>&1 | head -40
```

### 3d. Verificar existência de artefatos criados
```bash
ls -la src/<modulo>/<arquivo>.py 2>/dev/null || echo "ARQUIVO AINDA NÃO EXISTE"
```

### 3e. Validar import do artefato (sanity check)
```bash
python3 -c "from src.<modulo>.<arquivo> import <Classe>; print('OK')" 2>&1
```

---

## Passo 4 — Decidir Próxima Ação

Após a verificação, há três cenários:

| Situação | Ação |
|----------|------|
| Task ainda rodando | Agendar novo timer (60s) e encerrar turno |
| Task concluiu com sucesso | Reportar resultado e lançar próxima instrução se necessário |
| Task falhou ou travou | Ler final do log, identificar causa, lançar nova instrução corretiva |

---

## Passo 5 — Lançar Instrução Corretiva ou de Continuidade

Quando o board está inconsistente (tarefas marcadas como feitas, mas artefatos ausentes), usar o padrão:

```bash
opencode run --agent orchestrator-agent \
  "Atualize o status de <TASK-IDs> para 'completed' no task_board, pois suas \
   implementações já existem no workspace. Em seguida, prossiga com a execução \
   da Fase N de forma automatizada."
```

Para reset total do board:
```bash
opencode run --agent orchestrator-agent \
  "Resete o task board do projeto <nome> usando o script _rebuild_board.py e \
   execute as tarefas pendentes a partir da Fase N."
```

---

## Cadência de Timers Recomendada

| Fase do ciclo | DurationSeconds |
|---------------|----------------|
| Boot e verificação inicial | 30s |
| Execução de task simples | 45s |
| Execução de task complexa (implementação de código) | 60–90s |
| Verificação final de artefato | 30s |

---

## Relatório de Monitoramento — Template

Ao reportar ao usuário, usar este formato:

```markdown
## 📊 Status Atual — `<projeto>`

| Tarefa | Status | Descrição |
|--------|--------|-----------|
| `TASK-XXX` | ✅ completed | Descrição |
| **`TASK-XXX`** | 🔄 **in_progress** | **Descrição ← atual** |
| `TASK-XXX` | ⏳ pending | Aguardando desbloqueio em cadeia |

## 🔍 O que o orquestrador fez nesta rodada:
1. ...
2. ...

Agendei um timer de Ns para verificar se <TASK-ID> foi concluída.
```

---

## Armadilhas Conhecidas

### ❌ task_board.json pode mentir
O `task_board.json` pode estar marcado como `completed` sem que o código tenha sido criado. **Sempre verificar a existência física dos artefatos** (`ls`, `wc -l`, import test) antes de confiar no status do board.

### ❌ `_rebuild_board.py` é estático
Ao executar `_rebuild_board.py`, o script recria o board com valores padronizados (`in_progress` para a Fase 1.x, `pending` para o restante). Tarefas já implementadas precisam ter seus status atualizados **manualmente** via `orchestrator.py update` antes de prosseguir.

### ❌ Não fazer polling em loop
Nunca chamar `manage_task(status)` em loop sem encerrar o turno entre verificações. O sistema reativo acorda automaticamente — não existe necessidade de polling ativo.

### ✅ Regra de ouro do TaskId
O TaskId completo inclui o conversationId como prefixo: `<conversationId>/task-N`. Usar apenas `task-N` pode falhar em `manage_task(status)` — preferir `manage_task(list)` para verificar a lista e obter o ID completo.

---

## Variáveis de Ambiente Úteis

| Variável | Efeito |
|----------|--------|
| `OPENCODE_DISABLE_PROJECT_CONFIG=1` | Ignora `.opencode/` local (útil para debug) |
| `OPENCODE_PURE=1` | Executa sem skills externas |
| `OPENCODE_DISABLE_EXTERNAL_SKILLS=1` | Desabilita skills de terceiros |
| `OPENCODE_CONFIG=/path/to/config.json` | Aponta para config alternativa |

---

## Fluxo Completo — Diagrama

```
Usuário pede monitoramento
         ↓
opencode run --agent orchestrator-agent "<missão>"  (WaitMs=10s)
         ↓
schedule(30s) → encerrar turno
         ↓ (timer ou output do processo)
manage_task list → verificar status
         ↓
tail -N <task>.log → ler progresso
         ↓
orchestrator.py status → verificar board
         ↓
ls / import test → confirmar artefatos
         ↓
┌── Task rodando ──→ schedule(60s) → encerrar turno
│── Task falhou  ──→ diagnosticar log → opencode run (corretivo)
└── Task ok      ──→ reportar → opencode run (continuidade) ou encerrar
```

> Para detalhes dos padrões de instruções do `orchestrator-agent` e estrutura do `task_board.json`, consulte:
> - **`references/task-board-patterns.md`** — padrões de atualização e rebuild do board
> - **`references/log-anatomy.md`** — como interpretar os logs de task do opencode
