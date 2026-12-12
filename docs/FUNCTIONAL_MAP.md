# Mapa funcional do `opencode-orchestrator`

Inventário verificável das funcionalidades do repositório, por categoria, com evidência `file:`/`cmd:` por item. Gerado e fechado pelo loop [`mapeamento-funcionalidades-loop.md`](loops/mapeamento-funcionalidades-loop.md); o check externo é [`scripts/functional-map-audit.py`](../scripts/functional-map-audit.py).

## Convenções

- **Status:** `verificado` (existe no repo e a evidência foi conferida), `lacuna-runtime` (fornecido/limitado pelo runtime; só em `tools`/`subagentes`), `nao-verificado` (mapeado, pendente), `nao-mapeado` (canônico ausente).
- **Evidência:** `file:<path>` (opcional `:linha`/`#L<linha>`) ou `cmd:<comando verificável>`.
- **Itens canônicos** (cruzados pelo audit): `scripts/*.py`, `skills/*/SKILL.md`, prompts `*.md` da raiz (exceto docs raiz), `.github/workflows/*.yml`, estados `F_IN..F_SYN`, guardas `G-H1..G-H10` e targets do `Makefile`.
- `lacuna-runtime` **nunca** fecha um artefato canônico do repositório; apenas funcionalidades do runtime (tools/destinos de delegação).

## Inventário

| ID | Categoria | Item | Evidência | Status |
|---|---|---|---|---|
| FM-SK-01 | skills | challenger-premortem | file:skills/challenger-premortem/SKILL.md | verificado |
| FM-SK-02 | skills | clarify-requirements | file:skills/clarify-requirements/SKILL.md | verificado |
| FM-SK-03 | skills | critica-construciva | file:skills/critica-construciva/SKILL.md | verificado |
| FM-SK-04 | skills | debugger-debate | file:skills/debugger-debate/SKILL.md | verificado |
| FM-SK-05 | skills | external-agent-consultation | file:skills/external-agent-consultation/SKILL.md | verificado |
| FM-SK-06 | skills | kimi-webbridge | file:skills/kimi-webbridge/SKILL.md | verificado |
| FM-SK-07 | skills | knowledge-graph-extractor | file:skills/knowledge-graph-extractor/SKILL.md | verificado |
| FM-SK-08 | skills | loop-spec | file:skills/loop-spec/SKILL.md | verificado |
| FM-SK-09 | skills | monitor-opencode | file:skills/monitor-opencode/SKILL.md | verificado |
| FM-SK-10 | skills | notas-revisao-tecnica | file:skills/notas-revisao-tecnica/SKILL.md | verificado |
| FM-SA-01 | subagentes | orchestrator-agent.md | file:orchestrator-agent.md | verificado |
| FM-SA-02 | subagentes | arbiter.md | file:arbiter.md | verificado |
| FM-SA-03 | subagentes | arch-analyst.md | file:arch-analyst.md | verificado |
| FM-SA-04 | subagentes | code-implementer.md | file:code-implementer.md | verificado |
| FM-SA-05 | subagentes | core-analyst.md | file:core-analyst.md | verificado |
| FM-SA-06 | subagentes | data-analyst.md | file:data-analyst.md | verificado |
| FM-SA-07 | subagentes | gerente-produto.md | file:gerente-produto.md | verificado |
| FM-SA-08 | subagentes | gerente-projeto.md | file:gerente-projeto.md | verificado |
| FM-SA-09 | subagentes | governance-analyst.md | file:governance-analyst.md | verificado |
| FM-SA-10 | subagentes | planner.md | file:planner.md | verificado |
| FM-SA-11 | subagentes | prompt-architect.md | file:prompt-architect.md | verificado |
| FM-SA-12 | subagentes | quality-analyst.md | file:quality-analyst.md | verificado |
| FM-SA-13 | subagentes | quality-gate-scaffold.md | file:quality-gate-scaffold.md | verificado |
| FM-SA-14 | subagentes | sdlc-systems-analyst.md | file:sdlc-systems-analyst.md | verificado |
| FM-SA-15 | subagentes | session-commit.md | file:session-commit.md | verificado |
| FM-SA-16 | subagentes | skill-library-manager.md | file:skill-library-manager.md | verificado |
| FM-SA-17 | subagentes | skillhub-invoker.md | file:skillhub-invoker.md | verificado |
| FM-SA-18 | subagentes | tech-lead.md | file:tech-lead.md | verificado |
| FM-SA-19 | subagentes | @explore (destino runtime) | file:orchestrator-agent.md | lacuna-runtime |
| FM-SA-20 | subagentes | @general (destino runtime) | file:orchestrator-agent.md | lacuna-runtime |
| FM-WF-01 | workflows | ci.yml | file:.github/workflows/ci.yml | verificado |
| FM-WF-02 | workflows | gate-metrics.yml | file:.github/workflows/gate-metrics.yml | verificado |
| FM-WF-03 | workflows | s3-cadence.yml | file:.github/workflows/s3-cadence.yml | verificado |
| FM-V-01 | validadores | lint_prompts.py | file:scripts/lint_prompts.py | verificado |
| FM-V-02 | validadores | validate-architecture-contract.py | file:scripts/validate-architecture-contract.py | verificado |
| FM-V-03 | validadores | validate-skills.py | file:scripts/validate-skills.py | verificado |
| FM-V-04 | validadores | validate-sot-manifest.py | file:scripts/validate-sot-manifest.py | verificado |
| FM-V-05 | validadores | validate-contract-schemas.py | file:scripts/validate-contract-schemas.py | verificado |
| FM-V-06 | validadores | validate-subagent-summary.py | file:scripts/validate-subagent-summary.py | verificado |
| FM-V-07 | validadores | validate-ext-registry.py | file:scripts/validate-ext-registry.py | verificado |
| FM-V-08 | validadores | append-ext-registry-v1.py | file:scripts/append-ext-registry-v1.py | verificado |
| FM-V-09 | validadores | validate-fsm-guards.py | file:scripts/validate-fsm-guards.py | verificado |
| FM-V-10 | validadores | validate-event-log.py | file:scripts/validate-event-log.py | verificado |
| FM-V-11 | validadores | append-event-log.py | file:scripts/append-event-log.py | verificado |
| FM-V-12 | validadores | emit-fsyn-event.py | file:scripts/emit-fsyn-event.py | verificado |
| FM-V-13 | validadores | validate-gates-matrix.py | file:scripts/validate-gates-matrix.py | verificado |
| FM-V-14 | validadores | validate-s3-corpus-report.py | file:scripts/validate-s3-corpus-report.py | verificado |
| FM-V-15 | validadores | gate-readiness.py | file:scripts/gate-readiness.py | verificado |
| FM-V-16 | validadores | debt-audit.py | file:scripts/debt-audit.py | verificado |
| FM-V-17 | validadores | functional-map-audit.py | file:scripts/functional-map-audit.py | verificado |
| FM-V-18 | validadores | implementation-audit.py | file:scripts/implementation-audit.py | verificado |
| FM-V-19 | validadores | kimi_webbridge_helper.py | file:scripts/kimi_webbridge_helper.py | verificado |
| FM-V-20 | validadores | validate-fsm-contract.py | file:scripts/validate-fsm-contract.py | verificado |
| FM-FSM-01 | fsm | F_IN | file:references/fsm-orchestrator.md | verificado |
| FM-FSM-02 | fsm | F_CTX | file:references/fsm-orchestrator.md | verificado |
| FM-FSM-03 | fsm | F_PLAN | file:references/fsm-orchestrator.md | verificado |
| FM-FSM-04 | fsm | F_ROUTE | file:references/fsm-orchestrator.md | verificado |
| FM-FSM-05 | fsm | F_EXEC | file:references/fsm-orchestrator.md | verificado |
| FM-FSM-06 | fsm | F_VAL | file:references/fsm-orchestrator.md | verificado |
| FM-FSM-07 | fsm | F_SYN | file:references/fsm-orchestrator.md | verificado |
| FM-GRD-01 | fsm | G-H1 | file:references/fsm-orchestrator.md | verificado |
| FM-GRD-02 | fsm | G-H2 | file:references/fsm-orchestrator.md | verificado |
| FM-GRD-03 | fsm | G-H3 | file:references/fsm-orchestrator.md | verificado |
| FM-GRD-04 | fsm | G-H4 | file:references/fsm-orchestrator.md | verificado |
| FM-GRD-05 | fsm | G-H5 | file:references/fsm-orchestrator.md | verificado |
| FM-GRD-06 | fsm | G-H6 | file:references/fsm-orchestrator.md | verificado |
| FM-GRD-07 | fsm | G-H7 | file:references/fsm-orchestrator.md | verificado |
| FM-GRD-08 | fsm | G-H8 | file:references/fsm-orchestrator.md | verificado |
| FM-GRD-09 | fsm | G-H9 | file:references/fsm-orchestrator.md | verificado |
| FM-GRD-10 | fsm | G-H10 | file:references/fsm-orchestrator.md | verificado |
| FM-CMD-01 | comandos | help | cmd:make help | verificado |
| FM-CMD-02 | comandos | lint | cmd:make lint | verificado |
| FM-CMD-03 | comandos | shellcheck | cmd:make shellcheck | verificado |
| FM-CMD-04 | comandos | secrets | cmd:make secrets | verificado |
| FM-CMD-05 | comandos | validate | cmd:make validate | verificado |
| FM-CMD-06 | comandos | validate-contracts | cmd:make validate-contracts | verificado |
| FM-CMD-07 | comandos | validate-gates | cmd:make validate-gates | verificado |
| FM-CMD-08 | comandos | validate-s3-report | cmd:make validate-s3-report | verificado |
| FM-CMD-09 | comandos | validate-fsm-guards | cmd:make validate-fsm-guards | verificado |
| FM-CMD-10 | comandos | validate-event-log | cmd:make validate-event-log | verificado |
| FM-CMD-11 | comandos | validate-ext-registry | cmd:make validate-ext-registry | verificado |
| FM-CMD-12 | comandos | event-append-dry-run | cmd:make event-append-dry-run | verificado |
| FM-CMD-13 | comandos | s3-baseline | cmd:make s3-baseline | verificado |
| FM-CMD-14 | comandos | update | cmd:make update | verificado |
| FM-CMD-15 | comandos | audit | cmd:make audit | verificado |
| FM-CMD-16 | comandos | precommit | cmd:make precommit | verificado |
| FM-CMD-17 | comandos | deterministic | cmd:make deterministic | verificado |
| FM-CMD-18 | comandos | validate-fsm-contract | cmd:make validate-fsm-contract | verificado |
| FM-CMD-19 | comandos | validate-deterministic | cmd:make validate-deterministic | verificado |
| FM-INS-01 | comandos | install.sh (--force, --install-template) | file:install/install.sh | verificado |
| FM-INS-02 | comandos | uninstall.sh | file:install/uninstall.sh | verificado |
| FM-INS-03 | comandos | smoke-install-portability.sh | file:install/smoke-install-portability.sh | verificado |
| FM-INS-04 | comandos | githooks/pre-commit | file:scripts/githooks/pre-commit | verificado |
| FM-INS-05 | comandos | ralph-loop/setup-ralph-loop.sh | file:scripts/ralph-loop/setup-ralph-loop.sh | verificado |
| FM-INS-06 | comandos | ralph-loop/stop-hook.sh | file:scripts/ralph-loop/stop-hook.sh | verificado |
| FM-T-01 | tools | question | file:orchestrator-agent.md | lacuna-runtime |
| FM-T-02 | tools | browse | file:orchestrator-agent.md | lacuna-runtime |
| FM-T-03 | tools | glob | file:references/evidencia-tipificada.md | lacuna-runtime |
| FM-T-04 | tools | read | file:AGENTS.md | lacuna-runtime |
| FM-T-05 | tools | write | file:AGENTS.md | lacuna-runtime |
| FM-T-06 | tools | edit | file:AGENTS.md | lacuna-runtime |
| FM-T-07 | tools | grep | file:AGENTS.md | lacuna-runtime |
| FM-T-08 | tools | bash | file:scripts/README.md | lacuna-runtime |
| FM-T-09 | tools | task (delegação) | file:orchestrator-agent.md | lacuna-runtime |
| FM-T-10 | tools | skill | file:orchestrator-agent.md | lacuna-runtime |
| FM-GT-01 | gates | lint prompts (P0) | cmd:make lint | verificado |
| FM-GT-02 | gates | shellcheck A-009 (P0) | cmd:make shellcheck | verificado |
| FM-GT-03 | gates | validate-sot-manifest (P0) | cmd:make validate | verificado |
| FM-GT-04 | gates | secret-scan gitleaks (P0) | cmd:make secrets | verificado |
| FM-GT-05 | gates | pytest (P0 no CI) | file:docs/ARCHITECTURE.md | verificado |
| FM-GT-06 | gates | validate-architecture-contract R12 (P0) | file:docs/ARCHITECTURE.md | verificado |
| FM-GT-07 | gates | validate-skills R13 (P0) | file:docs/ARCHITECTURE.md | verificado |
| FM-GT-08 | gates | contract-schemas (report-only) | cmd:make validate-contracts | verificado |
| FM-GT-09 | gates | subagent-summary (report-only) | file:docs/ARCHITECTURE.md | verificado |
| FM-GT-10 | gates | gates-matrix anti-drift (report-only) | cmd:make validate-gates | verificado |
| FM-GT-11 | gates | S3 corpus report (report-only) | cmd:make validate-s3-report | verificado |
| FM-GT-12 | gates | validate-fsm-guards (report-only) | cmd:make validate-fsm-guards | verificado |
| FM-GT-13 | gates | validate-event-log (report-only) | cmd:make validate-event-log | verificado |
| FM-GT-14 | gates | validate-ext-registry (report-only) | cmd:make validate-ext-registry | verificado |
| FM-GT-15 | gates | append-event-log dry-run (report-only) | cmd:make event-append-dry-run | verificado |
| FM-GT-16 | gates | gate readiness (report-only) | file:scripts/gate-readiness.py | verificado |
| FM-GT-17 | gates | branch protection (2 required checks) | file:docs/PUBLISHING_CLASS_C.md | verificado |
