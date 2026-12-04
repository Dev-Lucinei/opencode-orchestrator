# validate-fsm-guards.py (S4 - FSM executável mínima)

Camada executável mínima, determinística e **subordinada ao SoT textual** para guardas/contadores críticos da FSM.

## SoTs (fonte de verdade)

- `references/fsm-orchestrator.md` (§1.1, §3, §3.1, §3.2, §4.3, §4.4)
- `references/contrato-resumo-subagentes.md` (R11, A-015)
- `references/orcamento-contexto-adaptativo.md` (§3.1, elegibilidade fast-path)

Em caso de divergência, prevalece o SoT textual; registrar `[LACUNA]` e não promover como engine/runtime completo.

## Escopo

- Avaliador/validador de decisões FSM com entrada estruturada (JSON).
- Não é engine runtime completa, não é dupla fonte de verdade, não promove gate a bloqueante.
- Stdlib-only.

## Cobertura mínima (S4)

- `R11`: resumo ausente/inválido -> redelegar 1x; persistindo -> escalar.
- `D4`: contadores `retry_flaky_ambiente`, `falha_logica_correcao`, `psio_ativacao`, `skill_ativacao`, `redelegacao_resumo_invalido`, `reconciliacao_gestores`.
- `G-H3`: evidência missing/stale/conflicting bloqueia `done`.
- `G-H4`: conflito material => `reconciling`, sem escolha silenciosa.
- `G-H10`: Classe C para antes de ação irreversível sem gate.
- `FAST_PATH`: fast-path inválido quando pré-condição obrigatória falha.
- `A-015`: evidência `externa_nao_validada` não sustenta `status=done` sem confirmação/validação local.

## Uso

```bash
python3 scripts/validate-fsm-guards.py --input caso.json
python3 scripts/validate-fsm-guards.py --input - < caso.json
```

Saída: JSON determinístico `{ok, guard, decision, findings, sot_ref, ...}`. Exit `0` ok, `1` inválido/bloqueado, `2` erro de entrada/uso.
