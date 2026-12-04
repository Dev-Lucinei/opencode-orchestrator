Status: proposal-quarantined

# S1 — Decisão SoT contratos DP-4/A-014/A-015 e `schemas/*.v1.schema.json`

> **Registro de decisão S1 (proposal-quarantined, não normativo além do escopo S1).** SoTs canônicos permanecem soberanos.

Data: 2026-12-04
Branch baseline: `master` @ `e288f0f`
Autor: `code-implementer` (subagente S1)

## 1. Objetivo e escopo

Alinhar núcleo DP-4/A-014/A-015 entre SoT, validadores e schemas declarativos; registrar decisão explícita sobre `SCHEMAS_DIR`/`schemas/*.v1.schema.json`. Sem promoção de gate a bloqueante. Sem alteração de SoTs canônicos.

Fontes lidas:
- SoT: `references/contrato-resumo-subagentes.md` (DP-4 v1.0, R1-R11, A-014, A-015)
- Validadores: `scripts/validate-subagent-summary.py`, `scripts/validate-contract-schemas.py`
- Schemas: `schemas/dp4-summary.v1.schema.json`, `schemas/delegation-plan.v1.schema.json`, `schemas/mission-contract.v1.schema.json`, `schemas/context-budget.v1.schema.json`, `schemas/ext-registry-event.v1.schema.json`, `schemas/architecture-anchors.v1.schema.json`
- Testes: `tests/test_validate_subagent_summary.py`, `tests/test_validate_contract_schemas.py`
- Proposta: `docs/proposals/sdlc_agentico_evolution_s1_s8.md` (S1)

## 2. Inventário de divergências

| ID | Campo/regra | SoT (`contrato-resumo-subagentes.md`) | `validate-subagent-summary.py` (antes) | `validate-contract-schemas.py` / schema | Classificação | Ação S1 |
|---|---|---|---|---|---|---|
| D1 | Aliases `resultado/artefato` vs `resultado_artefato` | Template markdown usa `resultado/artefato`; JSON normalizado usa underscore | Rejeitava `resultado_artefato`/`resultado artefato` (lookup só `resultado/artefato`; `norm()` converte `_`→espaço mas não `/`) | `validate-contract-schemas.py` aceitava aliases; schema declara `resultado_artefato` | Divergência real (paridade) | **Corrigido**: subagent-summary aceita aliases `resultado/artefato` e `resultado artefato`. |
| D2 | Aliases `bloqueios/riscos`, `proxima_acao_recomendada` | Template markdown usa slash/espaço/acentos | Lookup rígido `bloqueios/riscos`; não aceitava `bloqueios_riscos` normalizado para espaço | contract-schemas aceitava ambos via `_get` | Divergência real (paridade) | **Corrigido**: subagent-summary usa `_get` com aliases. |
| D3 | `SCHEMAS_DIR` definido, não usado | N/A (decisão S1) | N/A | `SCHEMAS_DIR = REPO_ROOT / "schemas"` definido mas não referenciado | Divergência operacional | **Corrigido/Decidido**: uso efetivo (ver §3). |
| D4 | A-015 em schema declarativo DP-4 | A-015 normativo/heurístico no SoT | Implementado (heurístico) | Implementado (heurístico); **não expresso** em `dp4-summary.v1.schema.json` | [LACUNA processual] | Documentado. Schema declarativo não expressa heurística textual A-015; validador Python permanece autoridade checkável. |
| D5 | A-014 heurística P0/P1/P2 em schema | A-014 normativo/heurístico no SoT | Implementado (regex `\bP[012]\b`) | Implementado (regex); schema captura `ecp != nao` e `itens_omitidos_resumo` minLength/!=`[]`, mas **não captura** heurística P0/P1/P2 | [LACUNA processual] | Documentado. JSON Schema não expressa regex semântica contextual de forma portátil neste stack stdlib-only. |
| D6 | `mission_contract` obrigatório quando `agent=@general` (delegation plan) | `references/delegacao-e-board.md §1` / BL-014 | N/A | Validador impõe; `delegation-plan.v1.schema.json` não modela condicional `agent=@general => mission_contract required` | Divergência schema < validador | Documentado. Schema é forma declarativa parcial; validador é check canônico para regra condicional. |
| D7 | Semântica fina R2/R5/R6/R7/R11 | Normativa/processual | Não checkável (por desenho) | Não checkável (por desenho) | [LACUNA processual] (esperada) | Sem ação. Manter `[LACUNA processual]` explícito. |
| D8 | Case-sensitivity de enums (`C2` vs `c2`, `[LACUNA]` vs `[lacuna]`) | SoT apresenta valores canônicos | Comparação literal (case-sensitive) | Comparação literal | [LACUNA] menor | Não alterado em S1 para evitar mudança comportamental; registrar para calibração futura se ruído observado. |

## 3. Decisão: `SCHEMAS_DIR` / `schemas/*.v1.schema.json`

**Decisão: USAR efetivamente, manter versionados e alinhados ao SoT/validadores.**

Justificativa:
- Os schemas já existem versionados (`*.v1.schema.json`) e são referenciados pela arquitetura/proposta S1.
- Remover criaria perda de artefato declarativo útil para documentação, tooling futuro e revisão.
- Uso efetivo é coerente com o objetivo S1 e não exige dependência externa: o validador permanece stdlib-only.

Implementação S1 (uso efetivo mínimo, real):
- `scripts/validate-contract-schemas.py` declara `SCHEMAS_DIR` e `SCHEMA_BY_TYPE`.
- `resolve_schema_path()` mapeia tipo -> arquivo em `SCHEMAS_DIR`.
- `load_schema()` carrega JSON do schema, falha se ausente/JSON inválido/top-level não-objeto, valida sanity `$id`/`title`.
- `cmd_validate()` inclui metadados de schema (`path`, `loaded`, `id`) na saída `--json` e propaga erros de schema antes do resultado.
- Falha de schema é sinal de drift/instalação quebrada (reportável; gates permanecem report-only conforme política).

Limites explícitos (não overstating):
- **Não** há engine JSON Schema completa no runtime (stdlib-only). Os schemas são declarativos/documentais + sanity-checked.
- A validação semântica/checkável permanece no código Python alinhado ao SoT.
- `[LACUNA processual]`: diferenças entre expressividade JSON Schema e heurísticas Python (A-014 P0-P1-P2 textual, A-015 textual) permanecem documentadas.

## 4. Paridade observada após S1

| Caso/fixture | `validate-subagent-summary.py` | `validate-contract-schemas.py --type dp4-summary` | Esperado |
|---|---:|---:|---:|
| Markdown DP-4 done válido | OK | OK | igual |
| Markdown blocked válido | OK | OK | igual |
| done com evidência `[LACUNA]` | INVALID R3 | INVALID R3 | igual |
| blocked sem R4 | INVALID R4 | INVALID R4 | igual |
| status inválido | INVALID R1 | INVALID R1 | igual |
| aliases underscore (`acao_executada`, `resultado_artefato`, `bloqueios_riscos`, `proxima_acao_recomendada`) | OK (após S1) | OK | igual |
| A-014/A-015 casos existentes nos testes | OK/INVALID conforme fixture | OK/INVALID conforme fixture | igual |

Evidência: `tests/test_validate_subagent_summary.py`, `tests/test_validate_contract_schemas.py` (inclui teste de paridade parametrizado).

## 5. Arquivos alterados em S1

- `scripts/validate-subagent-summary.py` — aliases/paridade DP-4.
- `scripts/validate-contract-schemas.py` — uso efetivo de `SCHEMAS_DIR`, metadados de schema em JSON.
- `tests/test_validate_subagent_summary.py` — testes de alias/paridade.
- `tests/test_validate_contract_schemas.py` — teste de metadados de schema + paridade markdown.
- `docs/proposals/s1-schemas-decision.md` — este registro.

Não alterados (por restrição S1): `references/contrato-resumo-subagentes.md` e demais SoTs canônicos. Gates permanecem report-only.

## 6. Riscos, lacunas e próximos passos

- `[LACUNA processual]` A-015 e heurística P0/P1/P2 A-014 não são totalmente expressáveis no schema declarativo atual; manter validador Python como check canônico.
- `[LACUNA]` D8 case-sensitivity de enums: calibrar somente com evidência de ruído real.
- S2 pode atualizar nomenclatura CI/matriz para explicitar "teste de validador ≠ validação de payload real", sem promover bloqueio.
- S3 deve criar corpus de payload real representativo antes de qualquer promoção de gate.
- Não declarar enforcement runtime: validação aqui é estática/reportável.

## 7. Evidência de validação

- `cmd: python3 -m pytest -q` (repo root) — PASS (ver Resumo do Subagente / log de execução).
