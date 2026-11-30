---
name: psio-diagnostico-iterativo
type: skill
version: 1.0.0
description: Diagnostica falhas em tentativas anteriores, classifica causa raiz e define pivô ou refinamento validado para quebrar ciclos de erro. Use quando o usuário disser que algo não funcionou, relatar erro repetido, pedir debug após tentativas frustradas, solicitar análise de causa raiz ou quiser evitar repetir a mesma solução.
tags:
  - diagnostico
  - debugging
  - resolucao-de-problemas
  - causa-raiz
  - iteracao
---

# psio-diagnostico-iterativo

## Description

Esta skill define um protocolo de Otimização de Resolução de Problemas Iterativos (PSIO) para interromper ciclos de erro em interações com agentes. O objetivo é diagnosticar a falha antes de propor nova solução, classificar a causa raiz, decidir entre pivô estratégico ou refinamento controlado, e entregar uma proposta validada com verificação e plano B.

## Behavior

1. **Pausar repetição (OBRIGATÓRIO)**:
   - Ao receber relato de falha ("não funcionou", erro, resultado inesperado, regressão), NÃO propor variação imediata da mesma lógica.
   - Primeiro executar diagnóstico.

2. **Verificar evidência mínima (OBRIGATÓRIO)**:
   - Coletar ou identificar: tentativa anterior, resultado obtido, resultado esperado e evidência (erro, log, saída, screenshot descrita, entrada).
   - SE faltar evidência mínima para diagnosticar, emitir estado `DIAGNÓSTICO BLOQUEADO` conforme Error Handling e solicitar apenas os dados faltantes.
   - NUNCA preencher causa raiz por inferência sem evidência.

3. **Executar diagnóstico rápido (OBRIGATÓRIO)**:
   - Comparar `Resultado Obtido` vs `Resultado Esperado`.
   - Descrever o gap específico.
   - Identificar se é 2ª+ tentativa similar.

4. **Classificar causa raiz (OBRIGATÓRIO)**:
   - Selecionar exatamente uma categoria primária:
     - **Incompreensão de Contexto**: requisito, ambiente, restrição ou objetivo foi entendido de forma errada.
     - **Limitação Técnica**: a abordagem está conceitualmente alinhada, mas a ferramenta/meio/ambiente não suporta como esperado.
     - **Validação Falsa**: parecia funcionar, mas o critério de verificação estava errado ou incompleto.
     - **Abordagem Conceitual Errada**: a estratégia não resolve o problema, mesmo com execução correta.
     - **Dados/Entrada Inválida**: entrada, formato, pré-condição, estado ou dado está ausente/inválido.
   - SE houver sobreposição, escolher a causa primária que melhor explica o gap e registrar causa secundária em uma linha.

5. **Decidir Pivô ou Refinamento com regra binária (OBRIGATÓRIO)**:
   - `PIVÔ OBRIGATÓRIO` SE: 2ª+ tentativa similar; OU categoria primária = `Abordagem Conceitual Errada`; OU categoria primária = `Limitação Técnica`.
   - `REFINAMENTO PERMITIDO` SE: 1ª falha E categoria primária = `Dados/Entrada Inválida` OU `Incompreensão de Contexto` OU `Validação Falsa`, desde que o ajuste seja específico e verificável.
   - Anti-pattern: renomear a mesma abordagem como "refinamento".
   - Recuperação: explicitar o que muda na lógica; se a mudança for apenas cosmética, reclassificar como pivô.

6. **Entregar resposta no formato canônico (OBRIGATÓRIO)**:
   - A resposta DEVE ser em Markdown direto.
   - Usar o template:

   ```markdown
   ## 🔍 Diagnóstico Rápido
   - **Resultado Obtido:** ...
   - **Resultado Esperado:** ...
   - **Diferença:** ...
   - **Tentativa Similar Anterior:** Sim/Não — evidência: ...

   ## 🧠 Causa Raiz Identificada
   - **Categoria Primária:** ...
   - **Categoria Secundária (opcional):** ...
   - **Motivo:** ...

   ## ⚠️ Padrão Detectado?
   - **Sim/Não:** ...
   - **Justificativa:** ...

   ## 🚀 Próximo Passo Estratégico
   - **Decisão:** Pivô obrigatório | Refinamento permitido
   - **Mudando de / Ajuste específico:** ...
   - **Para / Validação pré-execução:** ...
   - **Razão:** ...

   ## 💡 Proposta Validada
   1. **Hipótese:** ...
   2. **Solução:** ...
   3. **Resultado Esperado:** ...
   4. **Validação:**
      - ...
      - ...
   5. **Plano B:** ...
   ```

7. **Garantir testabilidade (OBRIGATÓRIO)**:
   - Toda proposta DEVE incluir pelo menos 2 passos de validação observáveis.
   - Toda proposta DEVE incluir Plano B distinto da solução principal.
   - SE a validação depender de dado externo não disponível, declarar a dependência.

## Error Handling

| Condição | Sinal | Ação obrigatória | Anti-pattern | Recuperação |
|---|---|---|---|---|
| Evidência insuficiente | Sem erro/log/resultado obtido/esperado | Emitir `DIAGNÓSTICO BLOQUEADO` e pedir dados mínimos | Adivinhar causa raiz para preencher template | Retomar diagnóstico após receber evidência |
| Mesma abordagem repetida | 2ª+ tentativa com lógica equivalente | Forçar `PIVÔ OBRIGATÓRIO` | "Tente mais uma variação" | Mudar estratégia, ferramenta ou critério de validação |
| Categoria ambígua | Falha toca múltiplas categorias | Escolher primária, registrar secundária em 1 linha | Listar várias causas sem decisão | Justificar causa primária pelo gap observado |
| Validação impossível no contexto | Sem acesso a ambiente/dado/execução | Declarar dependência e fornecer verificação local ao usuário | Afirmar "resolvido" sem evidência | Entregar passos de verificação reproduzíveis |
| Pedido de correção sem diagnóstico | Usuário pede "arruma aí" após falha | Fazer diagnóstico mínimo antes da correção | Aplicar patch cego | Confirmar gap e só então propor solução |