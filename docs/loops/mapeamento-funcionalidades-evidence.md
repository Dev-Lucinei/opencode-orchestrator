# Evidência do loop `mapeamento-funcionalidades`

Uma entrada por volta. Check externo: `python3 scripts/functional-map-audit.py --json`.
Fonte da verdade do `LoopGate v1`: `docs/loops/.state/mapeamento-funcionalidades.state.json`.

## Volta 1 (bootstrap)

- **cmd:** `python3 -m pytest -q tests/test_functional_map_audit.py` → `6 passed`
- **cmd:** `python3 scripts/functional-map-audit.py --json` → `exit 2`
- **open_gaps:** `check_ausente` → `81` (nao_mapeados=81)
- **arquivos tocados:** `scripts/functional-map-audit.py`, `tests/test_functional_map_audit.py`, `docs/FUNCTIONAL_MAP.md`
- **decisão:** manter (baseline registrado; audit congelado após esta execução)

## Volta 2 (skills, subagentes, workflows)

- **cmd:** `python3 scripts/functional-map-audit.py --json` → `exit 2`
- **open_gaps:** `81` → `50` (nao_mapeados=50)
- **entradas:** `0` → `33` (10 skills, 20 subagentes [18 prompts + 2 destinos runtime], 3 workflows)
- **arquivos tocados:** `docs/FUNCTIONAL_MAP.md`, `docs/loops/.state/mapeamento-funcionalidades.state.json`
- **decisão:** manter (redução de 31 gaps)

## Volta 3 (validadores)

- **cmd:** `python3 scripts/functional-map-audit.py --json` → `exit 2`
- **open_gaps:** `50` → `33` (nao_mapeados=33)
- **entradas:** `33` → `50` (17 validadores/ferramentas Python)
- **arquivos tocados:** `docs/FUNCTIONAL_MAP.md`, `docs/loops/.state/mapeamento-funcionalidades.state.json`
- **decisão:** manter (redução de 17 gaps)

## Volta 4 (FSM)

- **cmd:** `python3 scripts/functional-map-audit.py --json` → `exit 2`
- **open_gaps:** `33` → `16` (nao_mapeados=16)
- **entradas:** `50` → `67` (7 estados F_IN..F_SYN + 10 guardas G-H1..G-H10)
- **arquivos tocados:** `docs/FUNCTIONAL_MAP.md`, `docs/loops/.state/mapeamento-funcionalidades.state.json`
- **decisão:** manter (redução de 17 gaps)

## Volta 5 (comandos + complementos)

- **cmd:** `python3 scripts/functional-map-audit.py --json` → `exit 0`
- **open_gaps:** `16` → `0` (nao_mapeados=0, nao_verificados=0, evidencias_invalidas=0)
- **entradas:** `67` → `116` (16 targets do Makefile, 6 scripts de instalação/hooks, 10 tools runtime, 17 gates)
- **validação local:** `lint_prompts.py` exit 0 (18 prompts, 0 erros); `validate-skills.py` exit 0; `validate-architecture-contract.py` exit 0; `validate-sot-manifest.py` exit 0 (12 SoTs); `pytest -q` 214 passed
- **arquivos tocados:** `docs/FUNCTIONAL_MAP.md`, `docs/loops/.state/mapeamento-funcionalidades.state.json`
- **decisão:** manter; estado terminal `sucesso` com `LoopGate v1: OK (G1–G4)` no state

## Resultado

- **voltas usadas:** 5 de 8 (`teto_voltas`)
- **open_gaps:** 81 → 0
- **métrica de saúde:** `gaps_fechados / voltas = 81 / 5 = 16,2`
- **estado terminal:** `sucesso`
- **riscos:** 12 itens `lacuna-runtime` (tools/destinos) dependem do runtime OpenCode; o audit não valida comportamento em execução, apenas a evidência documental e o inventário do repo.

## Volta 6 (reconciliação pós-fechamento, 2026-12-07)

- **gatilho:** `python3 scripts/functional-map-audit.py --json` retornou `exit 2`, `open_gaps=1`, `missing_canonical=["validadores:kimi_webbridge_helper.py"]` (drift pós-baseline).
- **causa confirmada (H1):** `scripts/kimi_webbridge_helper.py` adicionado no commit `832f0c3` (2026-12-07) após baseline 2026-12-05; ausente no mapa.
- **mudança:** adicionada entrada `FM-V-19 | validadores | kimi_webbridge_helper.py | file:scripts/kimi_webbridge_helper.py | verificado` em `docs/FUNCTIONAL_MAP.md`.
- **cmd:** `python3 scripts/functional-map-audit.py --json` → `exit 0`, `open_gaps=0`, `entries=117`, `canonical_items=83`.
- **decisão:** manter reconciliação; rastreabilidade registrada (sem mascarar drift).

## Volta 7 (revisão independente, 2026-12-07)

- **gatilho:** solicitação do mantenedor para revisão independente do FM-V-19.
- **revisor:** `quality-analyst` (subagente, read-only).
- **veredito:** **confirmado** — FM-V-19 coerente entre FUNCTIONAL_MAP, IMPLEMENTATION_MAP, states e evidence; sem mudança de `open_gaps`.
- **checks observados:** `py_compile` do helper OK; `pytest --collect-only tests/test_kimi_webbridge_helper.py -q` => `42 tests collected`.
