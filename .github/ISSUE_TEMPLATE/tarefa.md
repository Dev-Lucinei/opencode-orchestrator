---
name: Tarefa / delegação
about: Trabalho com objetivo verificável e critérios de aceite (regra global Dev-Lucinei/planejamento#34)
title: "[tarefa] Escopo curto: ação ou objeto"
labels: []
assignees: ""
---

<!-- Título: [tipo] Escopo: ação, máx. 80 caracteres. Objetivo é resultado verificável, não atividade. -->
<!-- Tipos válidos do board (prefixo do título = Type): decisao, tarefa, proposta, investigacao, revisao, estudo. Ideia futura/pendência de aprovação: Status = Draft na Central, título limpo sem [draft], sem aviso DRAFT no corpo só por isso, sem label gate:aguardando-decisao salvo decisão nomeada, fora de fila de execução; adoção = Lucinei muda Status Draft → Backlog.
     Título bom: [tarefa] Curso_Python: corrigir 9 defeitos do python-avancado
     Título ruim: [TAMAKOSHI] coisas para fazer depois (autor não é tipo; ação vaga; sem escopo) -->
<!-- Codinomes: [TAMAKOSHI] [REMOTO] [LOCAL] [LUCINEI] [MUSE] — assinar título/corpo/comentários. -->
<!-- Não colar segredos, tokens, credenciais ou logs sensíveis. -->

## Para decisão
<!-- Resumo que o app Gerenciador carrega da última postagem (Lucinei, 2026-12-21): preencher os 5 campos curtos, conjunto até ~380 caracteres; detalhe fica abaixo da tag. Sem decisão pendente, escrever "nenhuma — motivo". -->
<!-- gerenciador:decisao -->
- **Contexto:** <objeto e estado em 1 frase curta>
- **Veredito:** <estado/veredito atual em 1 frase curta>
- **Decisão pendente:** <decisão nomeada do mantenedor, ou "nenhuma — motivo curto">
- **Opções:** <A: ação curta; B: ação curta — ou "nenhuma, só execução/auditoria">
- **Próximo passo:** <ação>. Dono: <nome>. Gatilho: <condição>.
<!-- /gerenciador:decisao -->

## Contexto
<!-- 2-5 linhas: objeto, estado atual insuficiente, gatilho. Links: PRs, issues, board, documentos. Estado atual relevante (branch/head/base, se aplicável). -->

## Objetivo
<!-- EXEMPLO preenchido (apagar ao usar): Objetivo bom: "Cobertura do Curso_Python de 74% para >=90%, só com testes novos em projects/testes/**". Objetivo ruim: "melhorar os testes" (sem número, sem escopo, não verificável). Aceite exemplo: 1. pytest --cov exit 0 e total >=90% na tabela do relatório. -->
<!-- Uma frase verificável. Ex.: "Reduzir de 71 para 0 os erros de lint em src/, sem alterar comportamento". -->

## Escopo
- Inclui:
- Não inclui:
- Arquivos permitidos (allowlist):
- Branch: · Base (SHA da master de partida):

## Aceite
<!-- Numerados e verificáveis. Cada um provado com comando + resultado esperado/exit code. -->
- [ ] 1. Critério verificável (comando + resultado esperado)
- [ ] 2. Critério verificável

## Decisões pendentes do mantenedor
- [ ]

## Stop de publicação
Sem push, sem PR, sem merge e sem comentário externo além do autorizado nesta issue. Merge é Classe C do mantenedor. Se a execução exigir sair da allowlist ou tomar decisão nova: parar, reportar e aguardar.

## Evidência exigida na entrega
- Status por critério de aceite, com comando executado e exit code
- Base/HEAD antes e depois, branch e diffstat por arquivo
- Testes: contagens e nomes de falhos/skipped; cobertura com evidência (mínimo 90%)
- Lacunas restantes declaradas
- Quem executa não audita: auditoria por agente diferente de quem publica/executa

## Prazo
<!-- Data ISO ou: sem prazo definido — motivo: <razão> -->

## Rastreabilidade
- Issue/PR/branch/commit-base: org/repo#número
