# Backlog W5-min — Pacote mínimo anti-drift (GAP-03 + fatia GAP-05)

**Status:** proposta versionada (sem aprovação humana inferida)  
**Origem:** consolidação tech-lead+planner (`ses_dc14012a3ffe62Cv4yaddxa2ms`, `ses_dc14012a0ffeVV3ppflgBCwins`) + crítica construtiva (`ses_dc1398c92ffervlPpOrgFBYMCL`)  
**HEAD de referência:** `d99c688` (2026-12-03)

## Objetivo
Fechar um ciclo pequeno e verificável: **fonte canônica de gates P0 -> execução alinhada (Makefile/pre-commit/CI) -> docs atualizadas -> política clara para validadores de contrato existentes**.

## Escopo IN (W5-min)

| Item | Entrega | AC / evidência |
|---|---|---|
| **GAP-03.A Fonte canônica P0** | Tabela única de gates (em `docs/ARCHITECTURE.md` ou doc dedicado) com colunas: `gate \| comando canônico \| Makefile \| pre-commit \| CI \| blocking merge? \| best-effort local? \| owner \| nota`. | Tabela cobre lint, shellcheck, arch-contract, skills, sot-manifest, pytest, secret-scan; cada linha aponta `file:line`. |
| **GAP-03.B Alinhar execução** | Remover drift: mesmo comando/flags canônicos onde aplicável; pre-commit subset explícito; CI determinístico; Makefile alinhado. | `cmd:` gates verdes; CI YAML e pre-commit referenciam mesma matriz; sem flag divergente oculta (`--sot-manifest`/`--portable` documentada). |
| **GAP-03.C Corrigir drift documental** | Atualizar `scripts/README.md` (hoje descreve hook antigo) e seções relevantes de README/ARCHITECTURE. | `scripts/README.md` reflete hook atual; docs apontam para fonte canônica, sem duplicação normativa conflitante. |
| **GAP-05 (fatia)** | Política explícita para `validate-contract-schemas.py` e `validate-subagent-summary.py`: `bloqueante P0 / não-bloqueante / opcional local / F_VAL sob demanda`, com justificativa e wiring decidido. | Decisão registrada na matriz; se integrado, alvo Makefile+CI/pre-commit+docs+teste PASS; se opcional, comando esperado e motivo documentados. `[PREMISSA]` iniciar como não-bloqueante ou alvo explícito se houver risco de ruído. |

## Escopo OUT (adiado)

- GAP-01 matriz completa Normativo/Verificável/Runtime-enforced (W5b/W6).
- GAP-04 migração âncora→schema/check semântico amplo (W6b).
- GAP-06 modo install estável/snapshot/`--status` (W6a; exige ADR antes de código).
- GAP-02 Degrau B runtime ACL/sandbox/telemetria (`[LACUNA runtime]`); apenas não vender Degrau A como runtime.

## Gatilho de baixa capacidade (objetivo, operacional)

Ativar **Plano B (capacidade baixa)** quando qualquer condição ocorrer:

1. **Tempo:** W5-min não atinge DoD em **2 sessões de trabalho** ou **6 horas** de mantenedor (o que ocorrer primeiro). `[PREMISSA]` calibrar com o mantenedor.
2. **WIP:** mais de 1 frente ativa ao mesmo tempo ou PR/change-set exige revisão cruzada que bloqueia >1 dia.
3. **Sinal de atrito:** gate novo gera falso positivo recorrente ou exige bypass não documentado.

### Plano B (ao acionar gatilho)

- **W5a (mínimo):** GAP-03.A + GAP-03.C somente (matriz canônica + correção drift docs), sem mudar wiring de validadores.
- **W5b:** GAP-03.B alinhamento execução, em change-set separado.
- **W5c:** GAP-05 fatia (política + wiring de `validate-contract-schemas.py`/`validate-subagent-summary.py`) só após W5b verde.

Registrar ativação como nota em CHANGELOG/PR/issue com data, gatilho e escopo reduzido. Sem autorização, não expandir escopo.

## Gates / DoD do W5-min

- `python3 scripts/lint_prompts.py --root . --verbose` PASS.
- `python3 scripts/validate-architecture-contract.py --root . --verbose` PASS.
- `python3 scripts/validate-skills.py --root . --verbose` PASS.
- `python3 scripts/validate-sot-manifest.py --manifest references/sot-manifest.json` PASS.
- `python3 -m pytest -q` PASS.
- `shellcheck -x install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh` PASS.
- CI/pre-commit/Makefile/docs alinhados à matriz canônica; drift de `scripts/README.md` corrigido.
- Evidência `cmd:`/`file:line` registrada; sem `--no-verify`; sem segredo.

## Riscos e controles

| Risco | Controle |
|---|---|
| Aumentar fricção local | pre-commit subset explícito; ferramentas ausentes com aviso acionável só onde política permitir; CI determinístico. |
| Falso positivo dos validadores de contrato | GAP-05 fatia começa por política/classificação; wiring bloqueante só com testes/fixtures estáveis. |
| Drift voltar após merge | matriz canônica única + regra “mudou gate, atualiza matriz no mesmo change-set”. |
| Escopo vazar | gatilho de baixa capacidade com Plano B W5a/W5b/W5c. |

## Lacunas / premissas

- `[VERIFICADO/PASS]` Branch protection remota ativa: `master` protegida com 2 required checks (`p0-contracts`, `secret-scan`); push direto rejeitado (`GH006`). Estado remoto em [`PUBLISHING_CLASS_C.md`](PUBLISHING_CLASS_C.md) (fonte única).
- `[LACUNA runtime]` Enforcement tool ACL/sandbox/telemetria fora do repo.
- `[PREMISSA]` Gatilho 2 sessões/6 horas deve ser calibrado pelo mantenedor.
- `[PREMISSA]` `validate-contract-schemas.py` e `validate-subagent-summary.py` podem iniciar não-bloqueantes se houver risco de ruído.

## Decisões de promoção de gates report-only (follow-up)

Decisão do mantenedor em 2026-12-05: **não promover agora**; manter report-only até completar a janela de observação. Critérios de promoção em [`ARCHITECTURE.md`](ARCHITECTURE.md) §5.3.

- **Contract validators (A-013/DP-4):** evidência de 12/12 execuções CI consecutivas com sucesso e 0 ruído; janela de 14 dias **NÃO** atingida (sucessos cobrem 2026-12-04→2026-12-05). Reavaliar a partir de ~2026-12-18.
- **Gates matrix anti-drift:** 8 execuções com sucesso; faltam 10 execuções e a janela de 14 dias.
- **Decisão:** manter report-only até completar a janela. Promoção é **Classe C**: exige decisão registrada + sincronização de matriz/CI/Makefile/pre-commit/branch protection.

## Evidências de referência

- [Makefile](../Makefile) (gates/targets)
- [.github/workflows/ci.yml](../.github/workflows/ci.yml)
- [scripts/githooks/pre-commit](../scripts/githooks/pre-commit)
- [scripts/README.md](../scripts/README.md)
- [docs/ARCHITECTURE.md](ARCHITECTURE.md)
- [scripts/validate-contract-schemas.py](../scripts/validate-contract-schemas.py)
- [scripts/validate-subagent-summary.py](../scripts/validate-subagent-summary.py)
