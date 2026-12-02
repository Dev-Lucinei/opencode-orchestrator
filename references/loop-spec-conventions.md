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
- Em cada volta: (1) ler estado/baseline, (2) escolher **uma** mudança de maior impacto (pior primeiro), (3) aplicar mudança (preferencialmente via subagente especializado quando houver), (4) **rodar o check externo** e **registrar evidência** conforme **§5 (Evidência mínima por tipo, `evidencia_minima_ref@versao`)**, (5) preencher/atualizar **`LoopGate v1` (§5.1)** no state antes de declarar sucesso, (6) manter só se não regrediu; senão reverter, (7) atualizar estado.
- **Parada:** apenas por estados terminais do doc. Nunca por “parece bom”.
- **Sem-progresso:** critério numérico no doc (ex.: 2 voltas consecutivas sem ganho mensurável no check).
- **Teto:** `teto_voltas` obrigatório; atingir teto ⇒ estado `esgotado` (não sucesso).
- **Falhas:** alinhar com taxonomia do orchestrator (D4 em `fsm-orchestrator.md`): `flaky/ambiente` permite retries controlados com diagnóstico; falha `lógica` exige correção direcionada e, em padrões repetidos, usar fluxos de diagnóstico já definidos (ex.: PSIO) conforme regras do orchestrator — não repetir a mesma tentativa cegamente.

## 5. Regras de evidência e P5 (evidência mínima por tipo)
**`versao_evidencia`: `1.0`** (última atualização: 2026-02-17). Consumidores (template de loop, `ralph-executor-policy.md`, loops concretos) devem referenciar esta seção e declarar `evidencia_minima_ref: loop-spec-conventions.md#5@1.0` (ou equivalente) na spec do loop quando aplicável.

**Regra de bump (manual, obrigatória em mudança semântica):** ao alterar esta seção (tipos A/B/C, regras transversais, `LoopGate v1`/G1–G4/âncoras em §5.2), **incrementar `versao_evidencia`** (ex.: `1.0` → `1.1`), atualizar `evidencia_minima_ref@...` em consumidores (`skills/loop-spec/references/loop-spec-template.md`, `references/ralph-executor-policy.md`, specs de loops concretos em `docs/loops/`) e registrar o ajuste no estado/retro quando aplicável (checklist curto). **Mudança só editorial/clareza** (sem alterar semântica de tipos, G1–G4 ou regras transversais) **não exige bump**; se fizer, documente no registro do ciclo/retro.

### 5.1 Evidência mínima por tipo (obrigatória)
- **Evidência verificável:** comando + saída relevante (ou caminho de artefato). Resumos sem lastro são insuficientes para declarar `sucesso`.
- **No relatório final (`F_SYN` do orchestrator):** citar caminhos com `file://` quando referenciar arquivos do workspace.
- **Proibições transversais (P5):** não registrar segredos/tokens em estado ou evidência; usar timeouts conforme runtime; se evidência não reproduzível, marcar `[evidencia_externa]` e descrever fonte/ID.
- **Se check não determinístico (raro):** definir rubrica congelada e processo de avaliação (separação gerador/avaliador) — tratar como caso especial, registrar limitações.

**Tipos (mínimo):**
- **A — shell/scripts** (`scripts/ralph-loop/*.sh`, hooks, utilitários shell): registrar comandos exatos + `cwd`, `exit_code`, saída resumida/sanitizada (ou caminho do log); listar arquivos tocados e intenção; se mudança afeta execução, registrar aprovação humana quando exigida. Para validações de estilo, incluir comando (ex.: `shellcheck -x ...`) e resultado (“sem erros” ou resumo).
- **B — docs loop/policy** (`docs/loops/*.md`, `references/ralph-executor-policy.md`, `references/loop-spec-conventions.md`, etc.): registrar arquivos tocados + objetivo; validar seções/campos obrigatórios conferidos (listar bullets); verificar consistência cruzada de links/paths citados quando possível (ex.: `test -f`/`ls`) e registrar resultado; se houver lint de prompts, registrar `python3 scripts/lint_prompts.py --root . --verbose` (exit + contagem/resumo).
- **C — tooling/Makefile** (`Makefile`, scripts de validação): registrar comando alvo exato (ex.: `make shellcheck`) + `cwd` + `exit_code` + trecho-chave que prove escopo (paths cobertos, contagem). Se alterou o Makefile, resumir o que mudou e impacto.
- **Transversal:** ao declarar sucesso em loop guiado, o estado deve conter evidência suficiente para o tipo aplicado (ver §5.2). “Definição de done” da evidência: deve ser possível a um revisor localizar a prova em ≤2 cliques/grep a partir do registro (paths/trechos/campos citados).

### 5.2 LoopGate v1 (P3) — gate antes de declarar sucesso do ciclo/volta
**Nome/escopo:** `LoopGate v1` (não usar “GateOrchestrator”). Valida o **ciclo/volta de loop guiado** antes de registrar estado terminal `sucesso` no `caminho_estado` (e antes do Orchestrator declarar sucesso no `F_SYN` para esse ciclo). **Não substitui** R1–R11 do contrato de resumo de subagente; se aplicado a resumos, deve ser declarado explicitamente como complemento (decisão do fluxo).

**Local primário:** seção dedicada no arquivo de estado (`docs/loops/.state/<slug>.state.md`), ex.: `## LoopGate v1`. **Fonte da verdade:** `LoopGate v1` deve existir apenas no **state primário** como fonte da verdade; relatórios da volta, `F_SYN` e demais docs podem referenciar via `file://` (ou caminho), mas **não** devem duplicar a linha/registro como verdade. Secundário apenas como referência apontando para o state.

**Formato canônico (linha/registro):**
- `LoopGate v1: OK (G1–G4) — evidencia_minima_ref: loop-spec-conventions.md#5@1.0 — evidencia: <refs verificáveis (cmd/exit/paths/file:///campos)> — acao: n/a`
- `LoopGate v1: FAIL (G1–G4) — evidencia_minima_ref: loop-spec-conventions.md#5@1.0 — evidencia: <o que faltou/falhou> — acao: <ação corretiva obrigatória (próximo passo concreto)>`

**Mini-gramática (v1, sugestão informativa):** campos obrigatórios na linha (na ordem lógica recomendada): `LoopGate v1: <OK|FAIL> (G1–G4) — evidencia_minima_ref: <ref@versao> — evidencia: <texto> — acao: <texto>`. Regras: `OK` exige `acao: n/a`; `FAIL` exige `acao` não vazia (passo concreto). Tratamento de multiline: **recomendado em linha única**; se necessário quebrar linha, indentar a continuidade e manter os rótulos `evidencia:` / `acao:` identificáveis (os separadores `—` fora de trechos citados no registro). Regex sugerido (informativo, não normativa): `^LoopGate v1: (OK|FAIL) \(G1–G4\) — evidencia_minima_ref: .+ — evidencia: .+ — acao: .+$` (pode falhar com multiline; valide manualmente em caso de dúvida).

Regras:
- Escrever **antes** de registrar `sucesso`. Em `FAIL`, `acao` é obrigatória e não vazia; o estado do ciclo **não** pode ser `sucesso`.
- Evidência deve ser verificável e seguir P5 (sem segredos). Se não reproduzível, usar `[evidencia_externa]` com fonte/ID.

**G1–G4 (âncora v1, ajustar por loop se necessário e registrar em `decisoes_recentes`):**
- **G1:** check externo definido no loop foi executado (comando/checagem citada) e resultado registrado.
- **G2:** evidência registrada conforme `evidencia_minima_ref` do(s) tipo(s) aplicados (A/B/C), sem segredos, com ponteiros/localização claros.
- **G3:** estados/guardas respeitados — sem declarar sucesso em erro de comando/timeout/teto estourado; `sem_progresso`/`bloqueado`/`esgotado` coerentes com o doc.
- **G4:** aprovações humanas exigidas registradas (ou `N/A` com justificativa curta).

Ao ajustar G1–G4 semanticamente para um loop específico, registrar em `decisoes_recentes` do state o ajuste e, de preferência, a chave de rastreabilidade `loopgate_ganchors: v1+adjust:<slug-do-loop>` (ou equivalente documentado no próprio state).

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
