# Changelog

Política simples (mínima): registrar mudanças versionadas relevantes por data/onda. Categorias sugeridas: Added, Changed, Fixed, Security. Gate de commit: incluir entrada no CHANGELOG ou registrar waiver explícito do mantenedor quando a política aplicável exigir.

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
