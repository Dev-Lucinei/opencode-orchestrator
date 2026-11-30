# Padrões do Task Board — Atualização e Rebuild

## Estrutura do `task_board.json`

```json
{
  "project": "<nome>",
  "tasks": [
    {
      "id": "TASK-AI31",
      "title": "Auditoria dos bancos SQLite",
      "status": "completed",
      "phase": "3.1",
      "dependencies": ["TASK-AI23"],
      "log": "Mapeou 4 schemas: memory_store, memory_validator, watcher. Zero conflitos.",
      "result_path": ""
    }
  ]
}
```

Status válidos: `pending` | `in_progress` | `completed` | `failed`

---

## CLI do Orchestrator — Comandos Essenciais

```bash
# Ver status geral do projeto
python3 orchestrator.py --project <nome> status

# Atualizar status de uma tarefa
python3 orchestrator.py --project <nome> update <TASK-ID> <status> "<log>" "[result_path]"

# Exemplos reais
python3 orchestrator.py --project architecture-improvements update TASK-AI31 completed "Auditoria concluída. 4 schemas mapeados." ""
python3 orchestrator.py --project architecture-improvements update TASK-AI32 in_progress "Iniciando implementação de migration.py" ""
python3 orchestrator.py --project architecture-improvements update TASK-AI32 failed "Erro: módulo src.memory não existe" ""
```

> ⚠️ **NUNCA editar o `task_board.json` diretamente.** Usar exclusivamente o CLI `orchestrator.py`.

---

## Script `_rebuild_board.py` — Comportamento e Limitações

O script `_rebuild_board.py` é estático: recria o board com **valores fixos pré-programados**, independente do estado real do workspace.

**O que o rebuild faz:**
- Recria todas as 37 tarefas originais do projeto.
- Define `Fase 1.x` como `in_progress`.
- Define todas as demais tarefas como `pending`.

**O que o rebuild NÃO faz:**
- Não inspeciona o workspace para detectar implementações já existentes.
- Não preserva logs de execuções anteriores.
- Não resolve conflitos com artefatos já criados.

### Fluxo correto pós-rebuild

```
1. Executar _rebuild_board.py
2. Inspecionar workspace (ls, grep, import test)
3. Para cada tarefa já implementada:
   python3 orchestrator.py --project <nome> update <TASK-ID> completed "<evidência>" ""
4. Apenas então prosseguir com a automação das tarefas pendentes
```

---

## Consistência entre Board e Workspace

O `task_board.json` é a **única fonte de verdade para coordenação**, mas não para verificação de conclusão real. Antes de confiar num status `completed`, sempre verificar:

| Verificação | Comando |
|-------------|---------|
| Arquivo existe | `ls -la src/<modulo>/<arquivo>.py` |
| Arquivo tem conteúdo | `wc -l src/<modulo>/<arquivo>.py` |
| Import funciona | `python3 -c "from src.<m>.<a> import <Classe>; print('OK')"` |
| Testes passam | `.venv/bin/pytest tests/unit/<modulo>/ -v` |

---

## Desbloquear Dependências em Cadeia

No `task_board.json`, tarefas com `dependencies` só saem de `pending` quando todas as dependências estão `completed`. Se o rebuild criou um estado inconsistente, forçar a atualização das dependências já implementadas antes de invocar o orquestrador.

```bash
# Atualizar múltiplas tarefas de uma vez via prompt ao orchestrator:
opencode run --agent orchestrator-agent \
  "Atualize o status de TASK-AI12, TASK-AI21, TASK-AI22, TASK-AI23 para 'completed', \
   pois suas implementações já existem no workspace."
```

---

## Armadilha: ADR sem Referência ao Commit

Um ADR de arquivamento (ex: ADR-006) **deve conter a referência ao commit de remoção** para passar no compliance-audit. Se o audit falhar com "referência de commit ausente":

```bash
# Verificar qual commit removeu o módulo
git log --oneline --all -- src/<modulo>/

# Adicionar ao ADR:
# > Implementado no commit `<hash>` — remoção de src/<modulo>/
```

O orchestrator, ao detectar a inconsistência, corrige automaticamente e re-audita.
