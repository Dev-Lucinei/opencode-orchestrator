.PHONY: help lint shellcheck secrets validate update audit precommit validate-contracts validate-gates validate-external-gates validate-harness validate-s3-report s3-baseline validate-fsm-guards validate-event-log validate-ext-registry event-append-dry-run validate-routing-catalog validate-routing-catalog-strict validate-routing-event state-snapshot docs-status docs-check status-show status-open status status-check test sot-check sot-update reports validate-project-tasks tasks-check tasks-archive check deterministic validate-fsm-contract validate-deterministic

PYTHON ?= python3
LINT_SCRIPT := scripts/lint_prompts.py
VALIDATE_SOT_SCRIPT := scripts/validate-sot-manifest.py
VALIDATE_PROJECT_TASKS_SCRIPT := scripts/validate-project-tasks.py
ARCHIVE_PROJECT_TASKS_SCRIPT := scripts/archive-project-tasks.py
SOT_MANIFEST := references/sot-manifest.json
SHELLCHECK_PATHS := install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh

##@ Consulta/Status
help: ## Mostrar menu de ajuda por categorias — exibe alvos e descrições [consulta]
	@echo "Makefile - opencode-orchestrator (menu por categorias)"
	@echo ""
	@echo "Legenda: bloqueante | report-only | best-effort | efêmero"
	@awk 'BEGIN {FS = ":.*## "} /^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) } /^[a-zA-Z0-9_.-]+:.*## / { printf "  \033[36m%-28s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)
	@echo ""
	@echo "Exemplos:"
	@echo "  make lint"
	@echo "  make status-show"
	@echo "  make audit"

status-show: docs-status ## Mostrar status operacional efêmero — imprime caminho e contagens [consulta|efêmero]
	@$(PYTHON) -c "import json; p='/tmp/opencode/operational-snapshot.json'; d=json.load(open(p,encoding='utf-8')); t=d.get('tasks') or {}; s=t.get('summary') or {}; h=d.get('health') or {}; print('[STATUS] /tmp/opencode/STATUS-OPERACIONAL.md'); print('[HEALTH] ok=' + str(h.get('ok')) + ' summary=' + str(h.get('summary')) + ' (saúde operacional; geração sem drift != saúde)'); print('[TASKS] status=' + str(t.get('status')) + ' total=' + str(s.get('total',0)) + ' pendente=' + str(s.get('pendente',0)) + ' em_andamento=' + str(s.get('em_andamento',0)) + ' concluido=' + str(s.get('concluido',0)) + ' bloqueado=' + str(s.get('bloqueado',0)))"

status-open: status-show ## Alias legado de status-show — use status-show (canônico) [consulta|efêmero]

##@ Qualidade/Gates
lint: ## Rodar lint de prompts — valida prompts/estrutura do repo [bloqueante]
	$(PYTHON) $(LINT_SCRIPT) --root . --verbose --portable --sot-manifest $(SOT_MANIFEST)

test: ## Rodar testes automatizados — executa pytest do projeto [bloqueante]
	$(PYTHON) -m pytest -q

check: ## Rodar checagem rápida local — executa lint, sot-check e test (sequencial) [bloqueante]
	@$(MAKE) --no-print-directory lint
	@$(MAKE) --no-print-directory sot-check
	@$(MAKE) --no-print-directory test

precommit: ## Rodar gates locais de pre-commit — espelha scripts/githooks/pre-commit [bloqueante]
	@bash scripts/githooks/pre-commit

audit: ## Rodar auditoria local — bloqueantes + best-effort + subset report-only [bloqueante+best-effort+report-only]
	@echo "==> lint"
	@$(MAKE) --no-print-directory lint
	@echo ""
	@echo "==> sot-check"
	@$(MAKE) --no-print-directory sot-check
	@echo ""
	@echo "==> shellcheck (best effort)"
	@$(MAKE) --no-print-directory shellcheck
	@echo ""
	@echo "==> secrets (best effort)"
	@$(MAKE) --no-print-directory secrets
	@echo ""
	@echo "==> validate-contracts (report-only, best effort; nao bloqueia audit)"
	@$(MAKE) --no-print-directory validate-contracts || echo "[AVISO] validate-contracts falhou (report-only; não bloqueia audit)"
	@echo ""
	@echo "==> validate-gates (report-only, best effort; nao bloqueia audit)"
	@$(MAKE) --no-print-directory validate-gates || echo "[AVISO] validate-gates falhou (report-only; não bloqueia audit)"
	@echo ""
	@echo "==> validate-s3-report (report-only, best effort; nao bloqueia audit)"
	@$(MAKE) --no-print-directory validate-s3-report || echo "[AVISO] validate-s3-report falhou (report-only; não bloqueia audit)"
	@echo ""
	@echo "==> validate-fsm-guards (report-only, best effort; nao bloqueia audit)"
	@$(MAKE) --no-print-directory validate-fsm-guards || echo "[AVISO] validate-fsm-guards falhou (report-only; não bloqueia audit)"
	@echo ""
	@echo "==> validate-event-log (report-only, best effort; nao bloqueia audit)"
	@$(MAKE) --no-print-directory validate-event-log || echo "[AVISO] validate-event-log falhou (report-only; não bloqueia audit)"
	@echo ""
	@echo "==> validate-ext-registry (report-only, best effort; nao bloqueia audit)"
	@$(MAKE) --no-print-directory validate-ext-registry || echo "[AVISO] validate-ext-registry falhou (report-only; não bloqueia audit)"
	@echo ""
	@echo "==> event-append-dry-run (report-only, best effort; nao bloqueia audit)"
	@$(MAKE) --no-print-directory event-append-dry-run || echo "[AVISO] event-append-dry-run falhou (report-only; não bloqueia audit)"
	@echo ""
	@echo "==> deterministic (report-only, best effort; nao bloqueia audit)"
	@$(MAKE) --no-print-directory deterministic || echo "[AVISO] deterministic falhou (report-only; não bloqueia audit)"
	@echo ""
	@echo "==> validate-deterministic (report-only, best effort; nao bloqueia audit)"
	@$(MAKE) --no-print-directory validate-deterministic || echo "[AVISO] validate-deterministic falhou (report-only; não bloqueia audit)"
	@echo ""
	@echo "[OK] audit concluido (ver avisos acima se alguma ferramenta faltou)."

##@ Segurança
shellcheck: ## Rodar shellcheck — analisa scripts shell no escopo canônico [best-effort]
	@command -v shellcheck >/dev/null 2>&1 || { echo "[AVISO] shellcheck nao encontrado; pule este passo ou instale shellcheck."; exit 0; }; \
	shellcheck -x $(SHELLCHECK_PATHS)

secrets: ## Rodar scan de segredos — executa gitleaks detect se instalado [best-effort]
	@command -v gitleaks >/dev/null 2>&1 || { echo "[AVISO] gitleaks nao encontrado; pule este passo ou instale gitleaks."; exit 0; }; \
	gitleaks detect --source . --redact --exit-code 1

security: ## Rodar checks de segurança — agregador de primitivos best-effort (shellcheck+secrets) [best-effort]
	@$(MAKE) --no-print-directory shellcheck
	@$(MAKE) --no-print-directory secrets

##@ Contratos/SoT
validate: ## Validar manifesto SoT — confere hashes/datas do SoT [bloqueante]
	$(PYTHON) $(VALIDATE_SOT_SCRIPT) --manifest $(SOT_MANIFEST)

sot-check: ## Validar SoT — alias canônico de validate [bloqueante]
	@$(MAKE) --no-print-directory validate

update: ## Atualizar manifesto SoT — recalcula hashes/datas do manifest [manutenção]
	$(PYTHON) $(VALIDATE_SOT_SCRIPT) --manifest $(SOT_MANIFEST) --update

sot-update: ## Atualizar SoT — alias canônico de update [manutenção]
	@$(MAKE) --no-print-directory update

##@ Validações report-only
validate-contracts: ## Validar contratos DP-4/A-013 — executa pytest dos validadores [report-only]
	$(PYTHON) -m pytest -q tests/test_validate_contract_schemas.py tests/test_validate_subagent_summary.py

validate-gates: ## Validar matriz de gates — detecta drift §5.3 vs automações [report-only]
	$(PYTHON) scripts/validate-gates-matrix.py --root . --verbose

validate-external-gates: ## Validar gates de envio externo (RC-A..D) — py_compile + pytest do enforcer [bloqueante]
	$(PYTHON) -m py_compile scripts/enforce-external-send-gates.py
	$(PYTHON) -m pytest -q tests/test_enforce_external_send_gates.py

validate-harness: ## Validar harness B mínima (FSM+hash-chain+gates) — py_compile + pytest harness+enforcer [bloqueante]
	$(PYTHON) -m py_compile scripts/external_send_harness.py scripts/enforce-external-send-gates.py
	$(PYTHON) -m pytest -q tests/test_external_send_harness.py tests/test_enforce_external_send_gates.py

validate-s3-report: ## Gerar relatório S3 — mede corpus/payload real [report-only]
	$(PYTHON) scripts/validate-s3-corpus-report.py --json

s3-baseline: ## Gerar baseline S3 — imprime relatório humano+JSON para re-baseline manual [report-only]
	@echo "==> S3 baseline (humano)"
	$(PYTHON) scripts/validate-s3-corpus-report.py
	@echo ""
	@echo "==> S3 baseline (JSON)"
	$(PYTHON) scripts/validate-s3-corpus-report.py --json
	@echo ""
	@echo "[INFO] Re-baseline é manual: compare com o campo 'baseline' do manifest e atualize via PR."

validate-fsm-guards: ## Validar guardas FSM — checa fixture válida de guardas/contadores [report-only]
	$(PYTHON) scripts/validate-fsm-guards.py --input tests/fixtures/fsm-guards/valid.json

validate-event-log: ## Validar Event Log — checa fixture válida JSONL [report-only]
	$(PYTHON) scripts/validate-event-log.py --input tests/fixtures/event-log/valid.jsonl

validate-ext-registry: ## Validar EXT registry — checa fixture válida JSONL [report-only]
	$(PYTHON) scripts/validate-ext-registry.py --input tests/fixtures/ext-registry/valid.jsonl

validate-routing-catalog: ## Validar catálogo de roteamento — checa amostra proposta [report-only]
	$(PYTHON) scripts/validate-routing-catalog.py --input docs/routing-catalog-sample.proposta.json --json

validate-routing-catalog-strict: ## Validar catálogo de roteamento strict — calibração local com exit em issues [report-only]
	$(PYTHON) scripts/validate-routing-catalog.py --input docs/routing-catalog-sample.proposta.json --strict-exit --json

deterministic: ## Roda testes do executor determinístico FSM (report-only; não bloqueia audit/CI)
	$(PYTHON) scripts/deterministic/run_tests.py

validate-fsm-contract: ## Valida contrato FSM vs schema+SoT (S3 anti-drift, report-only)
	$(PYTHON) scripts/validate-fsm-contract.py --contract contracts/fsm.v1.json --schema schemas/fsm.v1.schema.json --fsm-sot references/fsm-orchestrator.md --budget-sot references/orcamento-contexto-adaptativo.md

validate-deterministic: ## Valida contrato FSM + smoke do CLI do executor (report-only; não bloqueia audit/CI)
	$(PYTHON) scripts/validate-fsm-contract.py --contract contracts/fsm.v1.json --schema schemas/fsm.v1.schema.json --fsm-sot references/fsm-orchestrator.md --budget-sot references/orcamento-contexto-adaptativo.md
	$(PYTHON) scripts/deterministic/fsm_cli.py --event classify --state F_IN --ctx '{"evidence_status": "current"}'

validate-routing-event: ## Validar evento de roteamento — checa payload de amostra [report-only]
	@echo '{"schema_version":"routing-event.v1","ts":"2026-12-08T00:00:00Z","etapa_fsm":"F_ROUTE","capability_id":"sample","decisao":"usou","gatilho_avaliado":"amostra","motivo":"smoke report-only","evidencia_ref":"[LACUNA]"}' | $(PYTHON) scripts/validate-routing-event.py --input - --json

event-append-dry-run: ## Simular append de evento — executa dry-run sem escrever log real [report-only|efêmero]
	$(PYTHON) scripts/append-event-log.py --event tests/fixtures/event-log/append-event.json --log /tmp/opencode/event-log-dryrun.jsonl --dry-run

reports: ## Rodar relatórios report-only — agrega validações não bloqueantes; não inclui lint/test/sot-check (use check/audit) [report-only|best-effort]
	@$(MAKE) --no-print-directory validate-contracts || echo "[AVISO] validate-contracts falhou (report-only)"
	@$(MAKE) --no-print-directory validate-gates || echo "[AVISO] validate-gates falhou (report-only)"
	@$(MAKE) --no-print-directory validate-s3-report || echo "[AVISO] validate-s3-report falhou (report-only)"
	@$(MAKE) --no-print-directory validate-fsm-guards || echo "[AVISO] validate-fsm-guards falhou (report-only)"
	@$(MAKE) --no-print-directory validate-event-log || echo "[AVISO] validate-event-log falhou (report-only)"
	@$(MAKE) --no-print-directory validate-ext-registry || echo "[AVISO] validate-ext-registry falhou (report-only)"
	@$(MAKE) --no-print-directory event-append-dry-run || echo "[AVISO] event-append-dry-run falhou (report-only)"
	@$(MAKE) --no-print-directory validate-routing-catalog || echo "[AVISO] validate-routing-catalog falhou (report-only)"
	@$(MAKE) --no-print-directory validate-routing-event || echo "[AVISO] validate-routing-event falhou (report-only)"
	@$(MAKE) --no-print-directory tasks-check || echo "[AVISO] tasks-check falhou (report-only)"
	@echo "[OK] reports concluido (report-only; ver avisos acima)."



##@ Tarefas
tasks-check: ## Validar project-tasks.json (canônico) — checa contrato mínimo report-only [report-only]
	$(PYTHON) $(VALIDATE_PROJECT_TASKS_SCRIPT) --input docs/status/project-tasks.json --json

validate-project-tasks: tasks-check ## Alias legado de tasks-check (canônico) — valida project-tasks.json [report-only]

tasks-archive: ## Arquivar tasks concluídas excedentes (dry-run; TASKS_ARCHIVE_APPLY=1 para aplicar) — use --apply via TASKS_ARCHIVE_APPLY=1 [report-only|efêmero]
	$(PYTHON) $(ARCHIVE_PROJECT_TASKS_SCRIPT) --input docs/status/project-tasks.json $(if $(filter 1,$(TASKS_ARCHIVE_APPLY)),--apply,) --json

##@ Operação/Estado
state-snapshot: ## Gerar snapshot operacional (primitivo) — produz JSON efêmero em /tmp [report-only|efêmero]
	@mkdir -p /tmp/opencode
	$(PYTHON) scripts/generate-operational-snapshot.py --output /tmp/opencode/operational-snapshot.json

status: docs-status ## Gerar status operacional (canônico; alias legado: docs-status) — gera snapshot+status em /tmp [report-only|efêmero]

docs-status: state-snapshot ## Alias legado de status (canônico) — gera status operacional [report-only|efêmero]
	$(PYTHON) scripts/render-operational-status.py --input /tmp/opencode/operational-snapshot.json --output /tmp/opencode/STATUS-OPERACIONAL.md

status-check: docs-check ## Verificar determinismo de status (canônico; alias legado: docs-check) — snapshot+status sem drift [report-only|efêmero]

docs-check: ## Alias legado de status-check (canônico) — verifica determinismo snapshot+status em /tmp [report-only|efêmero]
	@mkdir -p /tmp/opencode
	$(PYTHON) scripts/generate-operational-snapshot.py --output /tmp/opencode/operational-snapshot.json
	$(PYTHON) scripts/generate-operational-snapshot.py --output /tmp/opencode/operational-snapshot.json --check
	$(PYTHON) scripts/render-operational-status.py --input /tmp/opencode/operational-snapshot.json --output /tmp/opencode/STATUS-OPERACIONAL.md
	$(PYTHON) scripts/render-operational-status.py --input /tmp/opencode/operational-snapshot.json --output /tmp/opencode/STATUS-OPERACIONAL.md --check
