# Fase 7 — concluída em 2026-12-11

> Status histórico (fase concluída). Estado atual consolidado: ver README.md e STATUS_DOCS.md.

Validação do executor contra fixtures e funcionalidades reais do repo.
Nenhum arquivo do repo fora de `scripts/deterministic/` foi alterado.

## Fixtures usadas (lidas, não copiadas)
- `tests/fixtures/fsm-guards/{valid,invalid}.json`
- `tests/fixtures/event-log/{valid,invalid}.jsonl`, `append-event.json`
- `tests/fixtures/s3-payload-real/dp4-summary/*.md` (6)
- `tests/fixtures/s3-payload-real/mission-contract/*.json` (4)
- `tests/fixtures/s3-payload-real/delegation-plan/*.json` (4)

## Resultados — concordância executor vs repo

| Área | Casos | Resultado |
|---|---|---|
| DP4 summaries (R1-R11) | 6 | 6/6 concordância, mensagens de erro idênticas |
| Mission contracts standalone | 4 | 4/4 concordância de veredito |
| Delegation plans | 4 | 3/4 diretos; 1 divergência documentada (abaixo) |
| FSM guards fixtures | 2 | valid G-H3 → allow; invalid A-015 → block_done_unvalidated_external |
| Event-log fixtures | 3 eventos | valid 2/2 passam; invalid falha por `event_type` ausente |

### Divergência documentada — `[LACUNA]` no schema aninhado do repo
`tests/fixtures/s3-payload-real/delegation-plan/valid-with-mission-contract.json`:
o executor rejeita o `mission_contract` (falta `expected_evidence` e
`objetivo`/`objective`), enquanto `validate-contract-schemas.py --type
delegation-plan` aceita (exit 0). O mesmo contrato, validado como
`--type mission-contract`, é rejeitado pelo próprio repo (exit 1).
Ou seja: o executor segue o schema standalone
`schemas/mission-contract.v1.schema.json` e o SoT
`references/contrato-missao-general.md`, que exigem esses campos;
o schema aninhado de delegation-plan é mais frouxo. Não é bug do
executor; é lacuna no schema aninhado. Não afrouxei o executor para
"passar" na fixture — a divergência fica registrada aqui e no teste.

### Lacuna de cobertura do executor
O executor ainda não valida a estrutura de delegation-plan em si
(campos obrigatórios por subtarefa: scope, depends_on, deliverable,
expected_evidence, done_when, risks). Só valida `mission_contract`
quando `agent == "@general"`. Por isso
`invalid-missing-fields.json` (subtarefa incompleta de
`@code-implementer`) é rejeitado pelo repo, mas não pelo validador
de mission-contract — fora do escopo dele. Candidato a trabalho
futuro, não correção da Fase 7.

## Suíte pytest do repo (validadores ligados)
O python do sistema não tem pytest (PEP 668 impede `pip install`
global). Criei venv isolado em `/tmp/venv-pytest` (não no repo) e
rodei só os testes dos validadores ligados ao executor:
```bash
/tmp/venv-pytest/bin/python -m pytest -q \
  tests/test_validate_fsm_guards.py \
  tests/test_validate_subagent_summary.py \
  tests/test_wired_validators.py \
  tests/test_event_log_s5.py \
  tests/test_validate_contract_schemas.py \
  tests/test_emit_fsyn_event.py
```
Resultado: **113 passed in 7.97s**, exit 0. Não rodei o pytest
inteiro do repo (inclui lint/install/smoke e outros gates fora do
escopo da Fase 7); isso fica para validação mais ampla se Lucinei
quiser.

## Testes novos do executor
`scripts/deterministic/tests/test_real_fixtures.py` (7 testes):
```bash
cd workspace/opencode-orchestrator && make deterministic
# Ran 70 tests in 6.162s — OK, exit 0 (63 da Fase 6 + 7 novos)
make validate-deterministic  # exit 0
python3 scripts/validate-gates-matrix.py --root . --verbose  # exit 0
```
Ajuste colateral: o teste da Fase 6 que assertava `Ran 63 tests`
passou a usar regex (`Ran \d+ tests`), porque o total muda a cada
fase — o veredito é o que importa.

## O que NÃO foi feito nesta fase
- Nenhuma mudança de lógica no executor para "passar" em fixture;
  a única divergência encontrada foi registrada, não mascarada.
- Nenhum commit, branch ou push (estado na data da fase; ver HEAD/working tree atual). Nenhum gate promovido.
