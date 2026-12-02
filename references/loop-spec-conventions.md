# Convenções de Loops Iterativos (Estágio S / loop-spec)

> SoT para especificação e governança de loops iterativos no ecossistema OpenCode Orchestrator.  
> Escopo desta convenção: **especificação (Estágio S)** e protocolo de **voltas guiadas** (fase operacional futura). Execução automatizada longa via Ralph é **fase 2** (pendente de `scripts/ralph-loop/` portável e política dedicada).

## 0. Precedência (fonte da verdade)
Em caso de conflito entre artefatos de loop-spec:
- **`references/loop-spec-conventions.md`** (este arquivo) prevalece para **estrutura, regras e critérios** da spec.
- **`skills/loop-spec/SKILL.md`** orienta o **comportamento da skill/agente** ao conduzir F0–F4 (entrevista e endurecimento).
- **`skills/loop-spec/references/loop-spec-template.md`** é **esqueleto copiável**; deve ser ajustado ao projeto, mas não pode violar este documento.

## 1. Objetivo
Padronizar artefatos de loop iterativo para evitar “loop theater”: exigir triagem (F0), meta verificável, check externo, evidência registrada, estados terminais, guardrails, memória em disco e métrica de saúde. A spec é um artefato versionável em `docs/loops/`.

## 2. Localização canônica (projeto-alvo)
- **Spec do loop:** `docs/loops/<slug>-loop.md` (no repositório/projeto onde o loop será executado).
- **Estado do loop (sugestão):** `docs/loops/.state/<slug>.state.md` (ou caminho declarado no frontmatter da spec). Não versionar segredos/tokens. Se o estado contiver dados sensíveis, documentar e preferir fora do git (decisão do mantenedor do projeto-alvo).
- **Slug:** `kebab-case`, descritivo (ex.: `cobertura-auth`, `lint-fix-iterativo`).

O Orchestrator deve referenciar arquivos com links clicáveis no chat quando aplicável: `[<slug>-loop.md](file:///caminho/absoluto/docs/loops/<slug>-loop.md)`.

## 3. Estrutura mínima do `<slug>-loop.md`
A spec deve conter (quase todas obrigatórias; “Entradas” é opcional):

- Frontmatter (YAML) sugerido:
  - `nome`, `slug`, `categoria`, `gatilho` (`manual|agendado|evento`), `base_teorica` (opcional), `versao`, `executor_preferido` (`in_session_guided|ralph_shell_fase2`), `caminho_estado`, `teto_voltas` (inteiro), `teto_custo_opcional` (texto livre), `aprovacao_humana_antes` (lista).
- Seções:
  - `# <Nome legível>`
  - `## Descrição`
  - `## Use quando`
  - `## Entradas` (opcional; omitir se autônomo)
  - `## Meta` (estado final concreto + verificável?)
  - `## Verificação (o check que manda)` — check externo; “Pronto = …” lido dessa evidência.
  - `## Passos da volta` (inclui baseline, “uma mudança por volta”, registro em estado)
  - `## Estados de parada` — obrigatórios: `sucesso`, `sem-progresso` (critério explícito), `bloqueado`, `esgotado`. **Erro ou budget estourado NUNCA é sucesso.**
  - `## Guardrails` — teto de voltas/custo, aprovação humana antes de irreversível/prod/financeiro/externo.
  - `## Memória / estado` — onde vive e formato mínimo.
  - `## Sub-loops` (opcional) — nome do doc na mesma pasta, teto multiplicativo, proibição de ciclos.
  - `## Por que funciona` (ligação a decisões de endurecimento)
  - `## Como acionar` — subseção **“Voltas guiadas (Orchestrator, OpenCode)”** obrigatória nesta fase; subseção **“Ralph (fase 2)”** pode estar como “não disponível ainda” se aplicável.
  - `## Evidência e registro` — como registrar saída de cada check (caminho de arquivo, formato, o que colar no relatório).
  - `## Métrica de saúde` — ex.: `mudanças aceitas / voltas` ou `custo estimado / mudanças aceitas` (definir fórmula observável).

## 4. Protocolo de voltas guiadas (Estágio E1 — definição para fase 2 operacional; regra de spec agora)
Este protocolo é o substituto do `/goal` do ecossistema Claude quando não houver comando equivalente no runtime:

- O Orchestrator (ou operador guiado pelo doc) executa **voltas** sequenciais.
- Em cada volta: (1) ler estado/baseline, (2) escolher **uma** mudança de maior impacto (pior primeiro), (3) aplicar mudança (preferencialmente via subagente especializado quando houver), (4) **rodar o check externo** e **registrar evidência** (saída colada no relatório da volta e/ou gravada em arquivo apontado por `caminho_estado`), (5) manter só se não regrediu; senão reverter, (6) atualizar estado.
- **Parada:** apenas por estados terminais do doc. Nunca por “parece bom”.
- **Sem-progresso:** critério numérico no doc (ex.: 2 voltas consecutivas sem ganho mensurável no check).
- **Teto:** `teto_voltas` obrigatório; atingir teto ⇒ estado `esgotado` (não sucesso).
- **Falhas:** alinhar com taxonomia do orchestrator (D4 em `fsm-orchestrator.md`): `flaky/ambiente` permite retries controlados com diagnóstico; falha `lógica` exige correção direcionada e, em padrões repetidos, usar fluxos de diagnóstico já definidos (ex.: PSIO) conforme regras do orchestrator — não repetir a mesma tentativa cegamente.

## 5. Regras de evidência
- Evidência deve ser **verificável**: comando + saída relevante (ou caminho de artefato). Resumos sem lastro são insuficientes para declarar `sucesso`.
- No relatório final (`F_SYN` do orchestrator), citar caminhos com `file://` quando referenciar arquivos do workspace.
- Se o check for não determinístico (raro), o doc deve definir rubrica congelada e processo de avaliação (separação gerador/avaliador) — tratar como caso especial e registrar limitações.

## 6. Relação com o Orchestrator (FSM)
- Demandas candidatas a loop iterativo: tratar **Estágio S** (esta convenção + skill `loop-spec`) antes de `F_EXEC` prolongado.
- A spec aprovada não autoriza, por si só, ações Classe C (push, destrutivo, mudanças em prod, etc.); esses gates continuam valendo.
- Execução automatizada longa (**Ralph/shell**) é **fase 2**: requer política `ralph-executor-policy.md` (a criar), scripts portáveis em `scripts/ralph-loop/` (a criar/adaptar) e aprovação explícita quando aplicável.

## 7. Anti-padrões (proibidos)
- Loop sem check externo.
- Parar por autoavaliação do agente.
- Declarar sucesso em erro de comando, timeout ou teto estourado.
- Sub-loops com ciclo (A chama B chama A).
- Estado em disco contendo segredos em texto plano sem justificativa e proteção documentada.

## 8. Referências
- Skill de apoio: `skills/loop-spec/SKILL.md` (neste repositório, quando instalada).
- FSM e guardas: `references/fsm-orchestrator.md`, `references/autonomia-e-estados.md`, `references/delegacao-e-board.md`.
