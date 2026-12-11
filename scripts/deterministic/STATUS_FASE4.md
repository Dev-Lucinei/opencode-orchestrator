# Fase 4 — concluída em 2026-12-11

> Status histórico (fase concluída). Estado atual consolidado: ver README.md e STATUS_DOCS.md.

## O que foi criado
- `scripts/deterministic/event_log.py` — persistência JSONL
  event-log.v1, sem duplicar a lógica do repo.
  - `build_event()`: monta evento com schema_version, event_id,
    ts, actor, event_type, entity, payload, redaction, correlation_id.
    run_id/trace_id/episode_id/goal_key/scope_key vão em payload
    (o schema não tem esses campos no root); trace_id também vai
    em correlation_id.
  - `validate_event_local()`: valida com
    `scripts/validate-event-log.py` via importlib, strict=True.
  - `append_event()`: escreve via `scripts/append-event-log.py`
    (validação, lock, idempotência por event_id, append atômico),
    mesmo CLI que `scripts/emit-fsyn-event.py` usa.
  - `EventLogWriter`: run_id/trace_id/episode_id/goal_key/scope_key
    + contador sequencial; event_id idempotente `fsm-<run_id>-<seq>`.
  - `fsm_log_to_events()`: converte `FSM.log` em memória em eventos.

## O que mudou no executor
- `orchestrator_fsm.py`: `FSM` ganhou `event_writer`, `episode_id`,
  `goal_key`, `scope_key`. `_record()` escreve no log em memória
  e, se houver writer, persiste — fail-open: falha no log não
  bloqueia a transição, o erro fica em `event_log_error` na entrada.
- Novo `FSM.persist_log(log_path)`: replay do log em memória como
  eventos event-log.v1 (duplicata é rejeitada por idempotência).

## Teste executado
```bash
cd workspace/opencode-orchestrator/scripts/deterministic
python3 run_tests.py
```
Resultado: `Ran 52 tests in 1.258s`, `OK`, exit 0
(45 da Fase 3 + 7 novos da Fase 4).
Primeira rodada falhou em 4 testes: `validate-event-log.py` usa
`@dataclass` e exige registro em `sys.modules` antes do
`exec_module` — corrigido em `event_log.py`, segunda rodada passou.
Exemplo verificado nos testes: caminho feliz persiste 6 linhas,
cada uma válida no schema do repo, com run_id/trace_id/episode_id
e event_id único; segunda escrita do mesmo event_id é rejeitada
como `duplicate_event_id`; dry-run não escreve.

## O que NÃO foi feito nesta fase
- Nenhuma alteração em `Makefile`, CI, pre-commit, `orchestrator-agent.md`,
  SoTs, `contracts/`, `install/`, nem nos scripts do repo.
- Log default é `/tmp/opencode/event-log.v1.jsonl` em sandbox;
  o default do repo (`~/.opencode/logs/...`) não foi usado.
- Não foram executados `make audit`, `pytest` do repo, `lint_prompts.py`,
  `install.sh` ou outros scripts do repo além de `append-event-log.py`
  e `validate-event-log.py`, no escopo autorizado da Fase 4.
- Nenhum commit, branch ou push (estado na data da fase; ver HEAD/working tree atual).
