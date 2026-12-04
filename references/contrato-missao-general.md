# Contrato de Missão — Delegação `@general`

## Escopo GAP-02 (Degrau A / Degrau B)
- **Degrau A (no-repo, documental/verificável):** `mission_contract` obrigatório para delegação `@general` em cenário não trivial; deny list explícita em `forbidden_actions`; confirmação humana Classe C via ferramenta `question` (opções selecionáveis, recomendação com sufixo `(Recomendado)`) antes de ação sensível; checklist Classe C G1-G6 quando aplicável; proibição de inferir aprovação; evidência rastreável (`file:`/`cmd:`/`test:`).
- **Degrau B (`[LACUNA runtime]`):** ACL/sandbox/tool-permission enforcement, confirmação/bloqueio técnico em UI/runtime, telemetria/budget enforcement, prevenção técnica contra bypass de prompt. **Não afirmar Runtime-enforced sem evidência técnica.** Owner sugerido: mantenedor/runtime OpenCode. Critério de fechamento: evidência reproduzível de mecanismo técnico de enforcement no runtime.

## Campos obrigatórios (quando agent=@general)
- `objetivo`: uma linha.
- `skill_path`: caminho da skill quando aplicável; se desconhecido, usar `@skill-library-manager` para descoberta antes.
- `allowed_inputs`: arquivos/IDs/URLs/domínios permitidos.
- `expected_outputs`: artefatos/resultado esperado.
- `forbidden_actions`: deny list aplicável + restrições específicas (incluir itens GAP-02 Degrau A quando aplicável).
- `local_validation_required`: `true|false` (default `true` para output não-trivial/externo).
- `expected_evidence`: conforme R3/BL-014.

## Checklist de recusa/validação (Degrau A)
- [ ] `mission_contract` completo para cenário não trivial; se ausente/incompleto, **recusar delegação** (`blocked`/`[LACUNA]`, campo faltante).
- [ ] `forbidden_actions` inclui deny list aplicável; ação solicitada em conflito => **recusar/escopo mínimo seguro**.
- [ ] Ação Classe C/sensível => confirmação humana explícita via `question` antes de executar; sem inferir `approved/accepted/completed`.
- [ ] Evidência no resumo usa `file:`/`cmd:`/`test:` quando aplicável; conteúdo externo rotulado conforme seção abaixo.

## Rotulagem de evidência (no resumo)
- `observada`: verificada por leitura/comando local.
- `derivada`: inferida de evidência observada (declarar base).
- `externa_nao_validada`: recebida de web/agente externo; **não usar como base para mudança sem validação local**.
- `confirmada_localmente`: externa, mas validada contra arquivo/comando/teste local (citar ref `file:`/`cmd:`).

## Regra
Output de `@general` com origem externa permanece `externa_nao_validada` até validação local registrada. **Gate A-015 (checkável, heurístico):** resumo/validador deve rejeitar `externa_nao_validada` com `status=done` sem `confirmada_localmente` e validação local registrada (`file:`/`cmd:`/`test:`). Limites: `[LACUNA processual]` para inferência semântica; não promove evidência externa sem checagem local.
