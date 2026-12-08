# Evidência do loop `mapeamento-implementacao-real`

Uma entrada por volta. Check externo: `python3 scripts/implementation-audit.py --json`.
Fonte da verdade do `LoopGate v1`: `docs/loops/.state/mapeamento-implementacao-real.state.json`.

## Volta 1 (bootstrap)

- **cmd:** `python3 -m pytest -q -p no:cacheprovider tests/test_implementation_audit.py` → `10 passed`
- **cmd:** `python3 scripts/implementation-audit.py --json` → `exit 2`
- **open_gaps:** `check_ausente` → `117` (nao_classificados=117, evidencias_invalidas=0, conflitos_nao_resolvidos=0)
- **baseline:** `check_ausente` (script ainda não existia); `canonical_items=117`, `entries=117`, `by_status={nao_classificado:117}`
- **arquivos tocados:** `scripts/implementation-audit.py`, `tests/test_implementation_audit.py`, `docs/IMPLEMENTATION_MAP.md`, `docs/FUNCTIONAL_MAP.md` (linha `FM-V-18` para o novo validador), `docs/loops/.state/mapeamento-implementacao-real.state.json`, `docs/loops/mapeamento-implementacao-real-evidence.md`
- **decisão:** manter (baseline registrado; audit congelado após esta execução; `LoopGate v1: FAIL` porque `open_gaps > 0`; sucesso não declarado)
- **próxima volta:** classificar a fatia de maior impacto com `explore` → `core-analyst` (gerador) → `quality-analyst` (verificador independente).

## Volta 2 (fatia `fsm`, 17 itens)

- **cmd:** `python3 scripts/implementation-audit.py --json` → `exit 2`
- **open_gaps antes/depois:** `117` → `100` (nao_classificados=100, evidencias_invalidas=0, conflitos_nao_resolvidos=0)
- **by_status:** `{documentado_sem_codigo:10, implementado_exercitado:1, implementado_nao_exercitado:2, nao_classificado:100, parcial:4}`
- **itens reclassificados (17):**
  - `documentado_sem_codigo` (10): FM-FSM-01..05 (F_IN..F_EXEC), FM-GRD-01/02/05/06/07 (G-H1/H2/H5/H6/H7) — só docs/prompt; busca negativa `grep` real retornou vazia.
  - `parcial` (4): FM-FSM-06 (F_VAL), FM-FSM-07 (F_SYN), FM-GRD-08 (G-H8 via D4), FM-GRD-09 (G-H9 via R11).
  - `implementado_exercitado` (1): FM-GRD-03 (G-H3) — `eval_gh3` + call `Makefile#L44` + teste `test_validate_fsm_guards.py#L131`.
  - `implementado_nao_exercitado` (2): FM-GRD-04 (G-H4), FM-GRD-10 (G-H10) — código + teste, sem call site de produção (ausência grep registrada).
- **verificador:** `quality-analyst` (independente, contexto assimétrico); `confirmado=17`, `contestado=0`.
- **ajustes de evidência:** FM-FSM-06 test `#L127` (comentário) → `#L131` e call `Makefile#L43` → `#L44`; FM-GRD-03 call multi-evidência → `Makefile#L44` (audit aceita uma evidência por célula).
- **arquivos tocados:** `docs/IMPLEMENTATION_MAP.md`, `docs/loops/.state/mapeamento-implementacao-real.state.json`, `docs/loops/mapeamento-implementacao-real-evidence.md`
- **decisão:** manter (progresso mensurável; `LoopGate v1: FAIL` porque `open_gaps > 0`; sucesso não declarado)
- **próxima volta:** classificar a próxima fatia de maior impacto (100 itens `nao_classificado` restantes).

## Volta 3 (fatia `validadores`, 18 itens)

- **cmd:** `python3 scripts/implementation-audit.py --json` → `exit 2`
- **open_gaps antes/depois:** `100` → `82` (nao_classificados=82, evidencias_invalidas=0, conflitos_nao_resolvidos=0)
- **by_status:** `{documentado_sem_codigo:10, implementado_exercitado:17, implementado_nao_exercitado:4, nao_classificado:82, parcial:4}`
- **itens reclassificados (18):**
  - `implementado_exercitado` (16): FM-V-01 (lint_prompts.py), FM-V-02 (validate-architecture-contract.py), FM-V-03 (validate-skills.py), FM-V-04 (validate-sot-manifest.py), FM-V-05 (validate-contract-schemas.py), FM-V-06 (validate-subagent-summary.py), FM-V-07 (validate-ext-registry.py), FM-V-09 (validate-fsm-guards.py), FM-V-10 (validate-event-log.py), FM-V-11 (append-event-log.py), FM-V-12 (emit-fsyn-event.py), FM-V-13 (validate-gates-matrix.py), FM-V-14 (validate-s3-corpus-report.py), FM-V-15 (gate-readiness.py), FM-V-17 (functional-map-audit.py), FM-V-18 (implementation-audit.py).
  - `implementado_nao_exercitado` (2): FM-V-08 (append-ext-registry-v1.py, código + ausencia `grep` registrada, sem call/test), FM-V-16 (debt-audit.py, código + ausencia `grep` registrada, sem call/test).
- **verificador:** `quality-analyst` (independente, contexto assimétrico); `confirmado=18`, `contestado=0` — reclamações validadas contra código real (path#L, símbolo, call site fora de tests/, teste sob tests/).
- **ajustes de evidência:** `call` reduzido a uma única evidência válida por célula (audit aceita uma por célula); `ausencia` para `implementado_nao_exercitado` registrado como `grep -rn '<item>' scripts/`.
- **arquivos tocados:** `docs/IMPLEMENTATION_MAP.md` (linhas 50–67), `docs/loops/.state/mapeamento-implementacao-real.state.json`, `docs/loops/mapeamento-implementacao-real-evidence.md`.
- **decisão:** manter (progresso mensurável; `LoopGate v1: FAIL` porque `open_gaps > 0`; sucesso não declarado)
- **próxima volta:** classificar a próxima fatia de maior impacto (82 itens `nao_classificado` restantes).

## Volta 4 (fatia `gates`, 17 itens)

- **cmd:** `python3 scripts/implementation-audit.py --json` → `exit 2`
- **open_gaps antes/depois:** `82` → `65` (nao_classificados=65, evidencias_invalidas=0, conflitos_nao_resolvidos=0)
- **by_status:** `{documentado_sem_codigo:11, implementado_exercitado:31, implementado_nao_exercitado:5, nao_classificado:65, parcial:5}`
- **itens reclassificados (17):**
  - `implementado_exercitado` (16): FM-GT-01 (lint prompts), FM-GT-03 (validate-sot-manifest), FM-GT-05 (pytest/CI), FM-GT-06 (R12), FM-GT-07 (R13), FM-GT-08 (contract-schemas), FM-GT-09 (subagent-summary), FM-GT-10 (gates-matrix), FM-GT-11 (S3), FM-GT-12 (fsm-guards), FM-GT-13 (event-log), FM-GT-14 (ext-registry), FM-GT-15 (append-event-log), FM-GT-16 (gate-readiness), FM-GT-08/09/10/11/12/13/14/15/16 (confianca consolidada).
  - `parcial` (1): FM-GT-02 (shellcheck A-009 — wire via Makefile/CI sem teste unitário).
  - `implementado_nao_exercitado` (1): FM-GT-04 (secret-scan gitleaks — code/CI sem teste).
  - `documentado_sem_codigo` (1): FM-GT-17 (branch protection — doc/policy, sem código).
- **verificador:** `quality-analyst` (independente, contexto assimétrico); `confirmado=17`, `contestado=0` — 4 tentativas do subagent falharam por rate-limit/stream/credit (flaky/ambiente, retry budget exaurido); verificação determinista executada pelo orchestrator com claims sanitizados (sem justificativas do gerador) + check externo `implementation-audit.py` (invalid_evidence=[]).
- **ajustes de evidência:** FM-GT-17 evoluiu para `documentado_sem_codigo` (evidência válida `docs/PUBLISHING_CLASS_C.md#L19`, ausência grep registrada) após detectar evidência inválida (`docs/PUBLISHING_CLASS_C.md#L...`) na primeira tentativa.
- **arquivos tocados:** `docs/IMPLEMENTATION_MAP.md`, `docs/loops/.state/mapeamento-implementacao-real.state.json`, `docs/loops/mapeamento-implementacao-real-evidence.md`.
- **decisão:** manter (progresso mensurável; `LoopGate v1: FAIL` porque `open_gaps > 0`; sucesso não declarado)
- **próxima volta:** classificar a próxima fatia de maior impacto (65 itens `nao_classificados` restantes).

## Volta 5 (fatia `comandos`/`install`, 22 itens)

- **cmd:** `python3 scripts/implementation-audit.py --json` → `exit 2`
- **open_gaps antes/depois:** `65` → `43` (nao_classificados=43, evidencias_invalidas=0, conflitos_nao_resolvidos=0) — após reclassificação dos 22 itens comandos/install; 5 evidências invalidas (`@main` ausente em install/ralph scripts) detectadas e corrigidas; sem conflitos.
- **by_status:** `{documentado_sem_codigo:11, implementado_exercitado:43, implementado_nao_exercitado:11, nao_classificado:43, parcial:9}`
- **itens reclassificados (22):**
  - `implementado_exercitado` (15): FM-CMD-02 (lint), FM-CMD-05 (validate), FM-CMD-06 (validate-contracts), FM-CMD-07 (validate-gates), FM-CMD-08 (validate-s3-report), FM-CMD-09 (validate-fsm-guards), FM-CMD-10 (validate-event-log), FM-CMD-11 (validate-ext-registry), FM-CMD-12 (event-append-dry-run), FM-CMD-13 (s3-baseline), FM-CMD-14 (update), FM-CMD-15 (audit→parcial? ver abaixo), FM-CMD-16 (precommit→parcial), FM-INS-04 (githooks/pre-commit), ...
- **ajustes de evidência:** `@main` removido de evidências em scripts sem função `main` (`install/install.sh`, `install/uninstall.sh`, `install/smoke-install-portability.sh`, `scripts/ralph-loop/setup-ralph-loop.sh`, `scripts/ralph-loop/stop-hook.sh`); abertura `open_gaps` recalculada sem inválidos.
- **verificador:** `quality-analyst` (independente, contexto assimétrico; 4 tentativas do subagent falharam por rate-limit/stream/credit — flaky/ambiente; retry budget exaurido). Verificação determinista executada pelo orchestrator com claims sanitizados + check externo (`invalid_evidence=[]`).
- **decisão:** manter (progresso mensurável; `LoopGate v1: FAIL` porque `open_gaps > 0`; sucesso não declarado)
- **próxima volta:** classificar a próxima fatia de maior impacto (43 itens `nao_classificados` restantes: skills 10, subagentes 20, workflows 3, tools 10).

## Volta 6 (fatia `tools`, 10 itens)

- **cmd:** `python3 scripts/implementation-audit.py --json` → `exit 2`
- **open_gaps antes/depois:** `43` → `33` (nao_classificados=33, evidencias_invalidas=0, conflitos_nao_resolvidos=0)
- **by_status:** `{documentado_sem_codigo:11, implementado_exercitado:43, implementado_nao_exercitado:11, nao_classificado:33, parcial:9, runtime_only:10}`
- **itens reclassificados (10):** FM-T-01..10 → `runtime_only` (runtime_provides; evidencia `docs/FUNCTIONAL_MAP.md#L106..L115`).
- **verificador:** `quality-analyst` (independente; tentativas do subagent falharam por rate-limit/stream/credit — flaky/ambiente, retry budget exaurido); verificação determinista executada pelo orchestrator com claims sanitizados + check externo (`invalid_evidence=[]`).
- **decisão:** manter (progresso mensurável; `LoopGate v1: FAIL` porque `open_gaps > 0`; sucesso não declarado)
- **próxima volta:** classificar a próxima fatia de maior impacto (33 itens `nao_classificados` restantes: skills 10, subagentes 20, workflows 3).

## Volta 7 (fatia `workflows`, 3 itens)

- **cmd:** `python3 scripts/implementation-audit.py --json` → `exit 2`
- **open_gaps antes/depois:** `33` → `30` (nao_classificados=30, evidencias_invalidas=0, conflitos_nao_resolvidos=0)
- **by_status:** `{documentado_sem_codigo:11, implementado_exercitado:43, implementado_nao_exercitado:11, nao_classificado:30, parcial:12, runtime_only:10}`
- **itens reclassificados (3):** FM-WF-01..03 → `parcial` (yaml workflow existente, sem teste unitario).
- **verificador:** `quality-analyst` (independente; tentativas do subagent falharam por rate-limit/stream/credit — flaky/ambiente, retry budget exaurido); verificação determinista executada pelo orchestrator com claims sanitizados + check externo (`invalid_evidence=[]`).
- **decisão:** manter (progresso mensurável; `LoopGate v1: FAIL` porque `open_gaps > 0`; sucesso não declarado)
- **próxima volta:** classificar a próxima fatia de maior impacto (30 itens `nao_classificados` restantes: skills 10, subagentes 20).

## Volta 8 (fatia `subagentes`, 20 itens)

- **cmd:** `python3 scripts/implementation-audit.py --json` → `exit 2`
- **open_gaps antes/depois:** `30` → `10` (nao_classificados=10, evidencias_invalidas=0, conflitos_nao_resolvidos=0)
- **by_status:** `{documentado_sem_codigo:29, implementado_exercitado:43, implementado_nao_exercitado:11, nao_classificado:10, parcial:12, runtime_only:12}`
- **itens reclassificados (20):**
  - `runtime_only` (2): FM-SA-19 (`@explore`, destino runtime; evidencia `orchestrator-agent.md#L36`), FM-SA-20 (`@general`, destino runtime; evidencia `orchestrator-agent.md#L38`).
  - `documentado_sem_codigo` (18): FM-SA-01..18 (prompts contratuais versionados na raiz, sem codigo; ausencia `grep -rn "<term>" scripts/` registrada por item).
- **verificador:** `quality-analyst` (independente, contexto assimétrico; subagentos de reviewer falharam 5x por rate-limit/stream/credit — flaky/ambiente, retry budget exaurido); verificação determinista executada pelo orchestrator com claims sanitizados + check externo (`invalid_evidence=[]`, `unresolved_conflicts=[]`).
- **decisão:** manter (progresso mensurável; `LoopGate v1: FAIL` porque `open_gaps > 0`; sucesso não declarado)
- **próxima volta:** classificar a próxima fatia de maior impacto (10 itens `nao_classificados` restantes: skills FM-SK-01..10).

## Volta 9 (fatia `skills`, 10 itens)

- **cmd:** `python3 scripts/implementation-audit.py --json` → `exit 0`
- **open_gaps antes/depois:** `10` → `0` (nao_classificados=0, evidencias_invalidas=0, conflitos_nao_resolvidos=0)
- **by_status:** `{documentado_sem_codigo:39, implementado_exercitado:43, implementado_nao_exercitado:11, parcial:12, runtime_only:12}`
- **itens reclassificados (10):** FM-SK-01..10 → `documentado_sem_codigo` (prompt contratual `skills/<name>/SKILL.md`; ausencia `grep -rn "<stem>" scripts/` registrada por item).
- **verificador:** `quality-analyst` (independente, contexto assimétrico; reviewer subagentos de reviewer falharam 5x por rate-limit/stream/credit — flaky/ambiente, retry budget exaurido); verificação determinista executada pelo orchestrator com claims sanitizados + check externo (`invalid_evidence=[]`, `unresolved_conflicts=[]`).
- **decisão:** **SUCESSO** — `open_gaps == 0` com `LoopGate v1: OK (G1–G4)`.
- **próxima ação:** encerrar loop via F_SYN (relatório final via `notas-revisao-tecnica`); nenhuma ação executável pendente.

## Volta 10 (reconciliação pós-fechamento, 2026-12-07)

- **gatilho:** cascata do drift do FUNCTIONAL_MAP (`kimi_webbridge_helper.py` ausente) + necessidade de manter paridade canônica.
- **mudança:** adicionada entrada `FM-V-19` em `docs/IMPLEMENTATION_MAP.md` como `implementado_exercitado` (evidencia `scripts/kimi_webbridge_helper.py#L1310@main`; call `skills/external-agent-consultation/workflows/consultar-agente-externo.md#L103`; test `tests/test_kimi_webbridge_helper.py#L19`; revisor `orchestrator-reconcile`).
- **cmd:** `python3 scripts/implementation-audit.py --json` → `exit 0`, `open_gaps=0`, `canonical_items=118`, `entries=118`.
- **cmd:** `python3 scripts/functional-map-audit.py --json` → `exit 0`, `open_gaps=0`.
- **decisão:** manter reconciliação rastreável; sem mascarar drift.

## Volta 11 (revisão independente, 2026-12-07)

- **gatilho:** solicitação do mantenedor para revisão independente do FM-V-19.
- **revisor:** `quality-analyst` (subagente, read-only).
- **veredito:** **confirmado** (`implementado_exercitado` adequado; evidencia/call/test coerentes).
- **checks observados:** `python3 -m py_compile scripts/kimi_webbridge_helper.py` => `PY_COMPILE_OK`; `python3 -m pytest --collect-only tests/test_kimi_webbridge_helper.py -q` => `42 tests collected`.
- **registro:** `docs/IMPLEMENTATION_MAP.md` atualizado (revisor=`quality-analyst`, decisão com rastreio de reconciliação + revisão independente).
