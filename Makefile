.PHONY: help lint shellcheck secrets validate update audit precommit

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
	$(PYTHON) $(LINT_SCRIPT) --root . --verbose

shellcheck: ## Roda shellcheck em install/*.sh e scripts/githooks/* (se instalado)
	@command -v shellcheck >/dev/null 2>&1 || { echo "[AVISO] shellcheck nao encontrado; pule este passo ou instale shellcheck."; exit 0; }; \
	shellcheck -x $(SHELLCHECK_PATHS)

secrets: ## Roda gitleaks detect (se instalado)
	@command -v gitleaks >/dev/null 2>&1 || { echo "[AVISO] gitleaks nao encontrado; pule este passo ou instale gitleaks."; exit 0; }; \
	gitleaks detect --source . --redact --exit-code 1

validate: ## Valida o manifesto SoT
	$(PYTHON) $(VALIDATE_SOT_SCRIPT) --manifest $(SOT_MANIFEST)

update: ## Atualiza hashes/datas do manifesto SoT
	$(PYTHON) $(VALIDATE_SOT_SCRIPT) --manifest $(SOT_MANIFEST) --update

audit: ## Roda auditorias disponiveis (lint + validate + shellcheck/secrets se presentes)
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
	@echo "[OK] audit concluido (ver avisos acima se alguma ferramenta faltou)."

precommit: ## Checagens estilo pre-commit (best effort)
	@echo "==> shellcheck"
	@$(MAKE) --no-print-directory shellcheck
	@echo ""
	@echo "==> secrets (staged, se disponivel)"
	@command -v gitleaks >/dev/null 2>&1 && gitleaks protect --staged --redact || echo "[AVISO] gitleaks nao encontrado ou nao aplicavel; ignorando."
	@echo ""
	@echo "==> lint"
	@$(MAKE) --no-print-directory lint
	@echo ""
	@echo "[OK] precommit (best effort) concluido."
