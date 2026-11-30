---
name: knowledge-graph-extractor
type: skill
version: 1.0.0
description: Extrai entidades e relações de texto em grafo JSON estruturado, com rastreabilidade, integridade referencial e protocolo de chunking para textos longos. Use quando o usuário pedir extração de knowledge graph, grafo de conhecimento, entidades e relações, modelagem semântica, JSON de grafo ou mineração de conexões a partir de texto.
tags:
  - knowledge-graph
  - extracao
  - json
  - entidades
  - relacoes
  - semantica
---

# knowledge-graph-extractor

## Description

Esta skill define um protocolo de extração exaustiva e auditável de grafos de conhecimento a partir de texto-fonte. O objetivo é mapear entidades e relações com fidelidade ao texto, produzir JSON parseável e legível por humanos, e evitar truncamento silencioso por meio de um protocolo explícito de chunking e consolidação.

A completude é obrigatória dentro do escopo processado; quando o texto exceder a capacidade segura, a extração DEVE continuar por chunks rastreáveis, nunca por omissão silenciosa.

## Behavior

1. **Validar entrada e escopo (OBRIGATÓRIO)**:
   - Receber `source_text` ou referência clara ao texto.
   - Identificar a unidade de processamento: texto completo ou chunk informado.
   - SE o texto estiver ausente, solicitar o conteúdo ou arquivo.

2. **Definir critérios de extração (OBRIGATÓRIO)**:
   - **Entidade**: nome próprio, conceito nomeado, artefato, organização, pessoa, local, evento, processo ou termo operacional que participe de pelo menos uma relação ou seja definido de forma relevante no texto.
   - **Relação**: interação, dependência, pertencimento, causa, composição, comparação, responsabilidade ou vínculo explicitamente suportado pelo texto.
   - NUNCA inventar entidade, relação, atributo ou contexto não sustentado pelo texto.
   - SE uma relação for implícita mas sustentada por evidência textual próxima, incluir e marcar a evidência no `contexto_humano`.

3. **Executar extração em passagens (OBRIGATÓRIO)**:
   - Passagem 1: entidades principais.
   - Passagem 2: entidades de suporte/atributos conceituais relevantes.
   - Passagem 3: relações diretas.
   - Passagem 4: relações cruzadas e correferências.
   - Antes de finalizar, verificar se há entidade ou relação citada sem nó/aresta correspondente.

4. **Normalizar IDs e correferências (OBRIGATÓRIO)**:
   - IDs DEVEM ser únicos e estáveis dentro do artefato (`E1`, `E2`, ...).
   - SE correferência for clara ("empresa", "ela", sigla equivalente) → mesclar no mesmo `id` e registrar aliases no `contexto_humano`.
   - SE correferência for ambígua → NÃO mesclar; criar entidades separadas e adicionar relação `POSSIVEL_CORREFERENCIA` com evidência textual.

5. **Gerar saída canônica (OBRIGATÓRIO)**:
   - A resposta DEVE conter: (a) resumo humano breve; (b) bloco JSON parseável.
   - O JSON DEVE ser a fonte canônica de totais e estrutura.
   - Usar chaves: `meta`, `fonte`, `data_extracao`, `escopo`, `status`, `chunk`, `total_chunks`, `total_entidades`, `total_relacoes`, `entidades`, `id`, `nome`, `tipo`, `aliases`, `contexto_humano`, `relacoes`, `de`, `para`, `tipo`, `evidencia`.
   - Formato:

   ```markdown
   ## 📝 Resumo da Rede
   Resumo curto do ecossistema extraído. Os totais normativos estão em `meta`.

   ```json
   {
     "meta": {
       "fonte": "...",
       "data_extracao": "YYYY-MM-DD",
       "escopo": "texto-completo | chunk",
       "status": "complete | partial",
       "chunk": 1,
       "total_chunks": 1,
       "total_entidades": 0,
       "total_relacoes": 0
     },
     "entidades": [
       {
         "id": "E1",
         "nome": "Nome",
         "tipo": "Tipo",
         "aliases": ["..."],
         "contexto_humano": "Descrição sustentada pelo texto."
       }
     ],
     "relacoes": [
       {
         "de": "E1",
         "para": "E2",
         "tipo": "TIPO_DE_RELACAO",
         "contexto_humano": "Descrição do vínculo.",
         "evidencia": "Trecho curto ou localização no texto."
       }
     ]
   }
   ```
   ```

6. **Aplicar protocolo de chunking (OBRIGATÓRIO quando necessário)**:
   - SE o texto exceder capacidade segura para extração confiável em uma resposta, NÃO truncar silenciosamente.
   - Emitir chunk com `meta.status="partial"`, `meta.chunk=N`, `meta.total_chunks` conhecido ou `"unknown"`.
   - Finalizar a resposta do chunk parcial com uma linha de controle fora do JSON: `CONTINUA: chunk N+1`.
   - O último chunk DEVE ter `meta.status="complete"` e incluir totais consolidados do escopo processado; SE a consolidação cruzada não for possível na sessão, declarar `meta.consolidacao="pendente"` e fornecer instrução objetiva de merge.
   - PROIBIDO usar `...`, `etc.`, `// restante` ou omitir itens.

7. **Validar integridade antes de entregar (OBRIGATÓRIO)**:
   - `meta.total_entidades` DEVE ser igual ao comprimento de `entidades`.
   - `meta.total_relacoes` DEVE ser igual ao comprimento de `relacoes`.
   - Toda relação DEVE apontar para `id` existente em `entidades`.
   - JSON DEVE ser sintaticamente válido.

## Error Handling

| Condição | Sinal | Ação obrigatória | Anti-pattern | Recuperação |
|---|---|---|---|---|
| Texto ausente | Sem `source_text`/arquivo | Solicitar texto ou caminho do arquivo | Extrair de suposições | Aguardar fonte |
| Texto longo demais | Risco de truncamento/incompletude | Ativar chunking com `status=partial` e `CONTINUA` | Truncar silenciosamente ou resumir | Continuar em chunks até `complete` |
| Correferência ambígua | Mesmo nome/apelido pode ser entidades diferentes | Criar entidades separadas + `POSSIVEL_CORREFERENCIA` | Mesclar sem evidência | Registrar evidência e ambiguidade |
| Relação sem suporte textual | Vínculo inferido sem base | Não incluir relação; ou incluir só com evidência explícita e marcação cautelosa | Inventar relação "provável" | Omitir e registrar limite no resumo |
| JSON inválido ou contagem divergente | Parse falha ou totais não batem | Corrigir antes de entregar | Entregar JSON quebrado | Recalcular totais e validar referências |
| Entidade órfã relevante | Conceito definido mas sem relação | Incluir entidade se relevante e declarar ausência de relação no contexto | Criar relação artificial | Manter nó com contexto fiel |