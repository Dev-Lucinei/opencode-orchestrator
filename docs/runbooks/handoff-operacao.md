# Handoff Operação — F6 (Plano de Expansão v2)

Status: draft · Data: 2026-12-16 · Base: `c21fa8d` (`feat/remoto-f6-runbooks`)
Refs: `workspace/PLANO-EXPANSAO-GATES-V2.md` (F6, V2-R8, §4 Lacunas), `docs/runbooks/README.md`

## 1) Estado atual

- **Base/branch:** `feat/remoto-f6-runbooks` @ `c21fa8d` (master merge base do PR #53, `[REMOTO] feat(mcp-sandbox)...`).
- **Fases F1-F5:** artefatos presentes no repo (contratos, scripts, testes e docs) conforme plano v2:
  - F1 (contratos): `contracts/gate-result-v1.json`, `contracts/fsm-harness-adapter-v2.json`, `contracts/class-c-approval-v2.json`, `contracts/transition-gate-v1.json`, `contracts/counter-store-v1.json` + validadores `scripts/validate-*.py`.
  - F2 (enforcement points + command policy): `contracts/enforcement-points-f2.json`, `contracts/command-policy-f2.json`, `scripts/validate-command-policy-f2.py`, `scripts/validate-enforcement-points-f2.py`, testes `tests/test_command_policy_f2.py`, `tests/test_enforcement_points_f2.py`.
  - F3 (wrapper + control plane): `contracts/control-plane-f3.json`, `scripts/gate-wrapper-f3.py`, `scripts/validate-control-plane-f3.py`, testes `tests/test_control_plane_f3.py`, `tests/test_gate_wrapper_f3.py`, doc `docs/RUNBOOK-F3-WRAPPER-CONTROL-PLANE.md`.
  - F4 (motor FSM + store): `scripts/fsm-gate-motor-f4.py`, `scripts/counter-store-f4.py`, testes `tests/test_fsm_gate_motor_f4.py`, `tests/test_counter_store_f4.py`, doc `docs/RUNBOOK-F4-FSM-MOTOR-STORE.md`.
  - F5 (hash-chain log + verify/replay + M8-b): `scripts/append-gate-result-log.py`, `scripts/verify-gate-result-log.py`, `scripts/validate-baseline-f0-m8b.py`, teste `tests/test_f5_hash_chain_m8b.py`, doc `docs/RUNBOOK-F5-HASH-CHAIN-LOG-M8B.md`.
- **F6 (esta entrega):** runbooks versionados F1-F5 + índice + handoff em `docs/runbooks/` (somente arquivos novos).
- **PR #23 congelado (M5):** `scripts/enforce-external-send-gates.py` e `scripts/external_send_harness.py` permanecem sem alteração nesta entrega (confirmar por diff antes de merge).

## 2) Lacunas abertas

1. **Gate Classe C disabled (`F1-class-c-approval-v2`)** — `contracts/control-plane-f3.json` mantém `mode=disabled` com evidência citando issue #35 ("critério gate Classe C — manter disabled até evidência+aprovação"). M8/V2-R3 proíbe report-only para gate crítico Classe C no caminho canônico; promoção a `block` exige evidência completa + aprovador (Classe C) e resolução do critério. **Dono:** Lucinei (mantenedor). **Bloqueia:** promoção/enforcement do gate Classe C. **Não bloqueia:** operação report-only dos demais gates conforme control plane.

2. **M8-b (cross-check p95 baseline F0) — ferramenta existe, evidência de perfil real pendente** — `workspace/baseline-f0.json` existe e `scripts/validate-baseline-f0-m8b.py` existe (F5), mas a promoção automática por limiar depende de actuals do mesmo perfil (`profile_match=match` + medição p95 real). A validação F3 avalia completidão de evidência/aprovador, não o limiar p95. Self-comparison documentada não é evidência de PASS de produção. **Dono:** F5/operador + mantenedor. **Bloqueia:** promoção automática por limiar M8-b. **Não bloqueia:** uso manual da ferramenta com actuals reais.

3. **Guardas protocol-only (FSM)** — por contrato/inventário F4: G-H1/G-H2/G-H5/G-H6 são `checkable:false` (protocol_only). G-H3/G-H4/G-H7/G-H9/G-H10 foram rebaixadas a `protocol_only` (fail-closed) por ausência de fonte externa confiável (ver `docs/RUNBOOK-F4-FSM-MOTOR-STORE.md`, inventário P0-3). **Única guarda executável:** G-H8 (derivada do counter-store). **Dono:** mantenedor (decisão de fonte externa). **Bloqueia:** enforcement executável dessas guardas. **Não bloqueia:** tratamento por protocolo/registro.

4. **[LACUNA runtime] (aberta por desenho)** — sem interceptação interna de tool-call OpenCode; bypass fora do wrapper/motor é possível, mas detectável/auditável quando houver trilha. Não afirmar determinismo total/impedimento físico.

5. **[LACUNA Degrau A]** — aprovação humana via `question`/registro é Degrau A (documental), não enforcement técnico/runtime.

## 3) Próximo passo

1. **Revisão + merge do pacote F6 (runbooks/handoff)** via PR com evidência (`git diff --name-only`, lista de arquivos, confirmação de que só `docs/runbooks/*` foi criado) e aprovação Classe C conforme política do repo.
2. **Executar simulações dos runbooks F1-F5** no ambiente alvo (com pytest disponível) e registrar evidência (exit codes/saídas) — usar os comandos de cada `runbook-f*.md`.
3. **Tratar lacunas em ordem de governança:** (a) manter `F1-class-c-approval-v2` disabled até issue #35 + evidência completa + aprovação; (b) coletar actuals p95 do mesmo perfil e rodar `scripts/validate-baseline-f0-m8b.py` para M8-b real; (c) decidir fontes externas para guardas rebaixadas antes de qualquer promoção a executável.
4. **Não promover report-only → block** sem control plane completo (M8/V2-R3) e sem revisar `[LACUNA runtime]`.

## 4) Evidência mínima de aceite (F6)

- `docs/runbooks/` contém: `runbook-f1.md`, `runbook-f2.md`, `runbook-f3.md`, `runbook-f4.md`, `runbook-f5.md`, `README.md`, `handoff-operacao.md`.
- Cada runbook F1-F5 contém as 8 seções V2-R8: propósito, pré-requisitos, comandos, stop (2-3), artefatos, owner, rollback, simulação.
- Comandos citados referenciam scripts/targets existentes na base (verificados com `test -f`).
- Nenhum arquivo existente alterado (confirmar com `git status`).
- Commit local criado na branch `feat/remoto-f6-runbooks` (sem push/PR).
