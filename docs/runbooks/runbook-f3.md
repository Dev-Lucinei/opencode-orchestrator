# Runbook F3 — Wrapper report-only + Control Plane (M6/M8, V2-R3)

Status: draft (F6 consolidação) · Base: `c21fa8d` (branch `feat/remoto-f6-runbooks`) · Owner: code-implementer (F6)
Refs: `workspace/PLANO-EXPANSAO-GATES-V2.md` (F3, M6, M8, V2-R3, V2-R8), `docs/RUNBOOK-F3-WRAPPER-CONTROL-PLANE.md` (runbook detalhado), `contracts/control-plane-f3.json`

## 1) Propósito

Operar o **wrapper canônico F3** em modo report-only/audit e o **control plane versionado** por gate (M8/V2-R3):
- violação em `report-only` => registro/métrica e **não bloqueia** (exit 0);
- violação em `block` no caminho canônico => **exit 2** e sem side-effect;
- gate **crítico** (Classe C / segurança / secret-scan / write-scope sensível) **nunca** em `report-only` no caminho canônico (validador exit 2);
- promoção `report-only → block` só com evidência completa + aprovador.

## 2) Pré-requisitos

- Repo clonado na base `c21fa8d`; Python 3.12+ (stdlib-only).
- Artefatos F3 presentes:
  - `contracts/control-plane-f3.json`, `scripts/validate-control-plane-f3.py`, `scripts/gate-wrapper-f3.py`.
  - Catálogo F2: `contracts/enforcement-points-f2.json` (inclui entrada `F3-gate-wrapper`).
  - Testes: `tests/test_control_plane_f3.py`, `tests/test_gate_wrapper_f3.py`.
- **[LACUNA runtime]**: sem interceptação interna de tool-call OpenCode; bypass fora do wrapper permanece possível (detectável/auditável quando houver trilha).
- **[LACUNA F0 baseline / M8-b]**: `workspace/baseline-f0.json` existe, mas o cross-check do validador F3 contra limiar p95 F0 não é executado nesta fase (dono do cross-check: F5 / ferramenta `scripts/validate-baseline-f0-m8b.py`). Não bloqueia F3.
- **Proibido tocar (M5/PR #23 congelado):** `scripts/enforce-external-send-gates.py`, `scripts/external_send_harness.py`.

## 3) Comandos

```bash
# 3.1 Validar control plane (schema M8, regras V2-R3, cobertura, cross-ref catálogo)
python3 scripts/validate-control-plane-f3.py
# esperado: exit 0; "OK control-plane-f3" (entries/critical reportados)

# 3.2 Wrapper — observação report-only (violação NÃO bloqueia)
# preparar input JSON: {"gate":"<gate_name>","decision":"blocked","reason_code":"<motivo>"}
python3 scripts/gate-wrapper-f3.py --input /tmp/f3-obs.json --log /tmp/f3-trail.jsonl --metrics-out /tmp/f3-metrics.json
# esperado: exit 0, blocking=false, mode=report-only (quando gate está em report-only)

# 3.3 Wrapper — observação de gate em mode=block (violação => exit 2, sem side-effect)
python3 scripts/gate-wrapper-f3.py --input /tmp/f3-obs-block.json --log /tmp/f3-trail.jsonl
# esperado: exit 2, blocking=true, side_effect:"none"

# 3.4 Wrapper — input malformado => exit 3
python3 scripts/gate-wrapper-f3.py --input /tmp/nao-json.json
# esperado: exit 3

# 3.5 Testes F3
python3 -m pytest -q tests/test_control_plane_f3.py tests/test_gate_wrapper_f3.py
# Alternativa (ambiente local opencode): /tmp/opencode/venv-pytest/bin/python -m pytest -q tests/test_control_plane_f3.py tests/test_gate_wrapper_f3.py

# 3.6 Confirmação M5 (diff vazio nos congelados PR #23)
git diff 25e5ba0 -- scripts/enforce-external-send-gates.py scripts/external_send_harness.py
```

Formato de observação (`--input`): `{"gate": str, "decision": "pass"|"blocked"|"error", "reason_code": str, "exit_code"?: int}`. `exit 3` nunca é PASS e nunca autoriza side-effect/retry cego.

## 4) Stop (condições de parada)

1. **Stop imediato:** saída do wrapper/validador diferente de `0/2/3`, ou `exit 2` inesperado em gate que deveria ser report-only.
2. **Stop de promoção:** `decisão=promover` com evidência incompleta ou sem aprovador (validador exit 2) — não forçar; registrar lacuna e escalar revisão Classe C.
3. **Stop de escopo:** necessidade de alterar scripts congelados PR #23, SoT, manifesto SoT ou plano v2 — interromper e pedir decisão do mantenedor.

## 5) Artefatos

| Artefato | Caminho | Papel |
|---|---|---|
| Contrato do control plane | `contracts/control-plane-f3.json` | Schema M8 (campos/modos), regras V2-R3, critical_gates, entradas por gate |
| Validador | `scripts/validate-control-plane-f3.py` | exit 0/2/3; rejeita crítico-report-only e promoção incompleta |
| Wrapper canônico | `scripts/gate-wrapper-f3.py` | Aplica modo; exit 0/2/3; trilha/métricas explícitas |
| Registro no catálogo (M4/M6) | `contracts/enforcement-points-f2.json` (entrada `F3-gate-wrapper`) | enforcement_point do wrapper |
| Trilha JSONL (runtime) | caminho passado em `--log` | Eventos append-only com ts/gate/mode/decision/exit_code |
| Métricas (runtime) | caminho passado em `--metrics-out` | avaliações/pass/blocked/error/last_ts por gate |
| Testes | `tests/test_control_plane_f3.py`, `tests/test_gate_wrapper_f3.py` | Cobertura F3 |
| Runbook detalhado (existente) | `docs/RUNBOOK-F3-WRAPPER-CONTROL-PLANE.md` | Evidência/simulação detalhada F3 |

## 6) Owner

- **Execução/operacional:** orchestrator-local/remoto (Classe B) com evidência.
- **Decisão de promoção a `block` (Classe C):** Lucinei (mantenedor), com evidência preenchida + `aprovador` no control plane. Degrau A documental — não enforcement técnico/runtime **[LACUNA Degrau A]**.
- **Gates congelados PR #23:** mantenedor (M5 — diff vazio).

## 7) Rollback

1. Reverter o commit F3 na branch: `git revert <sha>` (não força-push; merge via PR).
2. Restaurar `contracts/control-plane-f3.json` para última versão válida e rodar `python3 scripts/validate-control-plane-f3.py` (exit 0).
3. Remover/ignorar `scripts/gate-wrapper-f3.py` no caminho operacional — gates F1/F2 continuam válidos pelos próprios contratos. Trilhas/métricas em `/tmp` são descartáveis.

## 8) Simulação

Simulação executável (conforme `docs/RUNBOOK-F3-WRAPPER-CONTROL-PLANE.md`, executada em 2026-12-13 na base F3; comandos reexecutáveis nesta base):

```bash
mkdir -p /tmp/opencode/f3-sim
python3 scripts/validate-control-plane-f3.py
cat > /tmp/opencode/f3-sim/obs-report-only.json <<'JSON'
{"gate":"F1-gate-result-v1","decision":"blocked","reason_code":"missing_required:episode_id"}
JSON
python3 scripts/gate-wrapper-f3.py --input /tmp/opencode/f3-sim/obs-report-only.json --log /tmp/opencode/f3-sim/trail.jsonl --metrics-out /tmp/opencode/f3-sim/metrics.json --now 2026-12-13T12:00:00+00:00
```

Resultado esperado:
- `validate-control-plane-f3.py` => exit 0, `OK control-plane-f3`.
- wrapper em gate report-only com `decision=blocked` => **exit 0** (`blocking:false`, `mode:report-only`, `side_effect:"none"`), registra evento na trilha e métricas.
- wrapper com gate em `mode=block` e violação => **exit 2** (`blocking:true`, sem side-effect).
- wrapper com input malformado => **exit 3**.
- Referência de evidência detalhada: `docs/RUNBOOK-F3-WRAPPER-CONTROL-PLANE.md`.
