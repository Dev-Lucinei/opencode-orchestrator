# Runbook F3 — Wrapper report-only + Control Plane (M8/V2-R3)

Status: draft (F3, Plano de Expansão v2) · Data: 2026-12-13 · Owner: code-implementer (F3)
Refs: `workspace/PLANO-EXPANSAO-GATES-V2.md` (M6, M8, V2-R3, V2-R8, §3), `contracts/control-plane-f3.json`, `scripts/gate-wrapper-f3.py`, `scripts/validate-control-plane-f3.py`

## Propósito

Operar o wrapper canônico F3 em modo **report-only/audit** e o control plane
versionado por gate (modo, evidência, aprovador, decisão), garantindo:

- violação em `report-only` gera registro/métrica e **não bloqueia** (exit 0);
- violação em `block` no caminho canônico => **exit 2** e sem side-effect;
- gate **crítico** (Classe C / segurança / secret-scan / write-scope sensível)
  **nunca** fica `report-only` no caminho canônico (validador exit 2);
- promoção `report-only → block` só com **evidência completa + aprovador** (V2-R3).

**[LACUNA runtime]** — não há interceptação interna de tool-call do OpenCode:
fora do wrapper o bypass permanece possível; este runbook não afirma impedimento
físico de bypass, apenas comportamento verificável no caminho canônico e trilha
auditável quando `--log` é usado.

**[LACUNA F0 baseline]** — `workspace/baseline-f0.json` (F0) **existe** (rastreado no
git, presente na base `4f3d3d8`, com p50/p95/tolerance/threshold); o que **falta** é o
cross-check do validador F3 contra esse limiar (M8-b: "métricas dentro de limiar F0"),
não executado nesta fase. O validador F3 avalia completidão da evidência + aprovador.
**Dono do cross-check: F5** — o plano mapeia M8 → F3/F5 (linha 97) e o go/no-go de F5
é "promoção por M8" (linha 160); o go/no-go de F3 (linha 158) não exige o limiar.
**Bloqueia:** promoção automática por limiar. **Não bloqueia:** F3 (go/no-go da F3
está cumprido).

## Pré-req

- Repo clonado; Python 3.12+ (stdlib-only; nenhum pacote extra).
- Artefatos F3 presentes: `contracts/control-plane-f3.json`,
  `scripts/validate-control-plane-f3.py`, `scripts/gate-wrapper-f3.py`.
- Catálogo F2 válido: `contracts/enforcement-points-f2.json`
  (inclui a entrada `F3-gate-wrapper`, enforcement_point `wrapper_cli_pre_dispatch`).
- Para a suíte: `/tmp/opencode/venv-pytest/bin/python -m pytest -q`
  (ambiente local; artefato de root conhecido em `test_archive_project_tasks`).
- **Proibido tocar (M5/PR #23 congelado):** `scripts/enforce-external-send-gates.py`
  e `scripts/external_send_harness.py` — diff vazio obrigatório em todo PR v2.

## Comandos

```bash
# 1. Validar o control plane (schema M8, regras V2-R3, cobertura, cross-ref catálogo)
python3 scripts/validate-control-plane-f3.py
# exit 0 = válido | exit 2 = violação | exit 3 = erro/malformado

# 2. Wrapper — observação report-only (violação NÃO bloqueia)
python3 scripts/gate-wrapper-f3.py --input obs.json --log trilha.jsonl --metrics-out metrics.json

# 3. Wrapper — observação de gate em mode=block (violação => exit 2, sem side-effect)
python3 scripts/gate-wrapper-f3.py --input obs-block.json --log trilha.jsonl

# 4. Suíte completa
/tmp/opencode/venv-pytest/bin/python -m pytest -q

# 5. Diff vazio nos scripts congelados do PR #23 (M5)
git diff 4f3d3d8 -- scripts/enforce-external-send-gates.py scripts/external_send_harness.py
```

Formato da observação (`--input`): `{"gate": str, "decision": "pass"|"blocked"|"error",
"reason_code": str, "exit_code"?: int}`. `exit 3` nunca é PASS e nunca autoriza
side-effect nem retry cego.

## Stop (2-3 critérios)

1. **Stop imediato:** qualquer saída do wrapper/validador diferente de
   `0/2/3`, ou `exit 2` inesperado em gate que deveria ser report-only.
2. **Stop de promoção:** `decisão=promover` com evidência incompleta ou sem
   aprovador (validador exit 2) — não forçar; registrar lacuna e escalar
   revisão Classe C.
3. **Stop de escopo:** necessidade de alterar os scripts congelados do PR #23,
   o SoT (`references/fsm-orchestrator.md`), o manifesto SoT ou o plano v2 —
   interromper e pedir decisão do mantenedor.

## Artefatos

| Artefato | Caminho | Papel |
|---|---|---|
| Contrato do control plane | `contracts/control-plane-f3.json` | schema M8 (14 campos), regras, `critical_gates`, entradas por gate |
| Validador | `scripts/validate-control-plane-f3.py` | exit 0/2/3; rejeita crítico-report-only e promoção incompleta |
| Wrapper canônico | `scripts/gate-wrapper-f3.py` | aplica modo; exit 0/2/3; trilha/métricas explícitas |
| Registro no catálogo (M4/M6) | `contracts/enforcement-points-f2.json` (entrada `F3-gate-wrapper`) | enforcement_point do wrapper |
| Trilha JSONL (runtime) | `--log` (ex.: `/tmp/opencode/f3-sim/trail.jsonl`) | eventos append-only com ts/gate/mode/decision/exit_code |
| Métricas (runtime) | `--metrics-out` (ex.: `/tmp/opencode/f3-sim/metrics.json`) | avaliações/pass/blocked/error/last_ts por gate |
| Testes | `tests/test_control_plane_f3.py`, `tests/test_gate_wrapper_f3.py` | 38 testes F3 |
| Este runbook | `docs/RUNBOOK-F3-WRAPPER-CONTROL-PLANE.md` | V2-R8 |

## Owner

- **Execução/operacional:** orchestrator-local (Classe B — executa com evidência).
- **Decisão de promoção a `block` (Classe C):** Lucinei (mantenedor), com
  evidência preenchida + `aprovador` no control plane. Degrau A documental —
  não é enforcement técnico/runtime **[LACUNA Degrau A]**.
- **Gates congelados PR #23:** mantenedor (M5 — diff vazio).

## Rollback

1. Reverter o commit F3 na branch: `git revert <sha>` (não força-push; merge via PR).
2. Se apenas o control plane estiver inconsistente: restaurar
   `contracts/control-plane-f3.json` para a última versão válida e rodar
   `python3 scripts/validate-control-plane-f3.py` (exit 0).
3. Wrapper: remover/ignorar `scripts/gate-wrapper-f3.py` — nenhum gate F1/F2
   depende dele em modo bloqueante (F1 report-only e RC enforcing continuam
   válidos pelos próprios contratos). Trilhas/métricas em `/tmp` são descartáveis.

## Simulação

Executada em 2026-12-13 na branch `feat/remoto-plano-v2-f3` (base `4f3d3d8`):

```text
$ python3 scripts/validate-control-plane-f3.py
{"...": "...", "critical": 9, "entries": 14, "gate": "control-plane-f3", "ok": true}
OK control-plane-f3
exit=0

$ python3 scripts/validate-control-plane-f3.py --contract /tmp/opencode/f3-sim/critico.json
VIOLATION: entries[8](F1-gate-result-v1): gate crítico (class-c) em report-only no caminho canônico (M8/V2-R3) — só block ou disabled
INVALID 1 violation(s)
exit=2

$ python3 scripts/gate-wrapper-f3.py --input obs-report-only.json --log trail.jsonl --metrics-out metrics.json --now 2026-12-13T12:00:00+00:00
{"blocking": false, "decision": "blocked", "enforcement_point": "ci_pre_merge_and_wrapper_validation", "exit_code": 0, "gate": "F1-gate-result-v1", "metrics": {"blocked": 1, "error": 0, "evaluations": 1, "last_ts": "2026-12-13T12:00:00+00:00", "pass": 0}, "mode": "report-only", "ok": true, "reason_code": "missing_required:episode_id", "side_effect": "none"}
OK gate-wrapper-f3
exit=0

$ python3 scripts/gate-wrapper-f3.py --input obs-block.json --log trail.jsonl --now 2026-12-13T12:00:01+00:00
VIOLATION: gate F2-command-policy bloqueado (mode=block, decision=blocked, reason=deny_default_bash_lc)
{"blocking": true, "decision": "blocked", "enforcement_point": "wrapper_cli_pre_dispatch", "exit_code": 2, "gate": "F2-command-policy", "metrics": {"blocked": 1, ...}, "mode": "block", "ok": false, "reason_code": "deny_default_bash_lc", "side_effect": "none"}
BLOCKED gate-wrapper-f3
exit=2

$ python3 scripts/gate-wrapper-f3.py --input obs-malformed.json
ERROR: falha ao ler observação: Expecting property name enclosed in double quotes: ...
exit=3

$ /tmp/opencode/venv-pytest/bin/python -m pytest -q
1 failed, 614 passed, 6 skipped   # única falha: artefato de root pré-existente (test_archive_project_tasks)
```

Artefatos gerados pela simulação: `trail.jsonl` (2 eventos append-only) e
`metrics.json` (`evaluations: 1, blocked: 1`), em `/tmp/opencode/f3-sim/`.
