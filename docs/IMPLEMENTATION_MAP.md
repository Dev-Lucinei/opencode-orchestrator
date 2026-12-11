# Mapa de implementação do `opencode-orchestrator`

Inventário do **nível de implementação real** por item canônico, espelhando os ids de [`FUNCTIONAL_MAP.md`](FUNCTIONAL_MAP.md). Enquanto o mapa funcional prova **existência/menção**, este prova **implementação** (código, call site e teste). Gerado e fechado pelo loop [`loops/mapeamento-implementacao-real-loop.md`](loops/mapeamento-implementacao-real-loop.md); o check externo é [`scripts/implementation-audit.py`](../scripts/implementation-audit.py).

## Convenções

- **Status (rubrica congelada v1):** `implementado_exercitado`, `implementado_nao_exercitado`, `parcial`, `documentado_sem_codigo`, `runtime_only`, `nao_implementado`; `nao_classificado` conta gap.
- **Evidência:** `path#Lnn` ou `path#Lnn@simbolo`. Nenhum `implementado_*` sem `revisor` registrado.
- **`runtime_only`:** somente nas categorias `tools`/`subagentes` (fronteira do runtime).
- **`revisor_status`:** `confirmado`, `contestado` ou `-`; `contestado` exige `decisao`.
- Célula vazia = `-`. Contrato e fórmula de `open_gaps` na spec do loop.

## Inventário

| id | categoria | item | status | evidencia | call | test | ausencia | revisor | revisor_status | decisao |
|---|---|---|---|---|---|---|---|---|---|---|
| FM-SK-01 | skills | challenger-premortem | documentado_sem_codigo | - | - | - | grep -rn "challengerpremortem" scripts/ | quality-analyst | confirmado | - |
| FM-SK-02 | skills | clarify-requirements | documentado_sem_codigo | - | - | - | grep -rn "clarifyrequirements" scripts/ | quality-analyst | confirmado | - |
| FM-SK-03 | skills | critica-construciva | documentado_sem_codigo | - | - | - | grep -rn "criticaconstruciva" scripts/ | quality-analyst | confirmado | - |
| FM-SK-04 | skills | debugger-debate | documentado_sem_codigo | - | - | - | grep -rn "debuggerdebate" scripts/ | quality-analyst | confirmado | - |
| FM-SK-05 | skills | external-agent-consultation | documentado_sem_codigo | - | - | - | grep -rn "externalagentconsultation" scripts/ | quality-analyst | confirmado | - |
| FM-SK-06 | skills | kimi-webbridge | documentado_sem_codigo | - | - | - | grep -rn "kimiwebbridge" scripts/ | quality-analyst | confirmado | - |
| FM-SK-07 | skills | knowledge-graph-extractor | documentado_sem_codigo | - | - | - | grep -rn "knowledgegraphextractor" scripts/ | quality-analyst | confirmado | - |
| FM-SK-08 | skills | loop-spec | documentado_sem_codigo | - | - | - | grep -rn "loopspec" scripts/ | quality-analyst | confirmado | - |
| FM-SK-09 | skills | monitor-opencode | documentado_sem_codigo | - | - | - | grep -rn "monitoropencode" scripts/ | quality-analyst | confirmado | - |
| FM-SK-10 | skills | notas-revisao-tecnica | documentado_sem_codigo | - | - | - | grep -rn "notasrevisaotecnica" scripts/ | quality-analyst | confirmado | - |
| FM-SA-01 | subagentes | orchestrator-agent.md | documentado_sem_codigo | - | - | - | grep -rn "orchestrator" scripts/ | quality-analyst | confirmado | - |
| FM-SA-02 | subagentes | arbiter.md | documentado_sem_codigo | - | - | - | grep -rn "arbiter" scripts/ | quality-analyst | confirmado | - |
| FM-SA-03 | subagentes | arch-analyst.md | documentado_sem_codigo | - | - | - | grep -rn "arch-analyst" scripts/ | quality-analyst | confirmado | - |
| FM-SA-04 | subagentes | code-implementer.md | documentado_sem_codigo | - | - | - | grep -rn "code-implementer" scripts/ | quality-analyst | confirmado | - |
| FM-SA-05 | subagentes | core-analyst.md | documentado_sem_codigo | - | - | - | grep -rn "core-analyst" scripts/ | quality-analyst | confirmado | - |
| FM-SA-06 | subagentes | data-analyst.md | documentado_sem_codigo | - | - | - | grep -rn "data-analyst" scripts/ | quality-analyst | confirmado | - |
| FM-SA-07 | subagentes | gerente-produto.md | documentado_sem_codigo | - | - | - | grep -rn "gerente-produto" scripts/ | quality-analyst | confirmado | - |
| FM-SA-08 | subagentes | gerente-projeto.md | documentado_sem_codigo | - | - | - | grep -rn "gerente-projeto" scripts/ | quality-analyst | confirmado | - |
| FM-SA-09 | subagentes | governance-analyst.md | documentado_sem_codigo | - | - | - | grep -rn "governance-analyst" scripts/ | quality-analyst | confirmado | - |
| FM-SA-10 | subagentes | planner.md | documentado_sem_codigo | - | - | - | grep -rn "planner" scripts/ | quality-analyst | confirmado | - |
| FM-SA-11 | subagentes | prompt-architect.md | documentado_sem_codigo | - | - | - | grep -rn "prompt-architect" scripts/ | quality-analyst | confirmado | - |
| FM-SA-12 | subagentes | quality-analyst.md | documentado_sem_codigo | - | - | - | grep -rn "quality-analyst" scripts/ | quality-analyst | confirmado | - |
| FM-SA-13 | subagentes | quality-gate-scaffold.md | documentado_sem_codigo | - | - | - | grep -rn "quality-gate-scaffold" scripts/ | quality-analyst | confirmado | - |
| FM-SA-14 | subagentes | sdlc-systems-analyst.md | documentado_sem_codigo | - | - | - | grep -rn "sdlc-systems-analyst" scripts/ | quality-analyst | confirmado | - |
| FM-SA-15 | subagentes | session-commit.md | documentado_sem_codigo | - | - | - | grep -rn "session-commit" scripts/ | quality-analyst | confirmado | - |
| FM-SA-16 | subagentes | skill-library-manager.md | documentado_sem_codigo | - | - | - | grep -rn "skill-library-manager" scripts/ | quality-analyst | confirmado | - |
| FM-SA-17 | subagentes | skillhub-invoker.md | documentado_sem_codigo | - | - | - | grep -rn "skillhub-invoker" scripts/ | quality-analyst | confirmado | - |
| FM-SA-18 | subagentes | tech-lead.md | documentado_sem_codigo | - | - | - | grep -rn "tech-lead" scripts/ | quality-analyst | confirmado | - |
| FM-SA-19 | subagentes | @explore (destino runtime) | runtime_only | orchestrator-agent.md#L36 | - | - | - | quality-analyst | confirmado | - |
| FM-SA-20 | subagentes | @general (destino runtime) | runtime_only | orchestrator-agent.md#L38 | - | - | - | quality-analyst | confirmado | - |
| FM-WF-01 | workflows | ci.yml | parcial | .github/workflows/ci.yml#L20 | .github/workflows/ci.yml#L20 | - | - | quality-analyst | confirmado | - |
| FM-WF-02 | workflows | gate-metrics.yml | parcial | .github/workflows/gate-metrics.yml#L9 | .github/workflows/gate-metrics.yml#L9 | - | - | quality-analyst | confirmado | - |
| FM-WF-03 | workflows | s3-cadence.yml | parcial | .github/workflows/s3-cadence.yml#L9 | .github/workflows/s3-cadence.yml#L9 | - | - | quality-analyst | confirmado | - |
| FM-V-01 | validadores | lint_prompts.py | implementado_exercitado | scripts/lint_prompts.py#L346@main | Makefile#L21 | tests/test_lint_prompts.py#L29 | - | quality-analyst | confirmado | - |
| FM-V-02 | validadores | validate-architecture-contract.py | implementado_exercitado | scripts/validate-architecture-contract.py#L404@main | .github/workflows/ci.yml#L45 | tests/test_architecture_contract.py#L90 | - | quality-analyst | confirmado | - |
| FM-V-03 | validadores | validate-skills.py | implementado_exercitado | scripts/validate-skills.py#L263@main | .github/workflows/ci.yml#L48 | tests/test_validate_skills.py#L58 | - | quality-analyst | confirmado | - |
| FM-V-04 | validadores | validate-sot-manifest.py | implementado_exercitado | scripts/validate-sot-manifest.py#L65@main | Makefile#L32 | tests/test_validate_sot_manifest.py#L86 | - | quality-analyst | confirmado | - |
| FM-V-05 | validadores | validate-contract-schemas.py | implementado_exercitado | scripts/validate-contract-schemas.py#L655@main | Makefile#L35 | tests/test_validate_contract_schemas.py#L48 | - | quality-analyst | confirmado | - |
| FM-V-06 | validadores | validate-subagent-summary.py | implementado_exercitado | scripts/validate-subagent-summary.py#L73@main | orchestrator-agent.md#L54 | tests/test_validate_subagent_summary.py#L97 | - | quality-analyst | confirmado | - |
| FM-V-07 | validadores | validate-ext-registry.py | implementado_exercitado | scripts/validate-ext-registry.py#L189@main | Makefile#L50 | tests/test_wired_validators.py#L53 | - | quality-analyst | confirmado | - |
| FM-V-08 | validadores | append-ext-registry-v1.py | implementado_exercitado | scripts/append-ext-registry-v1.py#L28@main | docs/ARCHITECTURE.md#L215 | tests/test_append_ext_registry_v1.py#L72@test_append_ext_registry_append_happy_path_fm_v_08 | - | quality-analyst | confirmado | - |
| FM-V-09 | validadores | validate-fsm-guards.py | implementado_exercitado | scripts/validate-fsm-guards.py#L451@main | Makefile#L44 | tests/test_validate_fsm_guards.py#L48 | - | quality-analyst | confirmado | - |
| FM-V-10 | validadores | validate-event-log.py | implementado_exercitado | scripts/validate-event-log.py#L236@main | Makefile#L47 | tests/test_event_log_s5.py#L96 | - | quality-analyst | confirmado | - |
| FM-V-11 | validadores | append-event-log.py | implementado_exercitado | scripts/append-event-log.py#L56@main | Makefile#L53 | tests/test_wired_validators.py#L66 | - | quality-analyst | confirmado | - |
| FM-V-12 | validadores | emit-fsyn-event.py | implementado_exercitado | scripts/emit-fsyn-event.py#L116@main | orchestrator-agent.md#L70 | tests/test_emit_fsyn_event.py#L30 | - | quality-analyst | confirmado | - |
| FM-V-13 | validadores | validate-gates-matrix.py | implementado_exercitado | scripts/validate-gates-matrix.py#L354@main | Makefile#L38 | tests/test_validate_gates_matrix.py#L30 | - | quality-analyst | confirmado | - |
| FM-V-14 | validadores | validate-s3-corpus-report.py | implementado_exercitado | scripts/validate-s3-corpus-report.py#L286@main | Makefile#L41 | tests/test_validate_s3_corpus_report.py#L24 | - | quality-analyst | confirmado | - |
| FM-V-15 | validadores | gate-readiness.py | implementado_exercitado | scripts/gate-readiness.py#L270@main | .github/workflows/gate-metrics.yml#L32 | tests/test_gate_readiness.py#L68 | - | quality-analyst | confirmado | - |
| FM-V-16 | validadores | debt-audit.py | implementado_exercitado | scripts/debt-audit.py#L186@main | docs/loops/enforcement-observability-loop.md#L59 | tests/test_debt_audit.py#L106@test_debt_audit_happy_path_open_gaps_zero_fm_v_16 | - | quality-analyst | confirmado | - |
| FM-V-17 | validadores | functional-map-audit.py | implementado_exercitado | scripts/functional-map-audit.py#L199@main | scripts/implementation-audit.py#L87 | tests/test_functional_map_audit.py#L58 | - | quality-analyst | confirmado | - |
| FM-V-18 | validadores | implementation-audit.py | implementado_exercitado | scripts/implementation-audit.py#L293@main | docs/loops/mapeamento-implementacao-real-loop.md#L71 | tests/test_implementation_audit.py#L68 | - | quality-analyst | confirmado | - |
| FM-V-19 | validadores | kimi_webbridge_helper.py | implementado_exercitado | scripts/kimi_webbridge_helper.py#L1310@main | skills/external-agent-consultation/workflows/consultar-agente-externo.md#L103 | tests/test_kimi_webbridge_helper.py#L19 | - | quality-analyst | confirmado | reconciliacao estrutural pos-baseline (orchestrator-reconcile) + revisao independente quality-analyst confirmada (evidencia/call/test coerentes; py_compile ok; pytest --collect-only 42 tests) |
| FM-FSM-01 | fsm | F_IN | implementado_exercitado | scripts/deterministic/orchestrator_fsm.py#L246@FSM | scripts/deterministic/fsm_cli.py#L40@main | tests/test_deterministic_fsm_executor.py#L20@test_fsm_states_and_happy_path_transition | - | code-implementer | confirmado | executor determinístico report-only (S1-S3); SoT textual prevalece |
| FM-FSM-02 | fsm | F_CTX | implementado_exercitado | scripts/deterministic/orchestrator_fsm.py#L246@FSM | scripts/deterministic/fsm_cli.py#L40@main | tests/test_deterministic_fsm_executor.py#L20@test_fsm_states_and_happy_path_transition | - | code-implementer | confirmado | executor determinístico report-only (S1-S3); SoT textual prevalece |
| FM-FSM-03 | fsm | F_PLAN | implementado_exercitado | scripts/deterministic/orchestrator_fsm.py#L246@FSM | scripts/deterministic/fsm_cli.py#L40@main | tests/test_deterministic_fsm_executor.py#L27@test_fsm_blocks_invalid_transition | - | code-implementer | confirmado | executor determinístico report-only (S1-S3); SoT textual prevalece |
| FM-FSM-04 | fsm | F_ROUTE | implementado_exercitado | scripts/deterministic/orchestrator_fsm.py#L246@FSM | scripts/deterministic/fsm_cli.py#L40@main | tests/test_deterministic_fsm_executor.py#L27@test_fsm_blocks_invalid_transition | - | code-implementer | confirmado | executor determinístico report-only (S1-S3); SoT textual prevalece |
| FM-FSM-05 | fsm | F_EXEC | implementado_exercitado | scripts/deterministic/orchestrator_fsm.py#L246@FSM | scripts/deterministic/fsm_cli.py#L40@main | tests/test_deterministic_fsm_executor.py#L27@test_fsm_blocks_invalid_transition | - | code-implementer | confirmado | executor determinístico report-only (S1-S3); SoT textual prevalece |
| FM-FSM-06 | fsm | F_VAL | implementado_exercitado | scripts/deterministic/orchestrator_fsm.py#L246@FSM | scripts/deterministic/fsm_cli.py#L40@main | tests/test_deterministic_fsm_executor.py#L27@test_fsm_blocks_invalid_transition | - | code-implementer | confirmado | guardas R11/D4/G-H via executor+validador; camada report-only (S1-S3) |
| FM-FSM-07 | fsm | F_SYN | implementado_exercitado | scripts/deterministic/orchestrator_fsm.py#L246@FSM | scripts/deterministic/fsm_cli.py#L40@main | tests/test_deterministic_fsm_executor.py#L20@test_fsm_states_and_happy_path_transition | - | code-implementer | confirmado | transição F_VAL->F_SYN exercitada no executor; emissão F_SYN permanece fail-open |
| FM-GRD-01 | fsm | G-H1 | documentado_sem_codigo | references/fsm-orchestrator.md#L160 | - | - | grep -rn -e "\"G-H1\"" -e "'G-H1'" --include='*.py' scripts/ tests/ | quality-analyst | confirmado | - |
| FM-GRD-02 | fsm | G-H2 | documentado_sem_codigo | references/fsm-orchestrator.md#L161 | - | - | grep -rn -e "\"G-H2\"" -e "'G-H2'" --include='*.py' scripts/ tests/ | quality-analyst | confirmado | - |
| FM-GRD-03 | fsm | G-H3 | implementado_exercitado | scripts/validate-fsm-guards.py#L119@eval_gh3 | Makefile#L44 | tests/test_validate_fsm_guards.py#L131 | - | quality-analyst | confirmado | - |
| FM-GRD-04 | fsm | G-H4 | implementado_exercitado | scripts/validate-fsm-guards.py#L140@eval_gh4 | scripts/validate-fsm-guards.py#L140@eval_gh4 | tests/test_validate_fsm_guards.py#L147 | - | quality-analyst | confirmado | - |
| FM-GRD-05 | fsm | G-H5 | documentado_sem_codigo | references/fsm-orchestrator.md#L164 | - | - | grep -rn -e "\"G-H5\"" -e "'G-H5'" --include='*.py' scripts/ tests/ | quality-analyst | confirmado | - |
| FM-GRD-06 | fsm | G-H6 | documentado_sem_codigo | references/fsm-orchestrator.md#L165 | - | - | grep -rn -e "\"G-H6\"" -e "'G-H6'" --include='*.py' scripts/ tests/ | quality-analyst | confirmado | - |
| FM-GRD-07 | fsm | G-H7 | documentado_sem_codigo | references/fsm-orchestrator.md#L166 | - | - | grep -rn -e "\"G-H7\"" -e "'G-H7'" --include='*.py' scripts/ tests/ | quality-analyst | confirmado | - |
| FM-GRD-08 | fsm | G-H8 | parcial | scripts/validate-fsm-guards.py#L249@eval_d4 | - | tests/test_validate_fsm_guards.py#L109 | - | quality-analyst | confirmado | - |
| FM-GRD-09 | fsm | G-H9 | parcial | scripts/validate-fsm-guards.py#L211@eval_r11 | - | tests/test_validate_fsm_guards.py#L48 | - | quality-analyst | confirmado | - |
| FM-GRD-10 | fsm | G-H10 | implementado_exercitado | scripts/validate-fsm-guards.py#L174@eval_gh10 | scripts/validate-fsm-guards.py#L174@eval_gh10 | tests/test_validate_fsm_guards.py#L184 | - | quality-analyst | confirmado | - |
| FM-CMD-01 | comandos | help | parcial | Makefile#L9 | Makefile#L9 | - | - | quality-analyst | confirmado | - |
| FM-CMD-02 | comandos | lint | implementado_exercitado | scripts/lint_prompts.py#L346@main | Makefile#L20 | tests/test_lint_prompts.py#L29 | - | quality-analyst | confirmado | - |
| FM-CMD-03 | comandos | shellcheck | parcial | Makefile#L23 | Makefile#L23 | - | - | quality-analyst | confirmado | - |
| FM-CMD-04 | comandos | secrets | implementado_exercitado | .github/workflows/ci.yml#L102 | Makefile#L27 | tests/test_gitleaks_secret_scan.py#L172@test_gitleaks_invalid_flag_errors_explicitly_fm_cmd_04 | - | quality-analyst | confirmado | - |
| FM-CMD-05 | comandos | validate | implementado_exercitado | scripts/validate-sot-manifest.py#L65@main | Makefile#L31 | tests/test_validate_sot_manifest.py#L86 | - | quality-analyst | confirmado | - |
| FM-CMD-06 | comandos | validate-contracts | implementado_exercitado | scripts/validate-contract-schemas.py#L655@main | Makefile#L34 | tests/test_validate_contract_schemas.py#L48 | - | quality-analyst | confirmado | - |
| FM-CMD-07 | comandos | validate-gates | implementado_exercitado | scripts/validate-gates-matrix.py#L354@main | Makefile#L37 | tests/test_validate_gates_matrix.py#L30 | - | quality-analyst | confirmado | - |
| FM-CMD-08 | comandos | validate-s3-report | implementado_exercitado | scripts/validate-s3-corpus-report.py#L286@main | Makefile#L40 | tests/test_validate_s3_corpus_report.py#L24 | - | quality-analyst | confirmado | - |
| FM-CMD-09 | comandos | validate-fsm-guards | implementado_exercitado | scripts/validate-fsm-guards.py#L451@main | Makefile#L43 | tests/test_validate_fsm_guards.py#L48 | - | quality-analyst | confirmado | - |
| FM-CMD-10 | comandos | validate-event-log | implementado_exercitado | scripts/validate-event-log.py#L236@main | Makefile#L46 | tests/test_event_log_s5.py#L96 | - | quality-analyst | confirmado | - |
| FM-CMD-11 | comandos | validate-ext-registry | implementado_exercitado | scripts/validate-ext-registry.py#L189@main | Makefile#L49 | tests/test_wired_validators.py#L53 | - | quality-analyst | confirmado | - |
| FM-CMD-12 | comandos | event-append-dry-run | implementado_exercitado | scripts/append-event-log.py#L56@main | Makefile#L52 | tests/test_wired_validators.py#L66 | - | quality-analyst | confirmado | - |
| FM-CMD-13 | comandos | s3-baseline | implementado_exercitado | scripts/validate-s3-corpus-report.py#L286@main | Makefile#L55 | tests/test_validate_s3_corpus_report.py#L24 | - | quality-analyst | confirmado | - |
| FM-CMD-14 | comandos | update | implementado_exercitado | scripts/validate-sot-manifest.py#L65@main | Makefile#L64 | tests/test_validate_sot_manifest.py#L86 | - | quality-analyst | confirmado | - |
| FM-CMD-15 | comandos | audit | parcial | Makefile#L67 | Makefile#L67 | - | - | quality-analyst | confirmado | - |
| FM-CMD-16 | comandos | precommit | parcial | scripts/githooks/pre-commit#L77 | Makefile#L103 | - | - | quality-analyst | confirmado | - |
| FM-CMD-17 | comandos | deterministic | implementado_exercitado | scripts/deterministic/run_tests.py#L1 | Makefile#L55 | tests/test_deterministic_fsm_executor.py#L20@test_fsm_states_and_happy_path_transition | - | code-implementer | confirmado | report-only; não bloqueia audit/CI |
| FM-CMD-18 | comandos | validate-fsm-contract | implementado_exercitado | scripts/validate-fsm-contract.py#L1 | Makefile#L58 | tests/test_validate_fsm_contract.py#L24@test_validate_fsm_contract_real_contract_passes | - | code-implementer | confirmado | paridade contrato/schema/SoT; report-only |
| FM-CMD-19 | comandos | validate-deterministic | implementado_exercitado | scripts/deterministic/fsm_cli.py#L40@main | Makefile#L61 | tests/test_deterministic_fsm_executor.py#L41@test_fsm_cli_smoke | - | code-implementer | confirmado | smoke CLI + validador de contrato; report-only |
| FM-V-20 | validadores | validate-fsm-contract.py | implementado_exercitado | scripts/validate-fsm-contract.py#L1 | Makefile#L58 | tests/test_validate_fsm_contract.py#L24@test_validate_fsm_contract_real_contract_passes | - | code-implementer | confirmado | paridade contrato/schema/SoT FSM+orçamento |
| FM-FSM-08 | fsm | orchestrator_fsm.py | implementado_exercitado | scripts/deterministic/orchestrator_fsm.py#L246@FSM | scripts/deterministic/fsm_cli.py#L40@main | tests/test_deterministic_fsm_executor.py#L20@test_fsm_states_and_happy_path_transition | - | code-implementer | confirmado | executor FSM consultável (report-only) |
| FM-FSM-09 | fsm | fsm_cli.py | implementado_exercitado | scripts/deterministic/fsm_cli.py#L40@main | Makefile#L61 | tests/test_deterministic_fsm_executor.py#L41@test_fsm_cli_smoke | - | code-implementer | confirmado | CLI determinística; fail-closed contrato inválido (S1.4) |
| FM-FSM-10 | fsm | contract_loader.py | implementado_exercitado | scripts/deterministic/contract_loader.py#L93@load_fsm_contract_detailed | scripts/deterministic/orchestrator_fsm.py#L246@FSM | tests/test_deterministic_fsm_executor.py#L34@test_contract_loads_and_has_expected_shape | - | code-implementer | confirmado | loader fail-closed para contrato presente-inválido |
| FM-FSM-11 | fsm | event_log.py | implementado_exercitado | scripts/deterministic/event_log.py#L110@EventLogWriter | scripts/deterministic/fsm_cli.py#L40@main | tests/test_deterministic_fsm_executor.py#L41@test_fsm_cli_smoke | - | code-implementer | confirmado | log JSONL do executor; fail-open no uso |
| FM-FSM-12 | fsm | contracts/fsm.v1.json | implementado_exercitado | contracts/fsm.v1.json#L1 | scripts/deterministic/contract_loader.py#L93@load_fsm_contract_detailed | tests/test_validate_fsm_contract.py#L24@test_validate_fsm_contract_real_contract_passes | - | code-implementer | confirmado | contrato executável derivado do SoT; SoT textual prevalece |
| FM-INS-01 | comandos | install.sh (--force, --install-template) | implementado_exercitado | install/install.sh#L28 | install/install.sh#L28 | tests/test_smoke_install_portability.py#L17@test_smoke_install_portability_fm_ins_01_02_03 | - | quality-analyst | confirmado | - |
| FM-INS-02 | comandos | uninstall.sh | implementado_exercitado | install/uninstall.sh#L12 | install/uninstall.sh#L12 | tests/test_smoke_install_portability.py#L17@test_smoke_install_portability_fm_ins_01_02_03 | - | quality-analyst | confirmado | - |
| FM-INS-03 | comandos | smoke-install-portability.sh | implementado_exercitado | install/smoke-install-portability.sh#L9 | install/smoke-install-portability.sh#L9 | tests/test_smoke_install_portability.py#L17@test_smoke_install_portability_fm_ins_01_02_03 | - | quality-analyst | confirmado | - |
| FM-INS-04 | comandos | githooks/pre-commit | implementado_exercitado | scripts/githooks/pre-commit#L77 | scripts/githooks/pre-commit#L77 | tests/test_lint_prompts.py#L29 | - | quality-analyst | confirmado | - |
| FM-INS-05 | comandos | ralph-loop/setup-ralph-loop.sh | implementado_exercitado | scripts/ralph-loop/setup-ralph-loop.sh#L5 | scripts/ralph-loop/setup-ralph-loop.sh#L5 | tests/test_ralph_loop_scripts.py#L52@test_setup_ralph_loop_creates_state_file_fm_ins_05 | - | quality-analyst | confirmado | - |
| FM-INS-06 | comandos | ralph-loop/stop-hook.sh | implementado_exercitado | scripts/ralph-loop/stop-hook.sh#L5 | scripts/ralph-loop/stop-hook.sh#L5 | tests/test_ralph_loop_scripts.py#L88@test_stop_hook_safe_without_transcript_fm_ins_06 | - | quality-analyst | confirmado | - |
| FM-T-01 | tools | question | runtime_only | docs/FUNCTIONAL_MAP.md#L106 | - | - | - | quality-analyst | confirmado | - |
| FM-T-02 | tools | browse | runtime_only | docs/FUNCTIONAL_MAP.md#L107 | - | - | - | quality-analyst | confirmado | - |
| FM-T-03 | tools | glob | runtime_only | docs/FUNCTIONAL_MAP.md#L108 | - | - | - | quality-analyst | confirmado | - |
| FM-T-04 | tools | read | runtime_only | docs/FUNCTIONAL_MAP.md#L109 | - | - | - | quality-analyst | confirmado | - |
| FM-T-05 | tools | write | runtime_only | docs/FUNCTIONAL_MAP.md#L110 | - | - | - | quality-analyst | confirmado | - |
| FM-T-06 | tools | edit | runtime_only | docs/FUNCTIONAL_MAP.md#L111 | - | - | - | quality-analyst | confirmado | - |
| FM-T-07 | tools | grep | runtime_only | docs/FUNCTIONAL_MAP.md#L112 | - | - | - | quality-analyst | confirmado | - |
| FM-T-08 | tools | bash | runtime_only | docs/FUNCTIONAL_MAP.md#L113 | - | - | - | quality-analyst | confirmado | - |
| FM-T-09 | tools | task (delegação) | runtime_only | docs/FUNCTIONAL_MAP.md#L114 | - | - | - | quality-analyst | confirmado | - |
| FM-T-10 | tools | skill | runtime_only | docs/FUNCTIONAL_MAP.md#L115 | - | - | - | quality-analyst | confirmado | - |
| FM-GT-01 | gates | lint prompts (P0) | implementado_exercitado | scripts/lint_prompts.py#L346@main | Makefile#L21 | tests/test_lint_prompts.py#L29 | - | quality-analyst | confirmado | - |
| FM-GT-02 | gates | shellcheck A-009 (P0) | parcial | Makefile#L23 | .github/workflows/ci.yml#L42 | - | - | quality-analyst | confirmado | - |
| FM-GT-03 | gates | validate-sot-manifest (P0) | implementado_exercitado | scripts/validate-sot-manifest.py#L65@main | Makefile#L32 | tests/test_validate_sot_manifest.py#L86 | - | quality-analyst | confirmado | - |
| FM-GT-04 | gates | secret-scan gitleaks (P0) | implementado_exercitado | .github/workflows/ci.yml#L102 | Makefile#L27 | tests/test_gitleaks_secret_scan.py#L90@test_gitleaks_detects_synthetic_secret_fm_gt_04 | - | quality-analyst | confirmado | - |
| FM-GT-05 | gates | pytest (P0 no CI) | implementado_exercitado | .github/workflows/ci.yml#L62 | .github/workflows/ci.yml#L62 | tests/test_implementation_audit.py#L68 | - | quality-analyst | confirmado | - |
| FM-GT-06 | gates | validate-architecture-contract R12 (P0) | implementado_exercitado | scripts/validate-architecture-contract.py#L404@main | .github/workflows/ci.yml#L45 | tests/test_architecture_contract.py#L90 | - | quality-analyst | confirmado | - |
| FM-GT-07 | gates | validate-skills R13 (P0) | implementado_exercitado | scripts/validate-skills.py#L263@main | .github/workflows/ci.yml#L48 | tests/test_validate_skills.py#L58 | - | quality-analyst | confirmado | - |
| FM-GT-08 | gates | contract-schemas (report-only) | implementado_exercitado | scripts/validate-contract-schemas.py#L655@main | Makefile#L35 | tests/test_validate_contract_schemas.py#L48 | - | quality-analyst | confirmado | - |
| FM-GT-09 | gates | subagent-summary (report-only) | implementado_exercitado | scripts/validate-subagent-summary.py#L73@main | Makefile#L35 | tests/test_validate_subagent_summary.py#L97 | - | quality-analyst | confirmado | - |
| FM-GT-10 | gates | gates-matrix anti-drift (report-only) | implementado_exercitado | scripts/validate-gates-matrix.py#L354@main | Makefile#L38 | tests/test_validate_gates_matrix.py#L30 | - | quality-analyst | confirmado | - |
| FM-GT-11 | gates | S3 corpus report (report-only) | implementado_exercitado | scripts/validate-s3-corpus-report.py#L286@main | Makefile#L41 | tests/test_validate_s3_corpus_report.py#L24 | - | quality-analyst | confirmado | - |
| FM-GT-12 | gates | validate-fsm-guards (report-only) | implementado_exercitado | scripts/validate-fsm-guards.py#L451@main | Makefile#L44 | tests/test_validate_fsm_guards.py#L48 | - | quality-analyst | confirmado | - |
| FM-GT-13 | gates | validate-event-log (report-only) | implementado_exercitado | scripts/validate-event-log.py#L236@main | Makefile#L47 | tests/test_event_log_s5.py#L96 | - | quality-analyst | confirmado | - |
| FM-GT-14 | gates | validate-ext-registry (report-only) | implementado_exercitado | scripts/validate-ext-registry.py#L189@main | Makefile#L50 | tests/test_wired_validators.py#L53 | - | quality-analyst | confirmado | - |
| FM-GT-15 | gates | append-event-log dry-run (report-only) | implementado_exercitado | scripts/append-event-log.py#L56@main | Makefile#L53 | tests/test_wired_validators.py#L66 | - | quality-analyst | confirmado | - |
| FM-GT-16 | gates | gate readiness (report-only) | implementado_exercitado | scripts/gate-readiness.py#L270@main | .github/workflows/gate-metrics.yml#L32 | tests/test_gate_readiness.py#L68 | - | quality-analyst | confirmado | - |
| FM-GT-17 | gates | branch protection (2 required checks) | documentado_sem_codigo | docs/PUBLISHING_CLASS_C.md#L19 | - | - | grep -rn "branch_protection" scripts/ | quality-analyst | confirmado | - |
