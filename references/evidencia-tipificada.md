# Evidência tipificada e refs estruturadas (extensão compatível DP-4/S6)

Status: **extensão compatível, não-normativa isolada**. Não altera SoTs canônicos (`contrato-resumo-subagentes.md`, `fsm-orchestrator.md`, etc.). Formaliza convenções já mencionadas no DP-4 R8-R10/A-015 e no ecossistema (`file:`, `cmd:`, `event:`, `mcp:`) para rastreabilidade ponta a ponta e Work Item Trace piloto.

## 1. Objetivo

- Definir formato **tipado** de referências de evidência (`tipo:valor`) utilizável em campos `evidência`, `refs`, traces e artefatos de auditoria.
- Permitir validação estrutural mínima sem promover gate a bloqueante.
- Manter compatibilidade retroativa com DP-4 v1.0: campos existentes permanecem válidos; refs tipadas são recomendadas/condicionais, não obrigatórias globalmente.

## 2. Formato canônico de ref

```text
<tipo>:<valor>
```

- `tipo`: identificador ASCII minúsculo, `[a-z][a-z0-9_-]*`.
- Separador: primeiro `:` (valor pode conter `:` quando aplicável, ex.: caminhos Windows não são alvo; URLs em `url:` devem ser codificadas como valor opaco).
- `valor`: string não vazia, sem quebra de linha. Deve ser verificável ou apontar para verificador local.

### 2.1 Tipos conhecidos (v1)

| Tipo | Significado | Exemplo | Verificabilidade esperada |
|---|---|---|---|
| `file` | Caminho de arquivo/repo (preferir relativo ao repo ou absoluto quando necessário) | `file:scripts/validate-contract-schemas.py` | Arquivo existe/foi inspecionado; citar linha quando útil (`:L10` ou `:L10-L20`) |
| `cmd` | Comando executado com resultado observável | `cmd:python3 -m pytest -q` | Comando reproduzível; incluir exit/resumo no campo de evidência quando possível |
| `test` | Caso/suite de teste ou evidência de teste | `test:tests/test_validate_contract_schemas.py::test_parity_dp4` | Identificador localizável |
| `event` | Evento/rastro em log/registro | `event:event-log.v1#evt-001` | Ref a `event_id`/log verificável |
| `mcp` | Recurso/chamada MCP/tool com identificador | `mcp:opencode.session.read/ses_123` | Identificador de recurso/tool verificável |
| `url` | URL externa (evidência externa; sujeita a A-015 quando sustenta decisão) | `url:https://example.invalid/spec` | Externa; rotular `externa_nao_validada` até validação local |
| `artifact` | Artefato gerado (relatório, JSON, log, build) | `artifact:/tmp/opencode/s3-corpus-report.json` | Caminho/ref verificável |
| `commit` | Commit git | `commit:e288f0f` | Hash verificável no repo |
| `doc` | Documento/ seção normativa ou de referência | `doc:docs/ARCHITECTURE.md#53-matriz-can%C3%B4nica-de-gates-p0-w5-min` | Caminho/âncora verificável |

Tipos desconhecidos são **permitidos** para extensibilidade compatível, mas devem seguir o formato `tipo:valor` e ser marcados `[LACUNA]` no consumo se a semântica for crítica.

## 3. Regras de uso

- **R-EV1 (formato).** Ref tipada válida casa com `^[a-z][a-z0-9_-]*:.+`.
- **R-EV2 (não inventar).** Não fabricar refs ou resultados. Ref inexistente/incerta => `[LACUNA]` ou omitir.
- **R-EV3 (externa).** `url:` ou evidência externa usada para sustentar `status=done` segue A-015: `externa_nao_validada` até validação local; depois `confirmada_localmente` com ref local (`file:`/`cmd:`/`test:`).
- **R-EV4 (DP-4 compat).** Em DP-4, refs tipadas podem aparecer no campo `evidência` (texto livre) e/ou em metadados opcionais/compatíveis. Não substituem os campos obrigatórios DP-4.
- **R-EV5 (granularidade).** Preferir ref mais específica verificável (arquivo + linha, comando + exit, test id). Evitar refs vagas como `file:.`.
- **R-EV6 (sensibilidade).** Não incluir segredos, tokens, PII ou payload sensível em `valor`.

## 4. Relação com DP-4

O SoT `references/contrato-resumo-subagentes.md` já admite refs opcionais `tipo:valor` (`file:|cmd:|event:|mcp:`) em metadados de rastreabilidade. Esta extensão:

- formaliza o vocabulário mínimo de tipos;
- adiciona `test`, `url`, `artifact`, `commit`, `doc` como tipos compatíveis;
- define regras estruturais mínimas para validação opcional;
- não altera enums, campos obrigatórios, semântica de status ou envelope do DP-4.

## 5. Uso em Work Item Trace

O Work Item Trace (S6) usa refs tipadas em `evidence_refs`, `artifacts`, `events` e passos. Ver `schemas/work-item-trace.v1.schema.json` e `templates/work-item-trace.v1.template.md`.

## 6. Limites

- `[LACUNA processual]`: validação estrutural do formato não prova que a evidência é verdadeira, atual ou suficiente.
- `[LACUNA processual]`: semântica fina de tipos desconhecidos não é checkável.
- Validação desta extensão é reportável/opt-in; não gate bloqueante por padrão.