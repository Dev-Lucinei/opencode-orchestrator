# Changelog

Política simples (mínima): registrar mudanças versionadas relevantes por data/onda. Categorias sugeridas: Added, Changed, Fixed, Security. Gate de commit: incluir entrada no CHANGELOG ou registrar waiver explícito do mantenedor quando a política aplicável exigir.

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
