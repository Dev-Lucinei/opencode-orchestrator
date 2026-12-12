# Fase 5 — concluída em 2026-12-11

> Status histórico (fase concluída). Estado atual consolidado: ver README.md e STATUS_DOCS.md.

## O que mudou no prompt (só o ponto de decisão)
- `orchestrator-agent.md` §3.9, 1 bullet novo:
  "Executor determinístico (consulta obrigatória antes de mudar de
  estado)" — consultar `scripts/deterministic/fsm_cli.py` com
  `contracts/fsm.v1.json`, sem duplicar a tabela de transições no
  prompt; SoT normativo continua sendo `references/fsm-orchestrator.md`.
  Se o executor bloquear, não mudar de estado, registrar o motivo,
  seguir a decisão de F_VAL e persistir no event-log quando `--log`
  for informado. Se o executor não estiver disponível, registrar
  `[LACUNA]` e seguir o SoT em texto, sem afirmar validação
  determinística.
- `orchestrator-agent.md` §5, 1 linha nova referenciando
  `scripts/deterministic/fsm_cli.py` + `contracts/fsm.v1.json`.
- Nenhuma outra seção do prompt foi alterada; nenhuma tabela
  (estados, transições, guardas, D4, P9) foi duplicada no prompt.

## CLI criado para tornar a instrução executável
- `scripts/deterministic/fsm_cli.py` — wrapper fino sobre FSM +
  repo_validators + event_log. Exemplo:
  `python3 $OPENCODE_HOME/scripts/deterministic/fsm_cli.py --event classify --state F_IN --ctx '{"evidence_status": "current"}'`
  Saída JSON `{"ok", "state", "from", "to", "log", "event_log"}`;
  exit 0 aceita, 1 bloqueada/inválida, 2 uso/parse.

## Testes executados
```bash
cd workspace/opencode-orchestrator/scripts/deterministic
python3 run_tests.py
```
Resultado: `Ran 58 tests in 1.728s`, `OK`, exit 0
(52 da Fase 4 + 6 novos da Fase 5).

## Lint do repo (verificação, não gate desta fase)
```bash
cd workspace/opencode-orchestrator
python3 scripts/lint_prompts.py --root .
```
Resultado: exit 1, com 1 único erro, não relacionado à Fase 5:
`R01 AGENTS.md:1 [ERRO] instrucoes canonicas ausentes: /home/hatch/.config/opencode/AGENTS.md`
É erro ambiental/preexistente (o sandbox não tem
`~/.config/opencode/AGENTS.md`); nenhum erro menciona
orchestrator-agent.md, fsm_cli, deterministic ou §3.9.
Não foi alterado Makefile/CI/pre-commit para contorná-lo.

## O que NÃO foi feito nesta fase
- Nenhuma alteração em `Makefile`, CI, pre-commit, SoTs,
  `contracts/`, `install/`, nem em outros prompts/subagentes.
- Nenhum gate promovido; nenhum commit, branch ou push (estado na data da fase; ver HEAD/working tree atual).
