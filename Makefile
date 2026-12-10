.PHONY: help lint shellcheck secrets validate update audit precommit validate-contracts validate-gates validate-s3-report s3-baseline validate-fsm-guards validate-event-log validate-ext-registry event-append-dry-run validate-routing-catalog validate-routing-catalog-strict validate-routing-event

PYTHON ?= python3
LINT_SCRIPT := scripts/lint_prompts.py
VALIDATE_SOT_SCRIPT := scripts/validate-sot-manifest.py
SOT_MANIFEST := references/sot-manifest.json
SHELLCHECK_PATHS := install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh

help: ## Exibe este menu de ajuda
	@echo "Makefile - opencode-orchestrator (auditoria/lint/validacao)"
	@echo ""
	@echo "Targets:"
	@grep -E '^[a-zA-Z0-9_.-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "Exemplos:"
	@echo "  make lint"
	@echo "  make audit"
	@echo "  make update"

lint: ## Roda o linter de prompts (verbose)
	$(PYTHON) $(LINT_SCRIPT) --root . --verbose --portable --sot-manifest $(SOT_MANIFEST)

shellcheck: ## Roda shellcheck no escopo canônico (install/githooks/ralph-loop; se instalado)
	@command -v shellcheck >/dev/null 2>&1 || { echo "[AVISO] shellcheck nao encontrado; pule este passo ou instale shellcheck."; exit 0; }; \
	shellcheck -x $(SHELLCHECK_PATHS)

secrets: ## Roda gitleaks detect (se instalado)
	@command -v gitleaks >/dev/null 2>&1 || { echo "[AVISO] gitleaks nao encontrado; pule este passo ou instale gitleaks."; exit 0; }; \
	gitleaks detect --source . --redact --exit-code 1

validate: ## Valida o manifesto SoT
	$(PYTHON) $(VALIDATE_SOT_SCRIPT) --manifest $(SOT_MANIFEST)

validate-contracts: ## Valida contratos DP-4/A-013 (report-only; sinal estável: pytest dos validadores)
	$(PYTHON) -m pytest -q tests/test_validate_contract_schemas.py tests/test_validate_subagent_summary.py

validate-gates: ## Anti-drift da matriz §5.3 vs Makefile/CI/pre-commit (report-only, não bloqueante)
	$(PYTHON) scripts/validate-gates-matrix.py --root . --verbose

validate-s3-report: ## Relatório observável S3 corpus/payload real (report-only, não bloqueante)
	$(PYTHON) scripts/validate-s3-corpus-report.py --json

validate-fsm-guards: ## Valida guardas/contadores FSM contra fixture válida (report-only)
	$(PYTHON) scripts/validate-fsm-guards.py --input tests/fixtures/fsm-guards/valid.json

validate-event-log: ## Valida Event Log Geral contra fixture válida (report-only)
	$(PYTHON) scripts/validate-event-log.py --input tests/fixtures/event-log/valid.jsonl

validate-ext-registry: ## Valida EXT registry contra fixture válida (report-only)
	$(PYTHON) scripts/validate-ext-registry.py --input tests/fixtures/ext-registry/valid.jsonl

validate-routing-catalog: ## Valida amostra de catálogo de roteamento (PROPOSTA L2, report-only, não bloqueante)
	$(PYTHON) scripts/validate-routing-catalog.py --input docs/routing-catalog-sample.proposta.json --json

validate-routing-catalog-strict: ## Valida amostra de catálogo de roteamento em modo strict-exit (exit 1 em issues; calibração local, não gate)
	$(PYTHON) scripts/validate-routing-catalog.py --input docs/routing-catalog-sample.proposta.json --strict-exit --json

validate-routing-event: ## Valida eventos de roteamento (PROPOSTA L5, report-only, não bloqueante; stdin por padrão)
	@echo '{"schema_version":"routing-event.v1","ts":"2026-12-08T00:00:00Z","etapa_fsm":"F_ROUTE","capability_id":"sample","decisao":"usou","gatilho_avaliado":"amostra","motivo":"smoke report-only","evidencia_ref":"[LACUNA]"}' | $(PYTHON) scripts/validate-routing-event.py --input - --json

event-append-dry-run: ## Append de evento em dry-run (não escreve log real; report-only)
	$(PYTHON) scripts/append-event-log.py --event tests/fixtures/event-log/append-event.json --log /tmp/opencode/event-log-dryrun.jsonl --dry-run

s3-baseline: ## Imprime relatório S3 humano + JSON para re-baseline manual (não escreve no manifest)
	@echo "==> S3 baseline (humano)"
	$(PYTHON) scripts/validate-s3-corpus-report.py
	@echo ""
	@echo "==> S3 baseline (JSON)"
	$(PYTHON) scripts/validate-s3-corpus-report.py --json
	@echo ""
	@echo "[INFO] Re-baseline é manual: compare com o campo 'baseline' do manifest e atualize via PR."

update: ## Atualiza hashes/datas do manifesto SoT
	$(PYTHON) $(VALIDATE_SOT_SCRIPT) --manifest $(SOT_MANIFEST) --update

audit: ## Roda auditorias disponiveis (lint + validate + shellcheck/secrets se presentes; contract-validators report-only)
	@echo "==> lint"
	@$(MAKE) --no-print-directory lint
	@echo ""
	@echo "==> validate"
	@$(MAKE) --no-print-directory validate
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
	@echo "[OK] audit concluido (ver avisos acima se alguma ferramenta faltou)."

precommit: ## Roda gates P0 estilo pre-commit (paridade com scripts/githooks/pre-commit; PRECOMMIT_FULL=1 inclui pytest)
	@bash scripts/githooks/pre-commit
