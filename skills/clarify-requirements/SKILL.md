---
name: clarify-requirements
type: skill
version: 1.0.0
description: >
  Estrutura F_IN quando ambiguidade de requisito, escopo, aceite ou risco excede o
  socrático curto do orchestrator (2 rodadas x 3 perguntas), ou quando houver pedido
  explícito. Identifica lacunas, prioriza por impacto no plano/execução e gera até 5
  perguntas acionáveis (múltipla escolha ou resposta curta com hint). Não substitui
  pergunta simples nem alinhamento estratégico amplo (usar grill-me para isso).
  Use quando o usuário pedir "clarificar requisitos", "esclarecer escopo",
  "resolver ambiguidades", "estruturar F_IN", "perguntas de requisito" ou quando
  lacunas críticas bloquearem planejamento/escrita.
tags:
  - requisitos
  - esclarecimento
  - F_IN
  - lacunas
  - planejamento
---

# clarify-requirements — Esclarecimento de Requisitos e Lacunas

## Description

Esta skill transforma ambiguidade de requisito em perguntas priorizadas e acionáveis. O objetivo é reduzir incerteza antes de planejar ou escrever, sem expandir escopo e sem substituir decisões de produto/arquitetura pelo agente. A skill produz perguntas, lacunas mapeadas, suposições explícitas e decisão de prontidão para planejamento.

## Coexistência com outras skills

| Skill | Quando usar | Limite |
|---|---|---|
| `clarify-requirements` | Lacunas acionáveis de requisito, escopo, aceite, dependência ou risco que bloqueiam plano/execução | Não faz alinhamento estratégico amplo; não escreve artefatos fora do escopo autorizado |
| `grill-me` | Alinhamento estratégico amplo, premissas de negócio, visão e trade-offs de alto nível | Não substitui esclarecimento tático de requisitos para plano executável |

**Regra:** se a dúvida for simples e resolvível no socrático curto do orchestrator (até 2 rodadas x 3 perguntas), NÃO acionar esta skill. Se o usuário pedir explicitamente, acionar mesmo com ambiguidade moderada.

## Entradas

| Campo | Obrigatório | Descrição |
|---|---|---|
| `pedido/requirements/brief/contexto` | Sim | Texto, requisito, brief, ticket, história ou contexto com ambiguidade |
| `artefatos disponíveis` | Não | Paths/trechos de PRD, BRIEF, DESIGN, ADR, BACKLOG, código, testes ou docs relevantes |
| `scope_key` | Não | Identificador de escopo/fluxo; se ausente, registrar `[LACUNA]` |

**Verificação mínima:** se não houver material suficiente para identificar lacunas, declarar `[LACUNA]` e retornar `status=blocked` ou `partial` (ver Error Handling). NUNCA inventar requisito, aceite, dependência ou decisão.

## Behavior

1. **Delimitar escopo (OBRIGATÓRIO)**:
   - Identificar o objetivo declarado, o que está dentro/fora do pedido e qual decisão o esclarecimento deve destravar (planejar, escrever, implementar, validar).
   - Não expandir escopo; não propor solução de implementação.

2. **Identificar lacunas (OBRIGATÓRIO)**:
   - Examinar o material em busca de:
     - Marcadores explícitos: `[DÚVIDA]`, `[LACUNA]`, `TODO` de requisito, perguntas abertas.
     - Termos vagos: "provavelmente", "talvez", "se possível", "alguns", "rápido", "simples", "melhorar", "adequado", sem critério mensurável.
     - Critérios de aceite ausentes ou não testáveis.
     - Dependências/integrações incertas: APIs, dados, permissões, sistemas externos, contratos, versões.
     - Riscos/restrições não declarados: segurança, compatibilidade, migração, performance, prazo, capacidade.
   - Para cada lacuna, registrar: `id`, `descrição`, `evidência` (trecho/path/local), `impacto no plano/execução`, `tipo` (requisito|escopo|aceite|dependência|risco|dado).

3. **Priorizar por impacto (OBRIGATÓRIO)**:
   - Ordenar lacunas pelo impacto no plano/execução, depois por incerteza.
   - Critério de prioridade:
     - **Crítica**: bloqueia planejamento/escrita segura; resposta errada muda arquitetura, escopo ou aceite.
     - **Alta**: afeta estimativa, testes, integração ou risco relevante.
     - **Média**: melhora precisão, mas admite premissa temporária explícita.
     - **Baixa**: esclarecimento útil; não bloqueia avanço.
   - Selecionar no máximo 5 perguntas cobrindo as lacunas de maior impacto. Não gerar perguntas redundantes.

4. **Gerar perguntas acionáveis (OBRIGATÓRIO)**:
   - Máximo 5 perguntas.
   - Cada pergunta DEVE ser **múltipla escolha** OU **resposta curta com hint**.
   - Pergunta de múltipla escolha: 2 a 4 opções objetivas + opção final `Outro (especificar)`. Não incluir opção genérica de texto livre além de `Outro`.
   - Pergunta de resposta curta: incluir `Hint:` com formato/valor esperado (ex.: "número máximo", "path do arquivo", "nome do endpoint", "sim/não com condição").
   - Cada pergunta deve indicar a lacuna que resolve e o impacto de não responder.

5. **Declarar suposições e prontidão (OBRIGATÓRIO)**:
   - Registrar suposições necessárias como `[PREMISSA]`, com risco e condição de invalidação.
   - Decidir `pronto para planejar: sim | não`.
   - `sim` somente quando não houver lacuna crítica pendente; lacunas médias/baixas podem permanecer com `[PREMISSA]` explícita.
   - `não` quando qualquer lacuna crítica impedir plano/escrita segura.

6. **Bloqueio por lacuna crítica (OBRIGATÓRIO)**:
   - Se houver lacuna crítica sem resposta: NÃO avançar para escrita/plano.
   - Retornar `status=blocked` quando o esclarecimento não puder prosseguir sem informação externa; `status=partial` quando houver perguntas úteis mas lacunas críticas permanecerem.
   - Toda lacuna crítica não resolvida DEVE aparecer como `[LACUNA]` em `bloqueios/riscos` ou no mapeamento de lacunas, com próxima ação recomendada.

7. **Integração de respostas (CONDICIONAL)**:
   - Se o usuário responder, integrar apenas no escopo autorizado.
   - Indicar onde registrar cada resposta/decisão (artefato/path alvo), por exemplo: `requirements.md`, `BRIEF`, `PRD`, `BACKLOG`, `ADR`, issue/ticket.
   - NÃO escrever fora do escopo autorizado. Se o destino não estiver autorizado ou não existir, declarar `[LACUNA]` e fornecer patch/texto sugerido sem aplicar.

8. **Resumo do Subagente (CONDICIONAL, OBRIGATÓRIO quando delegado)**:
   - Quando executada por delegado, incluir bloco final `## Resumo do Subagente` conforme `$OPENCODE_HOME/references/contrato-resumo-subagentes.md` (R1-R11).
   - Mapear estado:
     - `done`: esclarecimento concluído com perguntas/lacunas/decisão de prontidão e evidência verificável; se pronto para planejar, registrar próxima ação para `F_PLAN`/escrita autorizada.
     - `partial`: perguntas geradas ou respostas parciais integradas, mas lacunas críticas ou decisões pendentes permanecem.
     - `blocked`: material insuficiente, falta de autorização para destino necessário, ou lacuna crítica impede avanço sem input externo.

## Formato de saída (obrigatório)

```markdown
# Esclarecimento de Requisitos — <tema/scope_key>

## 1. Contexto e objetivo
- **Pedido:** ...
- **Escopo:** ...
- **Artefatos considerados:** ... | `[LACUNA]`
- **scope_key:** ... | `[LACUNA]`

## 2. Lacunas mapeadas
| ID | Tipo | Prioridade | Lacuna | Evidência | Impacto no plano/execução |
|---|---|---|---|---|---|
| L1 | requisito/escopo/aceite/dependência/risco/dado | Crítica/Alta/Média/Baixa | ... | trecho/path | ... |

## 3. Perguntas priorizadas (máx. 5)
### P1 — <lacuna resolvida>
- **Impacto se não responder:** ...
- **Formato:** múltipla escolha | resposta curta
- **Pergunta:** ...
- **Opções:** (quando múltipla escolha)
  - A) ...
  - B) ...
  - C) ...
  - D) Outro (especificar)
- **Hint:** (quando resposta curta)

## 4. Suposições
- `[PREMISSA]` ... — **Risco:** ... — **Invalidar se:** ...

## 5. Decisão de prontidão
- **Pronto para planejar:** sim | não
- **Justificativa:** ...
- **Lacunas críticas abertas:** ... | nenhuma

## 6. Registro sugerido (se houver respostas/integração)
| Item | Destino sugerido (path/artefato) | Autorizado para escrita? | Ação |
|---|---|---|---|
| ... | ... | sim/não/[LACUNA] | registrar/aplicar/aguardar |
```

Quando executada por delegado, adicionar após a saída de domínio o bloco canônico `## Resumo do Subagente` (campos e regras R1-R11 de `$OPENCODE_HOME/references/contrato-resumo-subagentes.md`), sem aninhar em fence que inviabilize parsing.
```

## Error Handling

| Condição | Sinal | Ação obrigatória | Anti-pattern | Recuperação |
|---|---|---|---|---|
| Material insuficiente | Pedido/brief ausente ou genérico demais | Declarar `[LACUNA]`, listar dados mínimos faltantes, `status=blocked/partial` | Inventar contexto ou assumir requisito | Solicitar artefato/trecho objetivo e retomar |
| Lacuna crítica aberta | Aceite, dependência ou restrição crítica sem resposta | `pronto para planejar: não`; bloquear avanço para escrita/plano; `status=blocked/partial` | "Assumir e seguir" sem premissa validada | Formular pergunta prioritária e registrar `[LACUNA]` |
| Dúvida simples | Resolúvel em 1-2 perguntas diretas | Não acionar skill completa; responder pelo socrático curto | Usar template pesado para pergunta trivial | Responder diretamente ou encaminhar ao orchestrator |
| Pedido estratégico amplo | Visão, posicionamento, trade-off de negócio | Sinalizar coexistência e recomendar `grill-me` | Confundir alinhamento estratégico com lacuna tática | Redirecionar para `grill-me` mantendo lacunas táticas separadas |
| Resposta sem autorização de escrita | Destino de registro fora do escopo autorizado | Não escrever; indicar destino sugerido e fornecer texto/patch sugerido | Editar arquivo não autorizado | Registrar como próxima ação com path e autorização pendente |
| Excesso de perguntas | Mais de 5 lacunas relevantes | Selecionar top 5 por impacto; registrar restantes como lacunas secundárias | Enviar questionário longo | Iterar em nova rodada após respostas |

## Regras duras

- PT-BR; objetivo, direto, sem bajulação.
- Máximo 5 perguntas por rodada.
- Toda pergunta deve ser múltipla escolha ou resposta curta com hint; múltipla escolha inclui `Outro (especificar)`.
- Não inventar requisitos, decisões, evidências ou caminhos inexistentes; usar `[LACUNA]` ou `[PREMISSA]`.
- Não substituir pergunta simples nem `grill-me`.
- Não escrever fora do escopo autorizado; apenas indicar onde registrar quando integração não for autorizada.
- Lacuna crítica aberta bloqueia avanço para escrita/plano: `pronto para planejar: não` + `status=blocked/partial` + `[LACUNA]`.
- Quando delegado, incluir `## Resumo do Subagente` conforme R1-R11 do contrato canônico.
