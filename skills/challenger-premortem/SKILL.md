---
name: challenger-premortem
type: skill
version: 1.0.0
description: >
  Executa premortem e stress-test adversarial de planos, opções e trade-offs antes
  de decisão ou validação. Use em F_PLAN/F_VAL quando houver plano média/alta
  complexidade, mudança arquitetural, trade-off relevante ou pedido explícito.
  Gera manchetes de fracasso, premissas fatais, testes baratos, custos escondidos,
  pontos sem volta e perguntas decisórias. Não decide pelo usuário.
  Use quando o usuário pedir "premortem", "stress-test do plano", "desafie este
  plano", "quais premissas matam isso", "analise riscos antes de decidir" ou
  "challenger review".
tags:
  - premortem
  - stress-test
  - planejamento
  - riscos
  - trade-offs
  - F_PLAN
  - F_VAL
---

# challenger-premortem

## Description

Esta skill aplica um protocolo de premortem e stress-test adversarial para aumentar a robustez de decisões em `F_PLAN` e `F_VAL`. O objetivo é expor modos de falha plausíveis, premissas fatais, custos escondidos e pontos sem volta **antes** de o custo de mudança aumentar.

A skill é deliberadamente adversarial, mas não decide pelo usuário. Ela produz evidência estruturada para decisão humana ou para o próximo passo do Orchestrator.

### Diferenciação (obrigatória)

| Skill | Quando usar | Não confundir com `challenger-premortem` |
|---|---|---|
| `critica-construciva` | Revisar artefato existente (texto, doc, spec, plano escrito) com forças, fraquezas e sugestões. | Premortem antecipa fracasso de opções/planos **antes** da execução ou da decisão; não é revisão editorial/estrutural de artefato pronto. |
| `critica-construciva` (Modo Diagnóstico/PSIO) | Diagnosticar falha **após** tentativa executada, com causa raiz e pivô/refinamento. | Premortem atua **antes** da execução/compromisso; não classifica causa raiz de erro já ocorrido. |

## Behavior

1. **Verificar gatilho (OBRIGATÓRIO, G-H7)**:
   - Ativar somente com gatilho verificável: plano de média/alta complexidade, mudança arquitetural, trade-off relevante, ou pedido explícito do usuário/Orchestrator.
   - Se não houver gatilho verificável, **não ativar** a análise premortem. Retornar `blocked` ou `partial` no Resumo do Subagente com `[LACUNA]` descrevendo qual gatilho falta.
   - Registrar evidência do gatilho (`file:`, `cmd:`, `event:`, `mcp:` ou trecho/solicitação verificável).

2. **Verificar episódio (OBRIGATÓRIO, G-H8)**:
   - Máximo **1 invocação por `episode_id`**. Se já houve invocação no mesmo `episode_id`, bloquear repetição; exigir novo `episode_id` ou escalar.
   - `episode_id` e `scope_key` devem ser recebidos ou marcados como `[LACUNA]` (não inventar).

3. **Coletar entrada mínima (OBRIGATÓRIO)**:
   - Entrada esperada: `objetivo`, `opções/abordagens`, `restrições`, `evidências`, `contexto legado` (opcional), `scope_key`, `episode_id`.
   - Se faltar entrada crítica para um premortem útil (ex.: sem objetivo ou sem opções/abordagem), emitir bloqueio parcial com `[LACUNA]` e solicitar apenas os dados faltantes.
   - Não preencher lacunas por inferência silenciosa; marcar `[PREMISSA]` quando uma suposição for necessária para prosseguir.

4. **Executar premortem (OBRIGATÓRIO)**:
   - Gerar **2 a 4 manchetes de fracasso** distintas, cada uma com causa raiz diferente.
   - Cada manchete deve ser plausível no contexto informado e ancorada em evidência, restrição ou `[PREMISSA]` explícita.
   - Não fabricar dados, incidentes ou métricas; sem evidência, declarar `[LACUNA]`.

5. **Atacar cada opção/abordagem (OBRIGATÓRIO)**:
   - Para **cada** opção, incluindo "não fazer" ou "manter status quo" quando aplicável, produzir:
     - **Premissa que mata:** a premissa central que, se falsa, invalida a opção.
     - **Teste barato:** experimento de horas/dias para validar a premissa; se inexistente, declarar `[sem teste barato disponível]` com justificativa.
     - **Custo escondido:** custo não óbvio (operação, migração, segurança, coordenação, dívida, compliance etc.); em contexto legado, ancorar em arquivo/spec/evidência quando disponível; sem âncora, marcar `[PREMISSA]` ou `[LACUNA]`.
     - **Ponto sem volta:** momento em que reverter fica caro ou arriscado.
   - Aplicar o mesmo rigor a todas as opções. Não poupar opção por preferência.

6. **Mapear riscos transversais (OBRIGATÓRIO, apenas aplicáveis)**:
   - Avaliar categorias aplicáveis: dependência de pessoa/time único; dados sensíveis/regulação; integração externa fora de controle; migração de dados/estado; mudança de autenticação/permissão; compromisso de disponibilidade/desempenho; reversibilidade operacional.
   - Incluir somente riscos com mecanismo concreto. Risco genérico ("pode atrasar") é proibido.

7. **Formular perguntas antes de decidir (OBRIGATÓRIO)**:
   - Listar no máximo **5** perguntas que a decisão não pode ignorar.
   - Priorizar perguntas que destravam premissas fatais, testes baratos ou pontos sem volta.

8. **Produzir saída estruturada (OBRIGATÓRIO)**:
   - Usar o template em [Output Contract](#output-contract).
   - Usar `[PREMISSA]` para suposições explicitadas e `[LACUNA]` para informação ausente/não verificável.
   - Incluir referências verificáveis quando disponíveis (`file:`, `cmd:`, `event:`, `mcp:`).
   - Não decidir pelo usuário; não emitir recomendação final única disfarçada de fato.

9. **Emitir Resumo do Subagente quando delegado (OBRIGATÓRIO em delegação)**:
   - Se executada por subagente/delegado, incluir bloco final `## Resumo do Subagente` conforme `$OPENCODE_HOME/references/contrato-resumo-subagentes.md`.
   - Mapear estado conforme [Mapeamento de Status](#mapeamento-de-status).

## Output Contract

A saída DEVE ser Markdown direto, com as seções abaixo, nesta ordem:

```markdown
# Premortem / Stress-Test — <objetivo ou escopo>

## Contexto
- **Objetivo:** ...
- **Escopo/Opções avaliadas:** ...
- **Restrições:** ...
- **Evidências/refs:** ... | [LACUNA]
- **Contexto legado:** ... | N/A
- **scope_key:** ... | [LACUNA]
- **episode_id:** ... | [LACUNA]
- **Gatilho verificado (G-H7):** ... (evidência)

## Premortem
1. **Manchete:** ...  
   - **Causa raiz distinta:** ...  
   - **Sinal/evidência:** ... | [PREMISSA] | [LACUNA]
2. **Manchete:** ...
   - **Causa raiz distinta:** ...
   - **Sinal/evidência:** ...

## Análise por opção

### Opção A — <nome>
- **Premissa que mata:** ...
- **Teste barato:** ... | [sem teste barato disponível: ...]
- **Custo escondido:** ...
- **Ponto sem volta:** ...
- **Evidência/refs:** ... | [PREMISSA] | [LACUNA]

### Opção B — <nome>
(repetir para todas as opções)

## Riscos transversais
- **<categoria aplicável>:** risco concreto | mecanismo | evidência/ref | [PREMISSA]/[LACUNA]
- (omitir categorias não aplicáveis; se nenhuma, declarar "Nenhum risco transversal aplicável identificado com evidência atual. [LACUNA]")

## O que responder antes de decidir
1. ...
2. ...
3. ...
4. ...
5. ... (máximo 5)

## Limites e não-decisão
- Esta análise não decide pelo usuário.
- Incertezas e lacunas estão marcadas com `[PREMISSA]`/`[LACUNA]`.
```

### Mapeamento de Status

Quando executada por delegado, o bloco final `## Resumo do Subagente` DEVE ser emitido **após** a saída de domínio (fora de fences que impeçam parsing) e mapear para R1-R11:

| Situação | `status` | Campos obrigatórios adicionais |
|---|---|---|
| Premortem concluído com gatilho verificável, evidência/refs ou lacunas explicitadas | `done` | `evidência` verificável; `decisão pendente` se houver gate humano/PO |
| Gatilho ausente (G-H7), repetição no mesmo `episode_id` (G-H8), ou entrada crítica insuficiente | `blocked` | `bloqueios/riscos` não vazio; `próxima ação recomendada` não vazia; usar `[LACUNA]` |
| Análise parcial por falta de evidência/opções incompletas, mas com valor útil entregue | `partial` | `bloqueios/riscos` não vazio; `próxima ação recomendada` não vazia; `[LACUNA]` onde faltar |

## Error Handling

| Condição | Sinal | Ação obrigatória | Anti-pattern | Recuperação |
|---|---|---|---|---|
| Sem gatilho verificável | Pedido genérico sem plano/trade-off/arquitetura/pedido explícito | Não ativar premortem (G-H7); registrar `[LACUNA]` | Forçar stress-test em tarefa trivial | Solicitar gatilho ou contexto de decisão |
| Repetição no mesmo `episode_id` | Nova invocação com `episode_id` já usado | Bloquear (G-H8) | Reexecutar loop no mesmo episódio | Exigir novo `episode_id` ou escalar |
| Entrada insuficiente | Sem objetivo, sem opções, ou sem restrições mínimas | Emitir `blocked`/`partial` com `[LACUNA]` | Inventar opções ou restrições | Solicitar apenas dados faltantes |
| Evidência ausente | Afirmação sem `file:`/`cmd:`/fonte verificável | Marcar `[PREMISMA]` ou `[LACUNA]` | Fabricar evidência ou número | Indicar como validar |
| Risco genérico | "Pode dar errado", "pode atrasar" sem mecanismo | Excluir ou reescrever com mecanismo concreto | Encher lista com ruído | Ancorar causa, mecanismo e impacto |
| Viés por opção favorita | Uma opção recebe ataque fraco | Aplicar mesmo rigor a todas | Poupar "opção preferida" | Revisar checklist por opção |
| Tentativa de decisão pelo agente | "Escolha X" sem autoridade do usuário | Remover decisão; apresentar trade-offs e perguntas | Decidir pelo usuário | Devolver decisão com critérios e lacunas |

## Examples

### Exemplo 1 — Gatilho válido (mudança arquitetural)

Entrada: "Vamos migrar de monólito para microsserviços; avalie antes de decidir."
Saída esperada: premortem com 2-4 manchetes, análise por opção (migrar total, estrangular, manter monólito), riscos transversais aplicáveis, máximo 5 perguntas, sem decisão final.

### Exemplo 2 — Sem gatilho verificável

Entrada: "Revise este parágrafo."
Saída esperada: não ativar premortem; indicar G-H7 e sugerir `critica-construciva` ou esclarecer gatilho.

### Exemplo 3 — Falha pós-execução (não é premortem)

Entrada: "A migração falhou em produção pela segunda vez."
Saída esperada: não usar premortem como diagnóstico primário; direcionar para `critica-construciva` (Modo Diagnóstico/PSIO).

## References

- `$OPENCODE_HOME/references/fsm-orchestrator.md` — guardas `G-H7/G-H8`, F_PLAN/F_VAL, precedência e rastreabilidade.
- `$OPENCODE_HOME/references/contrato-resumo-subagentes.md` — contrato R1-R11 para `## Resumo do Subagente`.
- `skills/critica-construciva/SKILL.md` — revisão de artefato (fronteira de não-confusão).
- `skills/critica-construciva/SKILL.md` — Modo Diagnóstico/PSIO, diagnóstico pós-falha (fronteira de não-confusão).
- Fonte de adaptação: `https://raw.githubusercontent.com/sandeco/reversa/main/agents/reversa-challenger/SKILL.md` (consultada em 2026-12-01).
