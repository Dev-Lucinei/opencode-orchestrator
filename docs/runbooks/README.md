# Runbooks — Plano de Expansão v2 (F1-F5) + Handoff (F6)

Status: draft (F6 consolidação) · Base: `c21fa8d` · Branch: `feat/remoto-f6-runbooks`

Este diretório consolida os **runbooks mínimos versionados por fase** (V2-R8) do Plano de Expansão v2 e o pacote de handoff operacional (F6).

## Índice

| Fase | Runbook | Foco | Artefatos principais (verificar em disco) |
|---|---|---|---|
| F1 | [`runbook-f1.md`](./runbook-f1.md) | Contratos (M2/M3/M4/M9/S14/S15/S16) | `contracts/transition-gate-v1.json`, `contracts/gate-result-v1.json`, `contracts/fsm-harness-adapter-v2.json`, `contracts/class-c-approval-v2.json`, `contracts/counter-store-v1.json`, `contracts/fsm.v1.json` + validadores `scripts/validate-*.py` |
| F2 | [`runbook-f2.md`](./runbook-f2.md) | Enforcement points + deny-by-construction (M6/M7) | `contracts/enforcement-points-f2.json`, `contracts/command-policy-f2.json`, `scripts/validate-enforcement-points-f2.py`, `scripts/validate-command-policy-f2.py` |
| F3 | [`runbook-f3.md`](./runbook-f3.md) | Wrapper report-only + control plane (M8) | `contracts/control-plane-f3.json`, `scripts/validate-control-plane-f3.py`, `scripts/gate-wrapper-f3.py` |
| F4 | [`runbook-f4.md`](./runbook-f4.md) | Motor FSM (transition-gates) + store contadores + guardas | `scripts/fsm-gate-motor-f4.py`, `scripts/counter-store-f4.py`, `contracts/transition-gate-v1.json`, `contracts/counter-store-v1.json` |
| F5 | [`runbook-f5.md`](./runbook-f5.md) | Hash-chained gate-result log + verify/replay + M8-b | `scripts/append-gate-result-log.py`, `scripts/verify-gate-result-log.py`, `scripts/validate-baseline-f0-m8b.py`, `contracts/gate-result-v1.json` |
| F6 | [`handoff-operacao.md`](./handoff-operacao.md) | Pacote de handoff operacional | Estado atual, lacunas abertas, próximo passo |

## Runbooks detalhados pré-existentes (referência, não alterados)

- `docs/RUNBOOK-F3-WRAPPER-CONTROL-PLANE.md`
- `docs/RUNBOOK-F4-FSM-MOTOR-STORE.md`
- `docs/RUNBOOK-F5-HASH-CHAIN-LOG-M8B.md`

## Convenções

- Cada runbook F1-F5 segue V2-R8: **propósito, pré-requisitos, comandos, stop (2-3), artefatos, owner, rollback, simulação**.
- Comandos citados apontam para scripts/alvos existentes na base; se um comando/artefato estiver ausente, o runbook deve declarar `[LACUNA]` (não inventar).
- Semântica de exit: `0` pass/allow, `2` blocked/violação, `3` malformado/erro/uso — **exit 3 nunca é PASS**.
- **M5 (PR #23 congelado):** `scripts/enforce-external-send-gates.py` e `scripts/external_send_harness.py` não devem ser alterados por PRs do v2.
- **[LACUNA runtime]:** sem interceptação interna de tool-call OpenCode; bypass fora do wrapper/motor é possível, detectável/auditável quando houver trilha.
