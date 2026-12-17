# Runbook F2 — Enforcement points + Command Policy deny-by-construction (M6/M7, V2-R2)

Status: draft (F6 consolidação) · Base: `c21fa8d` (branch `feat/remoto-f6-runbooks`) · Owner: code-implementer (F6)
Refs: `workspace/PLANO-EXPANSAO-GATES-V2.md` (F2, M6, M7, V2-R1/R2/R8), `contracts/enforcement-points-f2.json`, `contracts/command-policy-f2.json`

## 1) Propósito

Operar e verificar os artefatos F2: **enforcement points por gate** (M6/V2-R1) e **command policy deny-by-construction** (M7/V2-R2).

Objetivo operacional:
- garantir que cada gate declare `enforcement_point` e comportamento em violação/malformado;
- garantir que o parser/validador de comando aceite apenas argv allowlisted (deny-default), bloqueie construções perigosas (exit 2) e rejeite malformado (exit 3), sem execução de shell.

## 2) Pré-requisitos

- Repo clonado na base `c21fa8d`; Python 3.12+ (stdlib-only).
- Artefatos F2 presentes:
  - Contratos: `contracts/enforcement-points-f2.json`, `contracts/command-policy-f2.json`.
  - Validadores: `scripts/validate-enforcement-points-f2.py`, `scripts/validate-command-policy-f2.py`.
  - Testes: `tests/test_command_policy_f2.py`, `tests/test_enforcement_points_f2.py`.
- **[LACUNA runtime] aberta por desenho:** não há interceptação interna de tool-call do OpenCode. Gates são exequíveis no nível wrapper/CI/pre-commit/hook declarado; fora do wrapper o bypass permanece possível, mas deve ser detectável/auditável quando houver trilha. Não afirmar impedimento físico.
- **Proibido tocar (M5/PR #23 congelado):** `scripts/enforce-external-send-gates.py`, `scripts/external_send_harness.py`.

## 3) Comandos

```bash
# 3.1 Validar enforcement points (M6) — exit 0 quando catálogo consistente
python3 scripts/validate-enforcement-points-f2.py
# esperado: exit 0; JSON com ok=true e lista de families/gates

# 3.2 Command policy (M7) — comando allowlisted => exit 0
python3 scripts/validate-command-policy-f2.py --command "python3 scripts/validate-transition-set.py"

# 3.3 Command policy — construção negada (bash -lc) => exit 2 (blocked, sem side-effect)
python3 scripts/validate-command-policy-f2.py --command "bash -lc 'echo hi'"

# 3.4 Command policy — construção negada (python -c / raw char) => exit 2
python3 scripts/validate-command-policy-f2.py --command "python3 -c 'print(1)'"

# 3.5 Command policy — malformado (parser rejeita) => exit 3
python3 scripts/validate-command-policy-f2.py --command "echo 'unterminated"

# 3.6 Testes F2 (corpus/contrato) — usar o pytest do ambiente
python3 -m pytest -q tests/test_command_policy_f2.py tests/test_enforcement_points_f2.py
# Alternativa (ambiente local opencode): /tmp/opencode/venv-pytest/bin/python -m pytest -q tests/test_command_policy_f2.py tests/test_enforcement_points_f2.py

# 3.7 Confirmação M5 (diff vazio nos congelados PR #23)
git diff 25e5ba0 -- scripts/enforce-external-send-gates.py scripts/external_send_harness.py
```

Notas de fidelidade:
- O validador `validate-command-policy-f2.py` aceita `--command` ou `--input` (JSON). Sem ambos, retorna exit 3 com erro de uso.
- A política é deny-default (`default_decision: block`); categorias de negação incluem raw chars/substrings (`|`, `;`, `&`, backticks, `$(`, redirecionamento, etc.), executáveis negados (`bash`, `sh`, `curl`, `xargs`, ...), e args negados (ex.: `python -c`).

## 4) Stop (condições de parada)

1. **Stop de escape de política:** qualquer comando fora da allowlist ou com construção perigosa retornar exit 0 (escape) — bloquear avanço, tratar como regressão de segurança (V2-R2).
2. **Stop de semântica de exit:** malformado retornando exit 2 (ou exit 0), ou violação retornando exit 3 quando o contrato define bloqueio de política — investigar antes de promover; exit 3 nunca significa PASS.
3. **Stop de escopo/LACUNA:** necessidade de afirmar "bloqueio físico" fora do wrapper, ou necessidade de alterar scripts congelados PR #23 / SoT sem decisão — parar e escalar ([LACUNA runtime] permanece aberta por desenho).

## 5) Artefatos

| Artefato | Caminho | Papel |
|---|---|---|
| Contrato enforcement points (M6) | `contracts/enforcement-points-f2.json` | Mapeia gate -> enforcement_point, modo, ação em violação/malformado, frozen_pr23 |
| Validador enforcement points | `scripts/validate-enforcement-points-f2.py` | Valida consistência do catálogo de enforcement points |
| Contrato command policy (M7) | `contracts/command-policy-f2.json` | Deny-default, deny_patterns, allowlist, exit_codes 0/2/3 |
| Validador command policy | `scripts/validate-command-policy-f2.py` | Parser/validador determinístico (sem shell exec/eval) |
| Testes policy | `tests/test_command_policy_f2.py` | Corpus/contrato do command policy |
| Testes enforcement points | `tests/test_enforcement_points_f2.py` | Contrato/consistência dos enforcement points |
| Gates congelados PR #23 (referência) | `scripts/enforce-external-send-gates.py`, `scripts/external_send_harness.py` | Não alterar (M5) |

## 6) Owner

- **Execução/validação:** executor local/remoto (Classe B).
- **Decisão de política/allowlist:** mantenedor (Lucinei) / revisão Classe C quando impacto de segurança/escopo.
- **Gates congelados PR #23:** mantenedor (M5 — diff vazio).

## 7) Rollback

1. Reverter o commit/PR da fase F2 na branch: `git revert <sha>` (sem force-push; merge via PR).
2. Restaurar `contracts/command-policy-f2.json` e `contracts/enforcement-points-f2.json` para a última versão válida e reexecutar os validadores (exit 0 / bloqueios esperados).
3. Não "afrouxar" allowlist como rollback silencioso; qualquer mudança de allowlist é decisão explícita com evidência.

## 8) Simulação

Simulação executável (local, sem side-effect externo):

```bash
python3 scripts/validate-enforcement-points-f2.py
python3 scripts/validate-command-policy-f2.py --command "python3 scripts/validate-transition-set.py"
python3 scripts/validate-command-policy-f2.py --command "bash -lc 'echo hi'"
python3 scripts/validate-command-policy-f2.py --command "echo 'unterminated"
```

Resultado esperado (observado em 2026-12-16 nesta base):
- `validate-enforcement-points-f2.py` => exit 0, `OK enforcement-points-f2` (gates=14, ok=true).
- comando allowlisted (`python3 scripts/validate-transition-set.py`) => exit 0, `status: allowed`, `reason_code: ALLOWLIST_MATCH`.
- `bash -lc 'echo hi'` => exit 2, `status: blocked`, `reason_code: DENIED_EXEC_OR_ARG`.
- `echo 'unterminated` (aspas não fechadas) => exit 3, `status: malformed`, `reason_code: MALFORMED_COMMAND`.

[Observação] `python3 -m pytest -q tests/test_command_policy_f2.py tests/test_enforcement_points_f2.py` valida o corpus; executar no ambiente com pytest disponível (o repo usa também `/tmp/opencode/venv-pytest/bin/python -m pytest -q`).
