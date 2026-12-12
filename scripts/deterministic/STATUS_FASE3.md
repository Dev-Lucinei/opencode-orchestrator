# Fase 3 — concluída em 2026-12-11

> Status histórico (fase concluída). Estado atual consolidado: ver README.md e STATUS_DOCS.md.

## O que foi criado
- `scripts/deterministic/repo_validators.py` — adaptador, única
  ponte entre o executor e os validadores do repo. Nenhum arquivo
  do repo foi alterado.
  - `validate-fsm-guards.py`: importado por importlib (só define
    funções; `__main__` não executa) e usado via `evaluate(payload)`
    para G-H3, G-H4, G-H10, R11, D4, FAST_PATH, A-015.
  - `validate-subagent-summary.py`: validado via subprocesso com o
    mesmo CLI que o CI usa (`--input <tmpfile>`), porque `main()`
    não expõe uma função `validate(text)`. Saída "OK"/"INVALID"
    + erros. [LACUNA de API: se o repo fatorar main(), trocar o
    subprocesso por import direto, sem mudar esta interface.]

## O que mudou no executor
- `orchestrator_fsm.py`:
  - `eval_guard()` agora delega G-H3/G-H4/G-H10 ao repo e marca a
    origem no motivo (`repo:G-H3:...`). Se o repo não estiver
    disponível, usa o fallback local `_eval_guard_local()` e marca
    `fallback_local:` — nunca silencia a ausência.
  - G-H7/G-H8 continuam locais: não estão em EVALUATORS do repo
    (G-H8 só via D4 `skill_ativacao`).
  - Novo `eval_r11_repo(ctx)`: accept / redelegate_once / escalate,
    com fallback local.
  - `Ctx` ganhou `summary_present`, `summary_text` e `d4_counter`,
    para mapear o payload do repo.
- `summary_validator.py`: `validate()` local intacto; novos
  `validate_with_repo()` e `compare_with_repo()`, que comparam
  veredito local vs repo.

## Teste executado (só código próprio + os 2 validadores do repo)
```bash
cd workspace/opencode-orchestrator/scripts/deterministic
python3 run_tests.py
```
Resultado: `Ran 45 tests in 0.434s`, `OK`, exit 0
(32 da Fase 2 + 13 novos da Fase 3).
Primeira rodada falhou em 1 teste por erro no próprio teste
(faltava o evento `validate` para chegar a F_VAL); corrigido o
teste, segunda rodada passou.
Divergência encontrada e registrada: G-H3 do repo é mais estrito
que o local — rejeita `evidence_status` inválido como
`invalid_input`, enquanto o local passaria. O repo prevalece.

## O que NÃO foi feito nesta fase
- Nenhuma alteração em `Makefile`, CI, pre-commit, `orchestrator-agent.md`,
  SoTs, `contracts/`, `install/`, nem nos validadores do repo.
- Nenhum gate promovido: `validate-subagent-summary.py` continua
  report-only no CI, conforme `docs/ARCHITECTURE.md` §5.3 e o
  `AGENTS.md` do repo. Promoção só pelos critérios da matriz.
- Não foram executados `make audit`, `pytest` do repo, `lint_prompts.py`,
  `install.sh` ou qualquer outro script do repo além dos 2 validadores
  acima, no escopo autorizado da Fase 3.
- Nenhum commit, branch ou push (estado na data da fase; ver HEAD/working tree atual).
