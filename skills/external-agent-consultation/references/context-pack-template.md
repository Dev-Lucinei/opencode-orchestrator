# Template — Pacote de Contexto para Agente Externo (Nexus/Gemini)

> Usar antes de consulta externa. Conteúdo factual, read-only, sanitizado (sem segredos/tokens/dados sensíveis). O agente externo NÃO tem acesso ao repo/shell.

## 1) Objetivo (1 tema)
- Objetivo:
- Pergunta (1-3):
- Resultado esperado (análise / proposta normativa / plano / diagnóstico):

## 2) Arquitetura local relevante (holístico)
- Sistema/repo:
- Orchestrator e fluxo: `F_IN -> F_CTX -> F_PLAN -> F_ROUTE -> F_EXEC -> F_VAL -> F_SYN` (ou etapa aplicável)
- Agentes/subagentes envolvidos:
- Skills envolvidas:
- Regras de autonomia: A/B executa; C exige decisão humana (push/destrutivo/SoT-gate/ambiguidade crítica)

## 3) Contratos/SoTs locais (atômico)
- Artefatos canônicos (paths):
- Schemas/campos relevantes (ex.: FM=`ID,Categoria,Item,Evidência(file:/cmd:),Status`; IM=`id,categoria,item,status,evidencia(path#Lnn[@simbolo]),call,test,ausencia,revisor,revisor_status,decisao`):
- Regras: “erro/pré-condição nunca é sucesso”; check externo + evidência verificável > resumo narrativo; não usar “payload” para artefatos do repo.

## 4) Estado atual verificável
- Comandos executados + exit code:
- `open_gaps`/resultado de audit:
- Arquivos/linhas/commit relevantes:
- Evidência (paths):

## 5) Limites / o que NÃO assumir
- Sem acesso a repo/shell/FS local.
- Não inventar arquivos, campos, hashes, resultados de comando.
- Consulta externa é `informativo|hipotese` até validação local.

## 6) Formato de resposta pedido
- Responder em formato Nexus v3.1 (se aplicável) ou formato solicitado.
- Separar fatos vs hipóteses; citar quais campos/arquivos locais seriam afetados.
- Não propor campos YAML novos no repo nem usar “payload” para artefatos do repo.
