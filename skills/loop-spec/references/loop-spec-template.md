---
nome: "<nome-legivel>"
slug: "<slug-kebab-case>"
categoria: "<Avaliacao|Cobertura|Refatoracao|Performance|Multi-agente|Outro>"
gatilho: "<manual|agendado|evento>"
base_teorica: "<opcional>"
versao: "0.1.0"
executor_preferido: "in_session_guided"
executor_futuro: "nao_planejado"
sem_progresso_n: 2
caminho_estado: "docs/loops/.state/<slug-kebab-case>.state.md"
teto_voltas: 30
teto_custo_opcional: "<ex.: max 5 USD ou N turnos>"
aprovacao_humana_antes:
  - "<acoes irreversiveis / producao / financeiras / externas>"
---

# <Nome legível do loop>

## Descrição
<1–2 frases: o que o loop faz.>

## Use quando
<Situacao concreta.>

## Entradas (opcional)
<Omitir esta secao se o loop for autonomo. Se houver, listar entradas e padroes.>

## Meta
<Estado final concreto.> Verificavel? <sim (numero/comando) | nao (endurecer em Verificacao)>.

## Verificacao (o check que manda)
A cada volta, **rode o check externo** e **registre a evidencia** conforme `references/loop-spec-conventions.md §5` (`evidencia_minima_ref: loop-spec-conventions.md#5@1.0`). O avaliador nao infere sucesso sem essa evidencia. Evidencias e o registro do `LoopGate v1` ficam no **state primário** (`caminho_estado`); relatorios/F_SYN podem referenciar via `file://`, mas **nao** duplicam o `LoopGate v1` como fonte da verdade.

- **Check:** `<comando deterministico>` (ou criterio endurecido se juiz-LLM: rubrica congelada + separacao gerador/avaliador + quebra de simetria de contexto)
- **Pronto =** <condicao lida da saida>
- **evidencia_minima_ref:** `loop-spec-conventions.md#5@1.0` (e tipos A/B/C aplicaveis)

### Avaliacao nao deterministica (se aplicavel)
- **Rubrica congelada (versao):** <ex.: v1, data>.
- **Papeis:** gerador != avaliador (sessao/modelo ou pessoa diferente); nao compartilhar historico do gerador com o avaliador.
- **Evidencia registrada:** registrar prompt/contexto relevante sem expor dados proibidos; se houver seed/config, registrar referencia; registrar decisao do avaliador e criterio aplicado conforme §5 (transversal).

## Passos da volta
1. Ler estado/baseline em `<caminho_estado>`.
2. Fotografar baseline comparavel (se ainda nao existir).
3. Escolher **uma** mudanca de maior impacto (pior primeiro).
4. Aplicar a mudanca (delegar a especialista quando aplicavel).
5. Rodar o check e registrar evidencia (P5).
6. Preencher/atualizar **`LoopGate v1`** no state (ver `loop-spec-conventions.md §5.2`) antes de declarar sucesso.
7. Manter so se nada regrediu; senao reverter.
8. Atualizar estado (iteracao, ganhos, sem_progresso_count, registro do LoopGate).

## Estados de parada
- **sucesso:** <condicao lida do check> **e** `LoopGate v1: OK (G1–G4)` registrado no state com evidencias verificaveis.
- **sem-progresso:** `sem_progresso_n` voltas consecutivas sem **ganho mensuravel**. Definir ganho mensuravel = <ex.: delta no numero do check, saida do comando acima de limiar, ou artefato comparavel>; registrar baseline em `caminho_estado`.
- **bloqueado:** <quando pedir ajuda humana>.
- **esgotado:** atingiu `teto_voltas` (ou teto de custo). **Erro/budget estourado NUNCA e sucesso.**

## Guardrails
- Teto de voltas: `teto_voltas`.
- Aprovacao humana antes de: <lista do frontmatter>.
- Uma mudanca por volta; nunca declarar sucesso sem evidencia do check e sem `LoopGate v1: OK`.

## Memoria / estado
- Caminho: `<caminho_estado>`.
- Campos minimos sugeridos: `iteracao_atual`, `baseline`, `ultimo_check_resumo`, `sem_progresso_count`, `decisoes_recentes`.

## Sub-loops (opcional)
<Omitir se nao houver. Listar `<outro>-loop.md` na mesma pasta, ordem, teto multiplicativo, sem ciclos.>

## Por que funciona
<Ligar cada decisao de desenho ao modo de falha evitado (reward hacking, autoengano, deriva, etc.).>

## Como acionar
### Voltas guiadas (Orchestrator, OpenCode)
O Orchestrator conduz voltas sequenciais seguindo “Passos da volta”, registrando evidencia a cada volta e parando apenas nos estados acima. Nao ha comando `/goal` obrigatorio no runtime; o controle e o protocolo deste documento.

Prompt modelo por volta (adaptar):
> “Volta do loop `<slug>`. Leia estado em `<caminho_estado>`. Execute um passo de maior impacto. Rode o check: `<comando>`. Registre evidencia. Se Pronto =…, declare sucesso. Se sem-progresso >= limite, declare sem-progresso. Teto de voltas respeitado.”

### Ralph (fase 2)
Nao disponivel automaticamente nesta fase ate existir `scripts/ralph-loop/` portavel e politica `ralph-executor-policy.md`. Ate la, usar apenas voltas guiadas ou execucao manual documentada.

**Criterio para revisitar fase 2 (preencher quando `executor_futuro != nao_planejado`):** revisar Ralph se (a) `teto_voltas` for insuficiente de forma recorrente, (b) custo/tempo de voltas guiadas exceder o viavel para o mantenedor, ou (c) houver necessidade de contexto fresco entre muitas iteracoes. Antes de migrar, exigir: doc estavel (F2 ok), sandbox definido, teto e aprovacao humana documentados.

## Evidencia e registro
- Registrar em cada volta no **state primário** (`caminho_estado`): comando, resumo da saida (ou trecho), decisao (manter/reverter), timestamp/log e `LoopGate v1` quando aplicavel.
- Referencias no relatorio final/F_SYN com links `file://` quando aplicavel; **não** duplicar o `LoopGate v1` como verdade fora do state.

## Metricas de saude
- Formula: <ex.: mudancas_aceitas / voltas_executadas>. Registrar tambem falhas/voltas e motivos de parada.
