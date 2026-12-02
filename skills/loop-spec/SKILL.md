---
name: loop-spec
type: skill
version: 0.1.0
tags:
  - loop
  - spec
  - iteracao
  - governance
  - opencode
description: >
  Conduz entrevista guiada e produz a especificacao de um loop iterativo em
  docs/loops/<slug>-loop.md (padrao Loop Library adaptado ao OpenCode), com
  endurecimento anti-reward-hacking, estados de parada, guardrails, memoria em disco
  e protocolo de voltas guiadas. NAO executa o loop nem roda Ralph automaticamente.
  Use quando o usuario pedir para "especificar um loop", "criar <slug>-loop.md",
  "documentar loop iterativo", "loop que roda ate X" (apos triagem), "padronizar
  automacao iterativa" ou antes de execucoes iterativas longas. NAO use para executar
  o loop, para gerar slides ou para tarefas sem iteracao real (use prompt agendado).
---

# loop-spec (Estagio S)

Esta skill **escreve a especificacao** de um loop iterativo. Nao executa o loop. O artefato principal e `docs/loops/<slug>-loop.md`, seguindo `references/loop-spec-conventions.md` no repositorio do orchestrator (ou as convencoes equivalentes no projeto-alvo).

## Principio
Habilidade central: o **check externo que decide o fim**. Se nenhuma evidencia nova muda a proxima acao, nao e loop (prompt agendado).

## Fluxo

### Fase 0 — Triagem
Pergunte: "o resultado de cada volta muda a proxima acao?"
- Nao: responder com **prompt agendado** simples e encerrar (nao criar spec de loop).
- Sim: seguir.

### Fase 1 — Entrevista (uma pergunta por vez)
Cobrir: meta concreta, verificabilidade (numero/comando vs juizo), **check externo** (comando/criterio), gatilho, estados de parada (sucesso/sem-progresso/bloqueado/esgotado), skills/sub-loops envolvidos, memoria/estado em disco (`docs/loops/.state/...` ou declarado), guardrails (teto de voltas/custo, aprovacao humana antes de irreversivel/prod/financeiro/externo). Entradas sao opcionais.

### Fase 2 — Endurecimento (obrigatorio antes de finalizar)
- Check externo; **nunca** parar por "achei bom". Evidencia registrada (comandos/saidas/caminhos).
- Se juiz-LLM: rubrica congelada + gerador separado do avaliador + quebra de simetria de contexto.
- Estados terminais nomeados; **erro ou budget estourado nunca e sucesso**.
- Uma mudanca por volta; baseline; pior primeiro.
- Skills nomeadas; sub-loops com teto multiplicativo e sem ciclos.
- Memoria em disco; guardrails reais; metrica de saude definida.
- Registrar no doc: `executor_preferido: in_session_guided` nesta fase (Ralph so fase 2).

### Fase 3 — Acionamento (dentro do doc)
- **Voltas guiadas (Orchestrator, OpenCode):** protocolo obrigatorio na secao "Como acionar". Definir volta, check, "Pronto =", teto, sem-progresso, onde registrar evidencia.
- **Ralph (fase 2):** indicar que nao esta disponivel automaticamente ate existir `scripts/ralph-loop/` portavel e politica; nao inventar comandos.

### Fase 3.5 — Local e comando wrapper (opcional)
- Salvar sempre em `docs/loops/<slug>-loop.md` no projeto-alvo (criar pasta se autorizado).
- Comando wrapper (`commands/loop-<slug>.md` ou similar) so se o runtime/projeto suportar; caso contrario, documentar apenas o arquivo de spec.

### Fase 4 — Escrita
Usar o gabarito em `references/loop-spec-template.md` (deste pacote) ou estrutura equivalente (ver `references/examples-cobertura.md` como exemplo mínimo). Preencher todas as secoes obrigatorias; "Entradas" so se houver.

## Saida esperada (ao usuario/orchestrator)
1. Caminho do arquivo criado/atualizado (com link `file://` quando possivel).
2. Resumo do checklist F2 (itens atendidos / lacunas).
3. Decisao de acionamento: voltas guiadas (agora) e observacao sobre Ralph (fase 2).
4. Metrica de saude a observar.

Se F0 reprovar: entregar prompt agendado e explicar por que nao e loop (nao criar spec).

## Nao fazer
- Nao executar o loop.
- Nao declarar sucesso sem evidencia de check externo.
- Nao sugerir Ralph como executavel nesta fase sem a infraestrutura da fase 2.
