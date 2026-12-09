# S3 Corpus — Payload Real/Representativo (Observável, Report-Only)

Corpus para validação observável de payloads DP-4, `delegation_plan` e `mission_contract` (S3, `docs/proposals/sdlc_agentico_evolution_s1_s8.md`).

> **Cobertura de payload real: `[LACUNA]`.** Todas as 14 entradas atuais são `category: representative` (payloads representativos de formas reais, não capturados de execuções reais). A calibração com payload real — anonimizado a partir de sessões OpenCode locais — é escopo de B2 e está protocolada em [`docs/proposals/s3-real-payload-calibration.md`](../../../docs/proposals/s3-real-payload-calibration.md) (proposta não normativa, quarentenada). O relatório report-only expõe `summary.by_category` e `noise_assessment.real_payload_status`; enquanto `real_entries == 0`, o status permanece `[LACUNA]` (anti-vacuidade).

## Classificação e separação

| Artefato | Local | Categoria | Propósito |
|---|---|---|---|
| Este corpus | `tests/fixtures/s3-payload-real/` | **real/representativo** (sanitizado, representativo de formas reais) | Medir ruído/aderência dos validadores em payloads representativos; calibração observável. |
| Fixtures de testes de validadores | `tests/test_validate_subagent_summary.py`, `tests/test_validate_contract_schemas.py` (inline) | **sintético/controlado** | Verificar comportamento do validador (teste de validador ≠ validação de payload real). |

Regra: **não promover** fixtures sintéticas a evidência de validação de payload real. Não promover este corpus a gate bloqueante sem evidência de baixo ruído e decisão explícita.

## Estrutura

- `corpus-manifest.json` — manifest versionado com expectativa por entrada (`valid`/`invalid`), tipo de contrato, validadores aplicáveis e categoria.
- `dp4-summary/*.md` — resumos DP-4 em markdown (formato aceito por `validate-subagent-summary.py` e `validate-contract-schemas.py --type dp4-summary`).
- `delegation-plan/*.json` — payloads JSON para `validate-contract-schemas.py --type delegation-plan`.
- `mission-contract/*.json` — payloads JSON para `validate-contract-schemas.py --type mission-contract`.

## Execução (report-only, não bloqueante)

```bash
# Relatório humano
python3 scripts/validate-s3-corpus-report.py

# Relatório JSON (máquina)
python3 scripts/validate-s3-corpus-report.py --json

# Salvar relatório
python3 scripts/validate-s3-corpus-report.py --json --output /tmp/opencode/s3-corpus-report.json

# Calibração local estrita (NÃO usar como gate CI report-only)
python3 scripts/validate-s3-corpus-report.py --strict-exit
```

O script retorna **exit 0** por padrão (report-only), mesmo com mismatches. `--strict-exit` é apenas para calibração local.

## Caminho de falha

| Cenário | O que acontece | Onde fica o sinal | Ação |
|---|---|---|---|
| Payload falha validação conforme esperado (`invalid`) | Contabilizado como `match`; sem mismatch. | stdout/`--output` JSON, campo `results[].runs[]`. | Nenhuma; esperado. |
| Payload válido rejeitado (falso positivo) | Contabilizado como `false_positive` no relatório; **não bloqueia**. | Relatório: `summary.false_positives`, `noise_assessment`, `results[].mismatches[]`. | Calibrar: revisar regra/heurística/fixture; registrar evidência antes de mudar validador/expectativa. |
| Payload inválido aceito (falso negativo) | Contabilizado como `false_negative`; **não bloqueia**. | Relatório: `summary.false_negatives`, `results[].mismatches[]`. | Calibrar: reforçar regra/checkável ou documentar `[LACUNA processual]`. |
| Erro de infra (manifest ausente, arquivo faltando) | Script emite erro em stderr + JSON de erro; **exit 0** (report-only). | stderr/stdout. | Corrigir corpus/manifest. |
| Validador quebra/erro inesperado | Capturado como run com erro; mismatch/infra conforme caso. | `results[].runs[].errors`. | Investigar validador; não promover gate. |

## Calibração

1. Executar report e coletar JSON.
2. Classificar cada mismatch: ruído do validador, fixture mal calibrada, regra ambígua/checkável, ou `[LACUNA processual]`.
3. Atualizar manifest/fixtures/validadores com evidência (diff + pytest).
4. Somente após evidência de baixo ruído e decisão explícita: considerar promoção a gate bloqueante (fora do escopo S3).

## Limites

- **Payload real `[LACUNA]`:** o corpus atual é 100% representativo (`by_category.real = 0`). Não tratar resultados como calibração de payload real antes de B2.
- Baseline de ruído: `[LACUNA]` até calibração formal com amostras reais/representativas adicionais.
- Validação é estática/reportável; **não é enforcement runtime**.
- Cobertura do corpus não prova completude semântica do contrato.
