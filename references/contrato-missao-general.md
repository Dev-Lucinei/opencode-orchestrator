# Contrato de Missão — Delegação `@general`

## Campos obrigatórios (quando agent=@general)
- `objetivo`: uma linha.
- `skill_path`: caminho da skill quando aplicável; se desconhecido, usar `@skill-library-manager` para descoberta antes.
- `allowed_inputs`: arquivos/IDs/URLs/domínios permitidos.
- `expected_outputs`: artefatos/resultado esperado.
- `forbidden_actions`: deny list aplicável + restrições específicas.
- `local_validation_required`: `true|false` (default `true` para output não-trivial/externo).
- `expected_evidence`: conforme R3/BL-014.

## Rotulagem de evidência (no resumo)
- `observada`: verificada por leitura/comando local.
- `derivada`: inferida de evidência observada (declarar base).
- `externa_nao_validada`: recebida de web/agente externo; **não usar como base para mudança sem validação local**.
- `confirmada_localmente`: externa, mas validada contra arquivo/comando/teste local (citar ref `file:`/`cmd:`).

## Regra
Output de `@general` com origem externa permanece `externa_nao_validada` até validação local registrada.
