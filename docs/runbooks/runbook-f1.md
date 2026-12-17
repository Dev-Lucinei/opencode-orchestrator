# Runbook F1 — Contratos (M2/M3/M4/M9/S14/S15/S16, V2-R1/R4/R5/R6)

Status: draft (F6 consolidação) · Base: `c21fa8d` (branch `feat/remoto-f6-runbooks`) · Owner: code-implementer (F6)
Refs: `workspace/PLANO-EXPANSAO-GATES-V2.md` (F1, M1-M4, M9, S14-S16, V2-R1/R4/R5/R6/R8), `contracts/fsm.v1.json`, `references/fsm-orchestrator.md` (SoT)

## 1) Propósito

Operar e verificar os **contratos F1** do Plano v2 (sem motor/wrapper novo): catálogo de Resultado de Gate v1 (M4/S16), matriz adaptador FSM↔harness v2 (M3/V2-R1, sem tocar PR #23), schema de aprovação Classe C v2 (M9/V2-R5), spec transition-gate 13 eventos / 12 pares (M2/S15/V2-R4) e schema do store de contadores (S14/V2-R6).

Objetivo operacional: confirmar que os contratos versionados estão válidos e 1:1 com o SoT/`contracts/fsm.v1.json`, antes de qualquer enforcement F2+.

## 2) Pré-requisitos

- Repo clonado na base `c21fa8d`; Python 3.12+ (stdlib-only).
- Artefatos F1 presentes (somente leitura nesta fase):
  - Contratos: `contracts/gate-result-v1.json`, `contracts/fsm-harness-adapter-v2.json`, `contracts/class-c-approval-v2.json`, `contracts/transition-gate-v1.json`, `contracts/counter-store-v1.json`, `contracts/fsm.v1.json`.
  - Validadores: `scripts/validate-gate-result-v1.py`, `scripts/validate-fsm-harness-adapter-v2.py`, `scripts/validate-class-c-approval-v2.py`, `scripts/validate-transition-set.py`, `scripts/validate-counter-store-v1.py`, `scripts/validate-fsm-contract.py`, `scripts/validate-fsm-guards.py`.
  - SoT: `references/fsm-orchestrator.md`.
- **Proibido tocar (M5/PR #23 congelado):** `scripts/enforce-external-send-gates.py`, `scripts/external_send_harness.py`.
- `[LACUNA]` M1 (reclassificação Classe C: commit local = Classe B) é decisão normativa do plano; evidência de registro no SoT/ADR deve ser confirmada pelo mantenedor (não é automatizada por script F1).

## 3) Comandos

```bash
# 3.1 Transition-set (M2/S15/V2-R4) — 13 eventos / 12 pares, 1:1 com fsm.v1.json + SoT
python3 scripts/validate-transition-set.py
# esperado: exit 0; saída contém "OK transition-set events=13 pairs=12"

# 3.2 Matriz adaptador FSM<->harness v2 (M3/V2-R1) — correlação episode_id<->run_id/ext_id
python3 scripts/validate-fsm-harness-adapter-v2.py
# esperado: exit 0; "OK fsm-harness-adapter-v2 rows=9"

# 3.3 Contrato de Resultado de Gate v1 (M4/S16/V2-R6) — ver ajuda/contrato (validador requer --input)
python3 scripts/validate-gate-result-v1.py --help

# 3.4 Schema de aprovação Classe C v2 (M9/V2-R5) — ver ajuda (validador requer --input)
python3 scripts/validate-class-c-approval-v2.py --help

# 3.5 Store de contadores (S14/V2-R6) — ver ajuda (validador requer --store)
python3 scripts/validate-counter-store-v1.py --help

# 3.6 Contrato FSM vs schema + SoT (anti-drift; report-only no Makefile, mas comando existe)
python3 scripts/validate-fsm-contract.py --contract contracts/fsm.v1.json --schema schemas/fsm.v1.schema.json --fsm-sot references/fsm-orchestrator.md --budget-sot references/orcamento-contexto-adaptativo.md

# 3.7 Guardas FSM (fixture válida) — report-only por padrão no Makefile
python3 scripts/validate-fsm-guards.py --help

# 3.8 Confirmação M5 (diff vazio nos congelados PR #23)
git diff 25e5ba0 -- scripts/enforce-external-send-gates.py scripts/external_send_harness.py
```

Notas de fidelidade:
- `validate-gate-result-v1.py`, `validate-class-c-approval-v2.py` e `validate-counter-store-v1.py` exigem entrada (`--input`/`--store`); sem entrada o argparse encerra com exit 2 (uso). Isso confirma existência do comando, não conformidade de um payload. Para conformidade, fornecer um JSON/JSONL real do artefato.
- `validate-fsm-contract`/`validate-fsm-guards` também estão expostos como alvos `make validate-fsm-contract` e `make validate-fsm-guards` (report-only, existem no Makefile).

## 4) Stop (condições de parada)

1. **Stop de divergência SoT:** `validate-transition-set.py` retorna exit != 0, ou reporta eventos/pares diferentes de 13/12, ou falta par no SoT — não prosseguir; declarar lacuna e reconciliar com `references/fsm-orchestrator.md` + `contracts/fsm.v1.json` (SoT prevalece).
2. **Stop de contrato quebrado:** qualquer validador F1 retorna exit 3 (malformado/erro) em artefato versionado que deveria ser válido, ou exit 2 em contrato canônico sem mudança intencional.
3. **Stop de escopo/congelamento:** necessidade de alterar `scripts/enforce-external-send-gates.py` ou `scripts/external_send_harness.py` (M5) ou alterar o SoT/manifesto sem decisão Classe C — interromper e escalar.

## 5) Artefatos

| Artefato | Caminho | Papel |
|---|---|---|
| Resultado de Gate v1 (M4/S16) | `contracts/gate-result-v1.json` | Campos canônicos+alias, exit 0/2/3, perfis flat/hashiado |
| Validador gate-result | `scripts/validate-gate-result-v1.py` | Valida resultado de gate contra contrato |
| Matriz adaptador FSM↔harness v2 (M3) | `contracts/fsm-harness-adapter-v2.json` | Correlação episode_id<->run_id/ext_id; regras BLOCKED/FAILED/exit3 |
| Validador adaptador | `scripts/validate-fsm-harness-adapter-v2.py` | Valida matriz/colunas/regras |
| Schema aprovação Classe C v2 (M9) | `contracts/class-c-approval-v2.json` | Campos vinculantes (approver, ação, alvo/SHA, CI, scan, janela, nonce) |
| Validador Classe C | `scripts/validate-class-c-approval-v2.py` | Valida registro de aprovação (ausente/mismatch/expirado/reuso => exit 2) |
| Transition-gate spec (M2/S15) | `contracts/transition-gate-v1.json` | 13 eventos / 12 pares, precondition_observable, exit_on_block=2 |
| Validador transition-set | `scripts/validate-transition-set.py` | 1:1 com fsm.v1.json e pares do SoT |
| Store de contadores (S14) | `contracts/counter-store-v1.json` | Schema append-only/replayável (episódio/escopo/dispatch) |
| Validador counter-store | `scripts/validate-counter-store-v1.py` | Valida store/replay/hash esperado |
| FSM contrato | `contracts/fsm.v1.json` | Fonte de eventos/pares (13/12) |
| Validador FSM contrato | `scripts/validate-fsm-contract.py` | Anti-drift contrato vs schema vs SoT |
| Guardas FSM | `scripts/validate-fsm-guards.py` | Checa fixture de guardas/contadores (report-only) |

## 6) Owner

- **Execução/validação:** executor local/remoto (Classe B) — roda validadores e registra evidência.
- **Decisão normativa M1 (taxonomia Classe C):** Lucinei (mantenedor) — registrar no SoT/ADR.
- **Aprovação de mudança de contrato/SoT:** Classe C (Lucinei) — conforme política do repo.

## 7) Rollback

1. Reverter o commit/PR da fase F1 na branch: `git revert <sha>` (sem force-push; merge via PR).
2. Restaurar os contratos F1 para a versão anterior conhecida e reexecutar `python3 scripts/validate-transition-set.py` + `python3 scripts/validate-fsm-harness-adapter-v2.py` (exit 0).
3. Não alterar `scripts/enforce-external-send-gates.py` nem `scripts/external_send_harness.py` como parte de rollback (M5).

## 8) Simulação

Simulação executável (read-only, sem side-effect) na base `c21fa8d`:

```bash
python3 scripts/validate-transition-set.py
python3 scripts/validate-fsm-harness-adapter-v2.py
python3 scripts/validate-fsm-contract.py --contract contracts/fsm.v1.json --schema schemas/fsm.v1.schema.json --fsm-sot references/fsm-orchestrator.md --budget-sot references/orcamento-contexto-adaptativo.md
```

Resultado esperado (observado em 2026-12-16 nesta base):
- `validate-transition-set.py` => exit 0, `OK transition-set events=13 pairs=12` (pode emitir WARNING sobre nomes synthesize/accept não citados explicitamente no SoT; pares OK).
- `validate-fsm-harness-adapter-v2.py` => exit 0, `OK fsm-harness-adapter-v2 rows=9`.
- `validate-fsm-contract.py` => exit 0 quando contrato/schema/SoT estiverem alinhados (comando existe; saída pode incluir resumo do validador).

Simulação negativa (uso/malformado esperado):
```bash
python3 scripts/validate-class-c-approval-v2.py  # sem --input
```
Resultado esperado: exit 2 do argparse com mensagem de argumento obrigatório (evidência de que o comando existe; não é aprovação válida).

[Observação de fidelidade] Os validadores `validate-gate-result-v1.py` / `validate-class-c-approval-v2.py` / `validate-counter-store-v1.py` declaram "exit 3 = uso/erro/malformado" no header, mas o argparse retorna exit 2 quando faltam argumentos obrigatórios — divergência menor de implementação observada na base; o contrato semântico permanece "não é PASS".
