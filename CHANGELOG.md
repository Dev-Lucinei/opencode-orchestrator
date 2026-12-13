# Changelog

Política simples (mínima): registrar mudanças versionadas relevantes por data/onda. Categorias sugeridas: Added, Changed, Fixed, Security. Gate de commit: incluir entrada no CHANGELOG ou registrar waiver explícito do mantenedor quando a política aplicável exigir.

## [Unreleased]

### Added
- Executor determinístico FSM consultável/report-only (`scripts/deterministic/orchestrator_fsm.py`, `fsm_cli.py`, `contract_loader.py`, `event_log.py`) + contrato executável `contracts/fsm.v1.json` e schema `schemas/fsm.v1.schema.json` (derivados do SoT textual; SoT prevalece em conflito).
- `scripts/validate-fsm-contract.py`: validação estrutural mínima (stdlib) + paridade contrato↔SoT FSM (estados/transições/guardas/precedência/D4/P9) + budgets C0-C6/cap no SoT de orçamento; âncora ausente => `[LACUNA]` explícita. Target `make validate-fsm-contract` (report-only).
- ADR: `docs/adr/ADR-002-deterministic-fsm-executor.md`. Testes: `tests/test_validate_fsm_contract.py`, `tests/test_deterministic_fsm_executor.py`.
- ADR-003 (Proposta, sanitizada): `docs/adr/ADR-003-browser-automation-c-plus.md` — arquitetura C+ (local execution / remote orchestration / artifact contract) para automação de navegador; sem host/artefatos efêmeros; contagem de testes não recalculada; termo "Classe C" corrigido (ações remotas/publicação/ativação). Referência de controle: `docs/CONTROLS_MATRIX.md`.

### Changed
- `make validate-deterministic` passa a usar `validate-fsm-contract.py` (schema+paridade) antes do smoke CLI.
- `docs/CONTROLS_MATRIX.md`, `docs/ARCHITECTURE.md` (§5.3), `docs/IMPLEMENTATION_MAP.md`, `docs/FUNCTIONAL_MAP.md`: camada determinística registrada como Normativo+Verificável (Degrau A report-only) com `[LACUNA runtime]` para enforcement (Degrau B).

## 2026-12-05 — Volta 5: emissão fail-open do event log no F_SYN (loop enforcement-observability) (Classe C)

### Added
- `scripts/emit-fsyn-event.py`: wrapper stdlib que monta um evento `event-log.v1` mínimo e delega a escrita ao `append-event-log.py` (`--event-type/--status/--scope-key/--evidence/--dry-run/--log`). **Fail-open:** sempre exit 0; falha de append imprime `[AVISO] event log: <motivo>` em stderr e não bloqueia a resposta. Campos truncados; não registrar segredos.
- `tests/test_emit_fsyn_event.py`: sucesso (linha válida gravada), log existente malformado (exit 0 + aviso, conteúdo preservado), evento inválido (exit 0 + aviso, nada gravado) e `--dry-run` sem escrita.
- `docs/proposals/adr-event-log-emission.md`: ADR da emissão em `F_SYN` (contexto, fail-open, formato, local do log, privacidade, idempotência, rollback, limites).

### Changed
- `orchestrator-agent.md` §3.9 e `references/fsm-orchestrator.md` §5: regra mínima de emissão no `F_SYN` via `emit-fsyn-event.py` (fail-open, sem segredos). `sot-manifest.json` recalculado (`--update`; só `fsm-orchestrator` mudou de sha256).
- `docs/CONTROLS_MATRIX.md`: linha do event log (emissão fail-open no `F_SYN` + wrapper).
- `docs/loops/.state/enforcement-observability.state.json` e `docs/loops/enforcement-observability-evidence.md`: volta 5 registrada; `open_gaps` 1 → 0; estado terminal `sucesso`.

## 2026-12-05 — Volta 4: gate readiness via artifact (loop enforcement-observability)

### Added
- `scripts/gate-readiness.py`: calcula prontidão de promoção de gates report-only a partir do artifact do workflow `gate-metrics` (stdlib, sem rede no cálculo; `--artifact/--collect/--min-runs/--min-days/--json`). `READY` exige `>=10` sucessos consecutivos, janela `>=14` dias e 0 falhas; 0 runs ⇒ `NOT_READY` (`sem dados`). Exit: 0 relatório, 2 artifact inválido, 3 coleta `[LACUNA]` (nunca inventa dados).
- `.github/workflows/gate-metrics.yml`: workflow semanal + `workflow_dispatch` (`permissions: contents: read, actions: read`) que coleta o artifact via `gh`, roda o relatório e publica o JSON (`actions/upload-artifact@v4`, retenção 30 dias). Não roda em PRs.
- `tests/test_gate_readiness.py`: casos vazio/`sem dados`, janela curta, janela completa (`READY`), falha recente (reset), step ausente ignorado e artifact inválido (exit 2).

### Changed
- `docs/ARCHITECTURE.md` §5.3: nota de prontidão de promoção (artifact `gate-metrics` → `gate-readiness.py`); matriz de gates inalterada.
- `docs/CONTROLS_MATRIX.md`: linha do controle de gate readiness.
- `docs/loops/.state/enforcement-observability.state.json` e `docs/loops/enforcement-observability-evidence.md`: volta 4 registrada; `open_gaps` 2 → 1.

## 2026-12-05 — Volta 3: baseline S3 estruturado + drift (loop enforcement-observability)

### Added
- `scripts/validate-s3-corpus-report.py`: `baseline_drift` (deltas por métrica + `regression`), `baseline_source` (`structured|legacy|unknown`), `baseline_note`; linha correspondente no relatório humano.
- `tests/test_validate_s3_corpus_report.py`: casos de baseline estruturada, string legada, regressão simulada (false positive), baseline inválida/ausente (sem crash) e saída humana.

### Changed
- `tests/fixtures/s3-payload-real/corpus-manifest.json`: campo `baseline` migrado de string legada para objeto JSON (mesmos números), preservando a leitura do formato antigo.
- `docs/RUNBOOK_ROLLOUT_ROLLBACK.md` §9: re-baseline no formato estruturado, leitura legada e interpretação de `baseline_drift`.
- `docs/loops/.state/enforcement-observability.state.json` e `docs/loops/enforcement-observability-evidence.md`: volta 3 registrada; `open_gaps` 3 → 2.

## 2026-12-05 — Volta 2: wiring report-only dos validadores órfãos (loop enforcement-observability)

### Added
- `tests/fixtures/fsm-guards/{valid,invalid}.json`, `tests/fixtures/event-log/{valid,invalid}.jsonl`, `tests/fixtures/event-log/append-event.json`, `tests/fixtures/ext-registry/{valid,invalid}.jsonl`: fixtures versionadas (válidas passam; inválidas falham) para os validadores antes órfãos.
- `tests/test_wired_validators.py`: teste negativo parametrizado (valid → exit 0; invalid → exit != 0) e verificação de que `append-event-log --dry-run` não escreve log real.
- Targets `Makefile`: `validate-fsm-guards`, `validate-event-log`, `validate-ext-registry`, `event-append-dry-run` (com `help` e `.PHONY`).

### Changed
- `Makefile` (`audit`): os 4 targets entram em modo **report-only** (`|| echo "[AVISO] ..."`), sem bloquear.
- `.github/workflows/ci.yml` (`p0-contracts`): step `Validators wiring (report-only)` com `continue-on-error: true` executando os 4 targets. **Sem promoção a gate bloqueante.** `secret-scan` inalterado.
- `docs/ARCHITECTURE.md` §5.3, `docs/CONTROLS_MATRIX.md`: linhas dos 4 gates/controles (report-only, não bloqueante).
- `docs/loops/.state/enforcement-observability.state.json` e `docs/loops/enforcement-observability-evidence.md`: volta 2 registrada; `open_gaps` 7 → 3.

## 2026-12-05 — Cadência S3 (CI + agendado) e re-baseline documentado

### Added
- `.github/workflows/s3-cadence.yml`: workflow agendado (cron semanal `0 6 * * 1` + `workflow_dispatch`) que roda `validate-s3-corpus-report.py` (JSON em `/tmp/s3-report.json` + versão humana) e publica o JSON como artefato (`actions/upload-artifact@v4`, retenção 30 dias). Sem secrets, sem issues, sem push/commit.
- `Makefile`: alvo `s3-baseline` (documentado no `help`) que imprime relatório humano + JSON para re-baseline **manual** do corpus; não escreve no manifest.

### Changed
- `.github/workflows/ci.yml`: step `S3 corpus report (report-only)` (`continue-on-error: true`, `validate-s3-corpus-report.py --json`) no job `p0-contracts`, após o step anti-drift da matriz de gates. **Sem promoção a gate bloqueante.**
- `docs/RUNBOOK_ROLLOUT_ROLLBACK.md` §9: subseção "Cadência S3 e re-baseline" (quando rodar, como re-basear via PR, critério de alarme).
- `docs/CONTROLS_MATRIX.md`: linha do controle S3 (report-only + cadência semanal) com evidência de script/Makefile/CI/workflow.

## 2026-12-05 — H2: fonte única de branch protection + lint local portátil

### Changed
- `docs/ARCHITECTURE.md` §5.3: coluna de merge substitui `[LACUNA]` por `merge bloqueado por branch protection (2 required checks; ver PUBLISHING_CLASS_C G4)`.
- `docs/CONTROLS_MATRIX.md` GAP-01-L5: `[LACUNA]` → `[VERIFICADO/PASS]` com evidência (`GH006` + 2 required checks) e referência a `docs/PUBLISHING_CLASS_C.md` (fonte única do estado remoto).
- `Makefile` (`make lint`): adiciona `--portable --sot-manifest references/sot-manifest.json` para usar o manifesto SoT do repo em vez do runtime.

## 2026-12-05 — Fluxo de publicação PR-based documentado

### Changed
- `docs/RUNBOOK_ROLLOUT_ROLLBACK.md` §8: subseção "Fluxo PR-based (obrigatório; master protegida)" com sequência canônica, notas e troubleshooting (`GH006`, `Not possible to fast-forward`).
- `docs/PUBLISHING_CLASS_C.md`: estado atual do remoto (master protegida, 2 required checks), G4 = PASS e passos do PR no checklist.
- `AGENTS.md`: seção "Publicação (Classe C)" reforça master protegida, publicação via PR/squash e sincronização com `git reset --hard origin/master`.

## 2026-12-05 — H1: drift de inventário + wiring anti-drift report-only + baseline S3

### Changed
- **S1/S2 (drift de inventário):** contagens de prompts normalizadas para **18 prompts / 17 subagentes** em `README.md`, `docs/ARCHITECTURE.md` e `scripts/README.md`; tabela de agentes do `README.md` completada com `sdlc-systems-analyst`.
- **S2 (skills):** lista de skills corrigida para as **10** reais em `docs/ARCHITECTURE.md` e `docs/PORTABILITY.md` (inclui `loop-spec`); nome `critica-construtiva` → `critica-construciva` (docs e exemplo FSM em `docs/proposals/fsm_do_orchestrator_specification.md`).

### Added
- **A3 (anti-drift report-only):** alvo `validate-gates` no `Makefile` e passo em `audit`; step `Gates matrix anti-drift (report-only)` com `continue-on-error: true` no CI (`validate-gates-matrix.py`). Não bloqueante; sem promoção.

### Changed (test)
- **S3 (baseline):** baseline de payload real preenchido em `tests/fixtures/s3-payload-real/corpus-manifest.json` (calibração 2026-12-05; entries=14, runs=20, matches=20, false_positives=0, false_negatives=0, infra_errors=0).

## 2026-12-05 — Resíduo (c): normalização de nome de skill no SoT

### Fixed
- **SoT:** `references/fsm-orchestrator.md` — `critica-construtiva` → `critica-construciva` (2 ocorrências, sem mudança semântica).
- **Skill payload:** `skills/challenger-premortem/SKILL.md` — `critica-construtiva` → `critica-construciva`.
- **Manifesto SoT:** `references/sot-manifest.json` recalculado via `validate-sot-manifest --update` (sha256 de `fsm-orchestrator` + `last_verified_at`).

## 2026-12-05 — Limpeza R07: remoção de emojis em prompts

### Changed
- **R07 (lint):** removidos 13 emojis decorativos dos corpos de `tech-lead.md`, `gerente-projeto.md`, `gerente-produto.md` e `quality-gate-scaffold.md`; sem mudança semântica. `lint_prompts` agora reporta `avisos=0`.

## 2026-12-04 — Rodada SDLC Agêntico S1-S8 (contratos, gates, FSM, event-log, trace)

### Added
- **S1 (contratos DP-4/A-013):** `docs/proposals/s1-schemas-decision.md`; `scripts/validate-subagent-summary.py` reforçado; `tests/test_validate_subagent_summary.py`; reforços S1 em `scripts/validate-contract-schemas.py` e `tests/test_validate_contract_schemas.py` (uso efetivo de schemas, paridade/meta).
- **S3 (corpus report-only):** `scripts/validate-s3-corpus-report.py`, `tests/test_validate_s3_corpus_report.py`, `tests/fixtures/s3-payload-real/**`; target `validate-s3-report` no `Makefile` (report-only, best-effort).
- **S4 (FSM guards):** `scripts/validate-fsm-guards.py`, `scripts/validate-fsm-guards.md`, `tests/test_validate_fsm_guards.py`.
- **S5 (event log):** `schemas/event-log-event.v1.schema.json`, `scripts/validate-event-log.py`, `scripts/append-event-log.py`, `tests/test_event_log_s5.py`, `docs/event-log-spec.md`.
- **S6 (trace/evidência tipada):** `references/evidencia-tipificada.md`, `schemas/work-item-trace.v1.schema.json`, `templates/work-item-trace.v1.template.md`, `docs/proposals/pilots/s1-work-item-trace.v1.json`, `tests/test_validate_work_item_trace.py`; extensão compatível em `scripts/validate-contract-schemas.py`.
- **S8 (lacuna runtime):** `docs/proposals/s8-runtime-enforcement-lacuna.md` registrando `[LACUNA runtime]`.
- **Docs/proposta:** `docs/proposals/sdlc_agentico_evolution_s1_s8.md`.

### Changed
- **S2 (higiene gates/CI):** `.github/workflows/ci.yml`, `docs/ARCHITECTURE.md`, `scripts/validate-gates-matrix.py` (alinhamento/observabilidade report-only; sem promoção bloqueante).
- **S7 (agentes):** `orchestrator-agent.md`, `sdlc-systems-analyst.md` atualizados conforme rodada S1-S8.
- **SoT manifest:** `references/sot-manifest.json` atualizado para incluir `references/evidencia-tipificada.md`.

### Notes
- Gates report-only mantidos; **sem promoção a bloqueante** nesta rodada.
- S8: enforcement runtime permanece `[LACUNA runtime]` (ver `docs/proposals/s8-runtime-enforcement-lacuna.md`); controles documentais/verificáveis apenas onde aplicável.
- Validação pós-rodada (sessão): `python3 -m pytest -q` => 184 passed, 3 subtests; precommit full verde.

## 2026-12-04 — Correção A+B1+B2 (schema R12, governança report-only, anti-drift matriz)

### Added
- `schemas/architecture-anchors.v1.schema.json`: schema formal (JSON Schema draft 2020-12) do manifesto `contracts/architecture-anchors.v1.json` (A1).
- `scripts/validate-gates-matrix.py`: validador anti-drift matriz §5.3 vs Makefile/CI/pre-commit, report-only/local (B1).
- `tests/test_validate_gates_matrix.py`: cobertura positiva/negativa do validador anti-drift de matriz (B1).

### Changed
- `scripts/validate-architecture-contract.py`: validação estrutural leve do manifesto R12 (campos/tipos/shape), emitindo ERRO R12 determinístico em manifesto ausente, JSON inválido ou shape inválido (A1).
- `tests/test_architecture_contract.py`: testes negativos para manifesto ausente, JSON inválido e shape inválido (A2).
- `docs/ARCHITECTURE.md` §5.3: owner, cadência de revisão e critérios objetivos de promoção report-only→bloqueante para validadores de contrato; observabilidade report-only (logs CI step, revisão periódica owner, issue opcional) com `continue-on-error: true` mantido (A3, B2).
- `scripts/README.md`: alinhado à governança report-only com referência à matriz canônica §5.3 como fonte única (A3).

### Notes
- Gates reportados verdes: lint 17/0/13, arch-contract R12 0/0, skills 10/0/0, sot-manifest OK 12+3, pytest 110 passed 3 subtests, shellcheck OK, validate-gates-matrix OK.

## 2026-12-04 — GAP-04 Inc 1 (manifesto declarativo de âncoras R12)

### Added
- `contracts/architecture-anchors.v1.json`: manifesto declarativo versionado de âncoras/inventário/cross-refs R12 (fonte canônica; GAP-04 Inc 1).

### Changed
- `scripts/validate-architecture-contract.py`: refatorado para consumir o manifesto declarativo com paridade 1:1 (zero diff de findings no estado atual); CLI preservada (`--root --verbose`) e `--manifest` opcional aditivo; manifesto ausente/inválido falha explicitamente como ERRO R12 determinístico.
- `tests/test_architecture_contract.py`: adiciona teste de paridade 1:1 (baseline repo atual e manifesto explícito).
- `docs/ARCHITECTURE.md` e `scripts/README.md`: documentam manifesto `contracts/architecture-anchors.v1.json` e uso de `--manifest`.

### Notes
- Gates reportados verdes: lint 17/0/13, arch-contract R12 0/0, skills 10/0/0, sot-manifest OK 12+3, pytest 103 passed, shellcheck OK.

## 2026-12-04 — GAP-02 Degrau A (defesa em profundidade @general/Classe C)

### Changed
- `orchestrator-agent.md`: reforça deny list `@general` com exigência de `mission_contract` completo em cenário não trivial e recusa explícita em ausência/incompletude; explicita separação Degrau A (documental/verificável) e Degrau B (`[LACUNA runtime]`); marca confirmação Classe C via `question` como controle Degrau A.
- `references/contrato-missao-general.md`: adiciona escopo GAP-02 Degrau A/B, checklist de recusa/validação e exigência de deny list em `forbidden_actions`.
- `docs/CONTROLS_MATRIX.md`: atualiza controles `@general`, Classe C e síntese GAP-02 com separação explícita Degrau A/Degrau B, evidências, lacunas e critérios de fechamento.
- `docs/PUBLISHING_CLASS_C.md`: reforça G1 com coleta via `question` (opções selecionáveis + `(Recomendado)`) como Degrau A; proíbe tratar confirmação documental como enforcement runtime.
- `docs/ARCHITECTURE.md`: alinha guardrail de deny list `@general` ao GAP-02 Degrau A com ponteiro para `CONTROLS_MATRIX.md`.
- `references/sot-manifest.json`: atualiza hash/metadata após edição de SoT (`contrato-missao-general`).

### Notes
- GAP-02 Degrau A: controles documentais/verificáveis no repo (deny list, `mission_contract`, `question`, G1-G6, anti-inferência, evidência). Degrau B permanece `[LACUNA runtime]` (ACL/sandbox/tool enforcement, confirmação/bloqueio técnico UI/runtime, telemetria/budget enforcement, anti-bypass técnico) — sem claim de runtime enforcement.
- Gates reportados verdes pelo usuário: lint 17/0/13, arch-contract R12 0/0, skills 10/0/0, sot-manifest OK 12+3, pytest 102 passed.

## 2026-12-04 — GAP-06 (ADR modo install estável/snapshot)

### Added
- `docs/adr/ADR-001-install-stable-snapshot.md`: ADR proposta para modo de instalação `dev|stable` snapshot, com `--status` read-only, rollback, compatibilidade dev↔stable, lacunas explícitas (origem do snapshot, assinatura/integridade, install-state) e plano futuro W6a/W6b/W6c (design, sem implementação).

### Notes
- GAP-06 registrado como decisão de design; nenhuma implementação de código realizada nesta entrega. `docs/proposals/dag_hibrida.md` não incluído.

## 2026-12-03 — GAP-05 (validadores de contrato em report-only)

### Changed
- `Makefile`: adiciona target `validate-contracts` (pytest dos validadores DP-4/A-013) e inclui em `audit` como best-effort report-only; `.PHONY` atualizado.
- `.github/workflows/ci.yml`: adiciona step `Contract validators (report-only)` em `p0-contracts` com `continue-on-error: true`.
- `docs/ARCHITECTURE.md` §5.3: atualiza matriz para refletir validadores em report-only (CI/Makefile), pre-commit não bloqueante e promoção a bloqueante após evidência de baixo ruído.
- `README.md`, `AGENTS.md`, `scripts/README.md`: documentação alinhada à política report-only dos validadores de contrato.

### Notes
- Sinal estável: `python3 -m pytest -q tests/test_validate_contract_schemas.py tests/test_validate_subagent_summary.py` (42 testes). Gates locais reportados verdes: lint 17/0/13, arch-contract R12 0/0, skills 10/0/0, sot-manifest OK 12+3, pytest 102 passed, shellcheck OK, make validate-contracts 42 passed.

## 2026-12-03 — GAP-01 (matriz de controles Normativo/Verificável/Runtime-enforced)

### Added
- `docs/CONTROLS_MATRIX.md`: matriz GAP-01 com metodologia de classificação (Normativo/Verificável/Runtime-enforced), controles mínimos, referências cruzadas para gates P0 de `docs/ARCHITECTURE.md` §5.3, lacunas `[LACUNA runtime]` e próximos passos.

### Changed
- `docs/ARCHITECTURE.md` §5.3: ponteiro para `docs/CONTROLS_MATRIX.md` como referência de classificação por controle (GAP-01).

## 2026-12-03 — W5-min (anti-drift gates P0 + fatia GAP-05)

### Added
- `docs/BACKLOG_W5_MIN_ANTI_DRIFT.md`: backlog W5-min com GAP-03/GAP-05, evidências e limites de escopo.
- `docs/ARCHITECTURE.md` §5.3: matriz canônica de gates P0 (comando, Makefile/pre-commit/CI, blocking/best-effort, evidências) e status opcional/local+documentado para `validate-contract-schemas.py` e `validate-subagent-summary.py`.
- `tests/test_lint_prompts.py`: cobertura CLI para `--skip-r12 --skip-r13 --skip-sot` e comportamento padrão sem skips.

### Changed
- `scripts/lint_prompts.py`: flags `--skip-r12`, `--skip-r13`, `--skip-sot` para evitar dupla execução quando R12/R13/SoT rodam como gates nomeados separados; comportamento padrão preservado.
- `.github/workflows/ci.yml` e `scripts/githooks/pre-commit`: `lint_prompts` usa `--skip-r12 --skip-r13 --skip-sot`; R12/R13/SoT permanecem como gates nomeados separados (observabilidade preservada).
- `README.md`, `AGENTS.md`, `scripts/README.md`: alinhados à matriz canônica §5.3; drift de `scripts/README.md` corrigido (pre-commit subset P0, escopo shellcheck canônico, gitleaks determinístico no CI).

### Notes
- Gates locais reportados verdes: lint 17/0/13; arch-contract R12 0/0; skills 10/0/0; sot-manifest OK 12+3; pytest 102 passed; shellcheck OK.
- GAP-05: validadores de contrato/summary permanecem opcionais/local+documentados (sem promoção a bloqueante nesta fatia).

## 2026-12-03 — W4 (rollout/rollback/portabilidade + gate Classe C)

### Added
- **A-016:** `docs/RUNBOOK_ROLLOUT_ROLLBACK.md` com pré-requisitos, rollout/install, verificação de layout/symlinks, rollback/uninstall, backup `--force`, smoke em sandbox `/tmp` e troubleshooting.
- **A-016:** `install/smoke-install-portability.sh` (shellcheck-clean) para smoke automatizado de portabilidade: install, idempotência, layout, `--force` backup, preservação de entradas locais, uninstall gerenciado.
- **A-017:** `docs/PUBLISHING_CLASS_C.md` com checklist binário Classe C (autorização explícita, secret-scan limpo, CI P0 verde, branch protection verificada/`[LACUNA]`, escopo declarado, sem `--no-verify`; nenhuma ação executável sem gate).

### Changed
- `README.md` e `AGENTS.md`: links curtos para runbook e checklist Classe C; política Classe C reforçada.
- `install/install.sh` e `install/uninstall.sh`: correção de exit code sob `set -e` quando arrays de resumo vazios.

### Notes
- Gates locais: pytest 100 passed; lint 17/0/13; skills 10/0/0; arch-contract R12 0/0; sot-manifest OK 12+3; shellcheck canônico OK; smoke portabilidade `PASS=58 FAIL=0`.
- `docs/proposals/dag_hibrida.md` permanece untracked (D4). Publicação remota permanece NO-GO sem gates Classe C.

## 2026-12-03 — W3 + unificação de skills

### Added
- **A-013:** Schemas v1 e CLI stdlib `scripts/validate-contract-schemas.py` para `dp4-summary`, `delegation_plan`, `mission_contract`, `context_budget`, `ext-registry-event`; testes positivos/negativos.
- **A-014:** Observabilidade mínima R8-R10 quando `truncamento=aplicado`; gate heurístico P0-P2 não truncados silenciosamente (`[LACUNA processual]` documentada).
- **A-015:** Gate de segurança externa reforçado: `externa_nao_validada` até validação local; rejeição heurística para `status=done` sem confirmação local; rotulagem reforçada em refs/docs.

### Changed
- **Unificação de skills:** `skills/critica-construciva/SKILL.md` v2.0.0 passa a cobrir modo Crítica + modo Diagnóstico (PSIO canônico preservado: pivô/refinamento, DIAGNÓSTICO BLOQUEADO, >=2 validações + Plano B, C/CE/P/I/L, steel-man, etc.).
- Mapeamentos R13 e refs normativas/operacionais/propostas atualizados; `references/sot-manifest.json` atualizado por mudanças legítimas de SoT.

### Removed
- **PSIO separado:** `skills/psio-diagnostico-iterativo/` removido (absorvido por `critica-construciva`).

### Notes
- Gates locais: pytest 100 passed; lint 17/0/13; skills 10/0/0; arch-contract R12 0/0; sot-manifest OK 12+3; shellcheck canônico OK.
- `docs/proposals/dag_hibrida.md` permanece untracked (D4).

## 2026-12-03 — W2 (qualidade/segurança/portabilidade)

### Changed
- **A-009:** ShellCheck unificado no escopo canônico `install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh` em Makefile, pre-commit e CI; documentação alinhada.
- **A-010:** Gitleaks local determinístico e acionável sem quebrar onboarding: pin `8.30.1`, resolução `GITLEAKS_BIN`/`PATH`/`/tmp/opencode/gitleaks/gitleaks`, aviso determinístico com bootstrap quando ausente; CI permanece gate determinístico.
- **A-012:** Pre-commit alinhado ao subset P0 (shellcheck, gitleaks conforme A-010, lint_prompts, validate-architecture-contract, validate-skills, validate-sot-manifest); `pytest -q` apenas com `PRECOMMIT_FULL=1`; `make precommit` delega ao hook.

### Added
- **A-011:** `tests/test_skills_portability.py` para bloquear paths pessoais absolutos em `skills/`.

### Fixed
- **A-011:** Removidos paths pessoais absolutos de `skills/external-agent-consultation/SKILL.md`, `skills/external-agent-consultation/references/transport-selector-and-registry-schema.md`, `skills/kimi-webbridge/SKILL.md`, `skills/monitor-opencode/references/log-anatomy.md` (links relativos/placeholders portáveis).

### Notes
- Gates locais: pytest 76 passed; lint 17/0/13; arch-contract R12 0/0; skills 11/0/0; sot-manifest OK 12+3; shellcheck canônico OK. `docs/proposals/dag_hibrida.md` permanece untracked (D4).

## 2026-12-03 — W1 (refatoração/governança)

### Changed
- **A-003.2/D1-D3:** `references/sot-manifest.json` expandido para 12 SoTs + 3 inventory + policy D1; papéis alinhados (`fsm-orchestrator`, `delegacao-e-board` como SoT; `orcamento-contexto-adaptativo`, `padrao-autorizacao-envio-externo` como normative-reference); refs normativas adicionadas (`loop-spec-conventions`, `prompt-architect-spec`, `contrato-missao-general`, `handoff-gestao`, `ralph-executor-policy`, `implementer-checklist`).

### Added
- **A-004:** `scripts/validate-sot-manifest.py` valida enum de role, completude `references/*.md` em `sots[]|inventory[]` e rejeita role obrigatório em inventory; testes atualizados.
- **A-006/R14:** `scripts/lint_prompts.py` enforce mecânico de `Contrato de Saída (DP-4...)` para subagentes, com exceção explícita para `orchestrator-agent.md` (Contrato de Validação/F_SYN); testes R14.
- **A-007:** `scripts/validate-subagent-summary.py` checks shape R8/R9/R10; limites processuais R2/R5/R6/R7/R11 documentados como `[LACUNA processual]`; testes.
- **A-008/R15:** quarentena anti-ingestão de `docs/proposals/` com banner `Status: proposal-quarantined` obrigatório e lint contra referência normativa a proposals; testes R15.

### Notes
- `docs/proposals/dag_hibrida.md` recebeu banner de quarentena mas permanece untracked/fora deste commit por decisão do mantenedor (D4).
- Gates locais: pytest 75 passed; lint prompts 17/0/13; validate-sot-manifest OK 12+3; architecture-contract R12 0/0; skills 11/0/0. Gitleaks local ausente ([LACUNA operacional]).
