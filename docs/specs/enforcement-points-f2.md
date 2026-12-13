# Spec — Enforcement Points F2 (M6)

Status: draft (F2, Plano de Expansão v2)
Data: 2026-12-12
Owner: code-implementer (F2)
Refs: `docs/PLANO-EXPANSAO-GATES-V2.md` (M6, M7, §4), `contracts/enforcement-points-f2.json`, `scripts/validate-enforcement-points-f2.py`

## 1. Objetivo

Declarar, por gate conhecido, o `enforcement_point` (onde o gate executa/bloqueia), o `mode` esperado e a ação em violação. Esta spec cobre:

- Gates RC-A..RC-D do PR #23 (congelados) — `scripts/enforce-external-send-gates.py`.
- Gates FSM/F2 relevantes ao wrapper canônico (F1 report-only + F2 command-policy).
- Wrapper canônico F3 (M6): `F3-gate-wrapper` (report-only; modo efetivo autorizado pelo control plane, M8).

Nenhum contrato F1 é alterado. Nenhum script congelado do PR #23 é alterado.

## 2. Declaração obrigatória (M6 / [LACUNA runtime])

> **Fora do wrapper, o bypass é detectável/auditável quando houver trilha, e permanece possível — [LACUNA runtime] declarada. Nenhum teste afirma que contornar o gate é impossível.**

- `[LACUNA runtime]` (aberta por desenho): não há interceptação interna de tool-call do OpenCode.
- O que o v2 garante (verificável): se o caminho canônico/wrapper for usado, o gate bloqueia (exit 2) ou rejeita malformado (exit 3).
- O que o v2 NÃO garante: que o modelo chamará o wrapper/motor; que um bypass fora do wrapper é impossível.
- Mitigação: wrapper canônico obrigatório por política/CI/pre-commit + trilha auditável (JSONL/artefatos) quando o wrapper é usado.

## 3. Taxonomia de enforcement points

| enforcement_point | Significado | Exemplos |
|---|---|---|
| `wrapper_cli_pre_send` | Wrapper CLI invocado antes de qualquer envio externo | RC-A/RC-B/RC-C |
| `wrapper_cli_pre_send_post_capture` | Wrapper CLI antes do envio e/ou após captura para reconciliar | RC-B-fingerprint |
| `wrapper_cli_pre_merge_or_post_capture` | Wrapper CLI antes de aceitar/mergear ou pós-captura de evidência | RC-D-bundle |
| `wrapper_cli_pre_dispatch` | Wrapper CLI antes de despachar/execução de comando | F2-command-policy |
| `ci_pre_merge_and_wrapper_validation` | CI/pre-merge e/ou validação por wrapper (report-only ou enforcing conforme control plane) | validadores F1 |
| `ci_pre_merge_and_wrapper_pre_class_c` | CI/pre-merge e wrapper antes de ação Classe C | F1-class-c-approval-v2 |

## 4. Matriz de gates (fonte: `contracts/enforcement-points-f2.json`)

| gate_name | family | enforcement_point | mode esperado | violação | malformado | PR23 congelado |
|---|---|---|---|---:|---:|---:|
| RC-A-preflight | RC-A | wrapper_cli_pre_send | enforcing | exit 2 bloqueia envio | exit 3 para/sem side-effect | sim |
| RC-A-retry-guard | RC-A | wrapper_cli_pre_send | enforcing | exit 2 bloqueia retry | exit 3 para/sem side-effect | sim |
| RC-B-hash | RC-B | wrapper_cli_pre_send | enforcing | exit 2 bloqueia envio | exit 3 para/sem side-effect | sim |
| RC-B-approval | RC-B | wrapper_cli_pre_send | enforcing | exit 2 bloqueia envio sem aprovação válida | exit 3 para/sem side-effect | sim |
| RC-B-fingerprint | RC-B | wrapper_cli_pre_send_post_capture | enforcing | exit 2 bloqueia duplicata/inconsistência | exit 3 para/sem side-effect | sim |
| RC-C-plan-gate | RC-C | wrapper_cli_pre_send | enforcing | exit 2 bloqueia dispatch | exit 3 para/sem side-effect | sim |
| RC-D-bundle | RC-D | wrapper_cli_pre_merge_or_post_capture | enforcing | exit 2 bloqueia aceite | exit 3 para/sem side-effect | sim |
| F2-command-policy | F2-M7 | wrapper_cli_pre_dispatch | enforcing | exit 2 bloqueia comando | exit 3 rejeita malformado | não |
| F1-gate-result-v1 | F1-M4 | ci_pre_merge_and_wrapper_validation | report-only | exit 2 (reporta/bloqueia conforme control plane) | exit 3 para/sem side-effect | não |
| F1-transition-gate-v1 | F1-S15 | ci_pre_merge_and_wrapper_validation | report-only | exit 2 | exit 3 | não |
| F1-fsm-harness-adapter-v2 | F1-M3 | ci_pre_merge_and_wrapper_validation | report-only | exit 2 | exit 3 | não |
| F1-class-c-approval-v2 | F1-M9 | ci_pre_merge_and_wrapper_pre_class_c | report-only | exit 2 | exit 3 | não |
| F1-counter-store-v1 | F1-S14 | ci_pre_merge_and_wrapper_validation | report-only | exit 2 | exit 3 | não |
| F3-gate-wrapper | F3-M6 | wrapper_cli_pre_dispatch | report-only | exit 2 (reporta/bloqueia conforme control plane) | exit 3 para/sem side-effect | não |

## 5. Regras de violação (semântica)

- **exit 0**: pass/permitido.
- **exit 2**: violação/bloqueio de política (falha fechada). Não autoriza side-effect.
- **exit 3**: malformado/uso/erro interno. **Nunca é PASS**. Não autoriza side-effect nem retry automático cego.
- **Report-only**: observa/registra; não é proteção (M7/M8). Promoção para enforcing só via control plane (M8, fora de F2).

## 6. F2 command-policy (M7) — resumo

O gate `F2-command-policy` aplica deny-default no wrapper canônico:

- O que não está explicitamente permitido é bloqueado (exit 2).
- Comando malformado é rejeitado pelo parser (exit 3).
- `bash -lc`, `python -c`, pipe, subshell e redirecionamento fora da allowlist retornam exit 2.
- Parser determinístico, sem shell execution.
- Contrato: `contracts/command-policy-f2.json`. Validador: `scripts/validate-command-policy-f2.py`.

## 7. Limites explícitos

- Não cobre interceptação runtime (LACUNA runtime).
- Não promove gates report-only para enforcing (M8/F3-F5).
- Não altera contratos F1 nem scripts congelados PR #23.
- Dependência F-1 (spike de viabilidade da interceptação): **não dispensada** por Lucinei no state/decisão registrada neste contexto; F2 registra a lacuna e não assume interceptação.
