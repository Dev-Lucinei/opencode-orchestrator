# Anatomia dos Logs de Task do OpenCode

## Localização dos Logs

```
<appDataDir>/brain/<conversationId>/.system_generated/tasks/<taskId>.log
```

Exemplo real:
```
/home/lucinei/.gemini/antigravity-cli/brain/6e2f39e5-b6b2-4467-9489-42e95e8eb0f0/.system_generated/tasks/task-106.log
```

> **Atenção:** O `<appDataDir>` padrão é `/home/lucinei/.gemini/antigravity-cli`. O `<conversationId>` é o ID da conversa **supervisora** (não do opencode).

---

## Comandos de Leitura de Log

```bash
# Ver total de linhas e as últimas 100
wc -l <task>.log && tail -100 <task>.log

# Ver apenas as últimas linhas (monitoramento rápido)
tail -80 <task>.log

# Ver início do log (sequência de boot)
head -50 <task>.log

# Buscar erros
grep -i "error\|exception\|failed\|traceback" <task>.log
```

---

## Estrutura Típica de um Log de Sessão do orchestrator-agent

### Fase de Boot (linhas iniciais)
```
[INFO] Iniciando orchestrator-agent
[INFO] Verificando manifesto de skills...
[INFO] Atualizando grafo de conhecimento...
[INFO] Instanciando gateway...
[INFO] Validando harness de qualidade...
[INFO] Boot concluído. Pronto para execução.
```

### Fase de Análise
```
[INFO] Lendo task_board.json do projeto architecture-improvements
[INFO] Identificadas 37 tarefas. Status: 5 completed, 1 in_progress, 31 pending
[INFO] Verificando artefatos no workspace...
[WARN] src/matcher/ não existe (TASK-AI41 marcada como completed — inconsistência)
```

### Fase de Execução
```
[INFO] Delegando TASK-AI32 para subagente @general
[INFO] Subagente @general: Implementando src/memory/migration.py
[INFO] migration.py criado com 287 linhas
[INFO] Atualizando task_board: TASK-AI32 → completed
```

### Fase de Compliance Audit
```
[INFO] Executando compliance-audit da Fase 2
[WARN] ADR-006: referência de commit ausente
[INFO] Corrigindo ADR-006 automaticamente...
[INFO] Re-auditando Fase 2... OK
```

---

## Interpretando Outputs do `manage_task list`

```json
{
  "tasks": [
    {
      "id": "task-106",
      "status": "running",
      "startedAt": "2026-05-24T21:05:43Z"
    }
  ]
}
```

| Status | Significado |
|--------|-------------|
| `running` | Ainda executando — agendar novo timer |
| `completed` | Terminou com sucesso — ler log para resultado |
| `failed` | Falhou — ler log para diagnóstico |
| (não aparece na lista) | Já foi coletado/encerrado |

---

## TaskId: Formato Completo vs Curto

O `manage_task(status)` pode requerer o ID completo com prefixo de conversationId:

```
# Formato curto (pode falhar)
task-106

# Formato completo (mais seguro)
6e2f39e5-b6b2-4467-9489-42e95e8eb0f0/task-106
```

**Estratégia segura:** usar sempre `manage_task(Action="list")` para obter o TaskId exato em vez de usar `manage_task(Action="status", TaskId=...)` diretamente.

---

## Leitura de Log de Tarefa Longa

Para tarefas longas (implementação de código, múltiplas subtarefas), o log pode ter centenas de linhas. Estratégia recomendada:

```bash
# 1. Verificar tamanho total
wc -l <task>.log

# 2. Se < 200 linhas: ler tudo
cat <task>.log

# 3. Se > 200 linhas: ler apenas o final relevante
tail -150 <task>.log

# 4. Para buscas específicas
grep -n "TASK-AI\|completed\|failed\|error" <task>.log | tail -30
```

---

## Logs de Múltiplos Tasks em Paralelo

Quando há múltiplos `opencode run` rodando (task-106 e task-118, por exemplo), verificar ambos:

```bash
# Verificar qual está ativo
ls -lt <appDataDir>/brain/<convId>/.system_generated/tasks/*.log | head -5

# Ler ambos os logs relevantes
tail -100 task-106.log
tail -100 task-118.log
```

---

## Sinal de Conclusão vs Travamento

**Log crescendo normalmente:** Tarefas progredindo — agendar novo timer.

**Log parou de crescer + task ainda "running":** Possível travamento. Estratégias:
1. Aguardar mais 60–90s (tasks longas podem ter pausas).
2. Se persistir, lançar nova instrução mais específica.
3. Como último recurso: `manage_task(Action="kill", TaskId="task-N")` e relançar.
