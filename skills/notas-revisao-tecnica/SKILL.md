---
name: notas-revisao-tecnica
type: skill
version: 1.0.0
description: Transforma conteúdo técnico bruto em notas de revisão estruturadas, fiéis à fonte e otimizadas para recuperação rápida. Use quando o usuário pedir resumo técnico estruturado, notas de estudo, revisão de artigo/livro/vídeo, ficha de revisão, mapa de conceitos ou material para Obsidian/Notion.
tags:
  - notas
  - revisao
  - sintese
  - estudo
  - documentacao-tecnica
---

# notas-revisao-tecnica

## Description

Esta skill define o padrão para converter conteúdo bruto (artigos, livros, vídeos, transcrições, aulas, documentação) em notas de revisão técnicas, autossuficientes e auditáveis. O objetivo é maximizar fidelidade e recuperabilidade do conhecimento, reduzindo ruído sem omitir conceitos cruciais.

A saída é voltada prioritariamente a humanos, com metadados parseáveis no topo para reaproveitamento por ferramentas de notas.

## Behavior

1. **Validar entrada (OBRIGATÓRIO)**:
   - Receber conteúdo-fonte e, quando disponível, objetivo de revisão (ex.: prova, implementação, apresentação).
   - SE a fonte não for fornecida, solicitar o conteúdo ou trecho mínimo.
   - SE a fonte estiver parcial, prosseguir com as partes disponíveis e marcar lacunas conforme Error Handling.

2. **Extrair metadados (OBRIGATÓRIO)**:
   - Preencher `Título`, `Fonte`, `Data` e `Tags`.
   - SE um metadado não estiver presente na fonte, usar `não informado` ou `data de geração` quando aplicável; NÃO inventar autoria, data de publicação ou local.

3. **Produzir estrutura canônica (OBRIGATÓRIO)**:
   - A resposta DEVE ser entregue em Markdown direto.
   - PROIBIDO envolver toda a resposta em um único fence externo.
   - PERMITIDO usar fences internos para código, Mermaid ou trechos literais necessários.
   - Usar a estrutura:

   ```markdown
   ## 📋 Metadados
   - **Título:** ...
   - **Fonte:** ...
   - **Data:** ...
   - **Tags:** ...

   ## 🎯 Resumo Executivo
   ...

   ## 📚 Conteúdo Detalhado
   ### 1. <Tópico>
   - **Conceito-chave:** ...
   - **Mecanismo/Definição:** ...
   - **Exemplo/Evidência:** ...

   ## 💡 Insights e Conexões
   - **Por que importa:** ...
   - **Como aplicar:** ...
   - **Relações/Limitações:** ...

   ## ✅ Checklist de Revisão
   - [ ] ...
   ```

4. **Aplicar trilhos de fidelidade (OBRIGATÓRIO)**:
   - Cada bullet DEVE conter uma ideia completa e verificável.
   - Termos técnicos relevantes DEVEM ser destacados em **negrito** ou `código inline` quando apropriado.
   - Definições críticas podem usar citação (`>`), desde que fiéis à fonte.
   - NUNCA inventar fatos, exemplos, números, citações ou referências ausentes na fonte.
   - SE um exemplo for útil mas não existir na fonte, marcar explicitamente como `Exemplo hipotético (não presente na fonte)`.

5. **Aplicar critérios de completude (OBRIGATÓRIO)**:
   - Resumo executivo: 2 a 3 frases.
   - Checklist de revisão: mínimo 4 itens verificáveis.
   - Cobrir conceitos centrais, definições, mecanismos, relações e limitações presentes na fonte.
   - SE a fonte for longa, priorizar: definições, mecanismos, decisões/regras, exemplos canônicos e limitações. Declarar corte em `## 💡 Insights e Conexões` ou seção de lacunas.

6. **Revisar antes de entregar (OBRIGATÓRIO)**:
   - Confirmar que a nota é autossuficiente para revisão sem o material original, dentro do escopo fornecido.
   - Confirmar ausência de texto conversacional, saudação, opinião pessoal não fundamentada ou preenchimento redundante.
   - Confirmar que toda lacuna relevante está marcada.

## Error Handling

| Condição | Sinal | Ação obrigatória | Anti-pattern | Recuperação |
|---|---|---|---|---|
| Fonte ausente | Usuário pede notas sem conteúdo | Solicitar fonte ou trecho mínimo | Gerar nota "genérica" sobre o tema | Aguardar conteúdo; só então produzir nota |
| Fonte parcial | Texto cortado, transcrição incompleta, seção faltando | Produzir nota parcial e marcar `[LACUNA: descrição]` | Preencher lacuna por suposição | Listar lacunas e o que falta para completar |
| Fonte contraditória | Afirmações incompatíveis na mesma fonte | Registrar ambas as versões com localização/seção quando disponível | Escolher uma versão sem avisar | Incluir item "Contradição na fonte" em Insights |
| Fonte longa/excesso de contexto | Não cabe em processamento único | Priorizar conceitos críticos e declarar escopo coberto | Omitir silenciosamente conteúdo relevante | Indicar "Cobertura parcial" e pedir trecho/continuação |
| Sem exemplo na fonte | Conceito abstrato sem caso prático | Manter definição fiel; opcionalmente incluir exemplo hipotético rotulado | Inventar exemplo como se fosse da fonte | Rotular claramente hipótese ou omitir exemplo |
| Pedido fora do escopo | Usuário pede opinião, criação livre, ou fato externo | Separar fato da fonte de inferência externa | Misturar fonte e opinião pessoal | Responder com base na fonte e marcar inferência como externa |