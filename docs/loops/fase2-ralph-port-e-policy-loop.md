---
nome: "Fase 2 — Port Ralph Loop + Política de Executor (guiado)"
slug: "fase2-ralph-port-e-policy"
categoria: "Refatoracao"
gatilho: "manual"
base_teorica: "loop iterativo guiado (Estágio S/E1) aplicado a trabalho de engenharia portável + documentação de política"
versao: "0.1.0"
executor_preferido: "in_session_guided"
executor_futuro: "ralph_shell_fase2"
sem_progresso_n: 2
caminho_estado: "docs/loops/.state/fase2-ralph-port-e-policy.state.md"
teto_voltas: 10
teto_custo_opcional: "até ~10 voltas guiadas; sem custo financeiro externo previsto"
aprovacao_humana_antes:
  - "mover/adaptar scripts que afetam execução (criação/edição em scripts/ralph-loop/* e scripts auxiliares relacionados)"
  - "criar/alterar references/ralph-executor-policy.md (define sandbox, teto, aprovação humana, registro de estado/terminal)"
  - "qualquer ação irreversível, destrutiva ou fora do escopo do repositório opencode-orchestrator"
  - "qualquer uso futuro de execução automática (Ralph/shell) só após política aprovada e scripts validados"
---

# Fase 2 — Port Ralph Loop + Política de Executor (guiado)

## Descrição
Loop iterativo guiado para executar a Fase 2 do acoplamento “loop + ralph-loop” no `opencode-orchestrator`: portar/adaptar materiais de `agents-ecosystem/tools/ralph-loop/*` para `scripts/ralph-loop/` (portável), criar `references/ralph-executor-policy.md` (sandbox, teto, aprovação humana, registro de estado/terminal) e operacionalizar/documentar voltas guiadas quando necessário. A execução é por voltas guiadas (protocolo do Orchestrator), não Ralph automático nesta fase.

## Use quando
- Houver necessidade de concluir a Fase 2 com mudanças rastreáveis em pequenos passos, cada passo verificado por checks externos.
- O trabalho envolver adaptação de scripts externos (origem em `../agents-ecosystem/tools/ralph-loop/`) para um layout portável em `opencode-orchestrator/scripts/ralph-loop/` sem introduzir dependências frágeis ao runtime Claude Code original.
- Precisar formalizar política de executor (`ralph-executor-policy.md`) antes de qualquer automação futura.

## Entradas
- Repositório de trabalho: `/home/lucinei/projetos/opencode-orchestrator` (raiz do projeto-alvo).
- Origem (referência de port): `/home/lucinei/projetos/agents-ecosystem/tools/ralph-loop/` contendo `setup-ralph-loop.sh` e `stop-hook.sh` (e, se útil, contexto em `/home/lucinei/projetos/agents-ecosystem/.skills_library/ralph-loop/` para entendimento de comportamento).
- Convenções: `references/loop-spec-conventions.md`.
- Template de loop (referência): `skills/loop-spec/references/loop-spec-template.md`.

## Meta
Estado final concreto e verificável:
1. Existe `scripts/ralph-loop/` em `opencode-orchestrator` com scripts portados/adaptados a partir de `agents-ecosystem/tools/ralph-loop/*`, com permissões executáveis apropriadas (`chmod +x` quando aplicável) e documentação inline mínima de uso/limites (comentários ou README local curto, se criado).
2. Existe `references/ralph-executor-policy.md` definindo: escopo (guiado vs futuro automatizado), sandbox/isolamento esperado, teto (voltas/execução), exigência de aprovação humana antes de ações sensíveis, e regras de registro de estado/terminal (incluindo proibição de declarar sucesso em erro/budget).
3. Há documentação operacional de voltas guiadas para esta fase (pode ser seção neste loop e/ou referência cruzada em `docs/`/`README.md` apenas se necessário; o mínimo verificável é que a spec do loop descreva o protocolo e os checks confirmem artefatos criados/alterados conforme planejado).
4. Checks externos definidos abaixo passam no estado final (com evidência registrada por volta).

Verificável? **sim** (presença de arquivos, permissões, `shellcheck`, `python3 scripts/lint_prompts.py --root . --verbose`, e checagens adicionais listadas em Verificação).

## Verificação (o check que manda)
A cada volta, **rode o check externo** e **registre a evidência** (comando + saída resumida ou trecho + decisão manter/reverter). Sucesso só é declarado com evidência desta seção.

### Checks concretos (executar na raiz `/home/lucinei/projetos/opencode-orchestrator`)
1. **Estrutura/arquivos esperados (pós-escopo da volta)** — adaptar a lista ao que a volta planejou; no fechamento da meta, validar ao menos:
   - `test -f scripts/ralph-loop/setup-ralph-loop.sh && echo OK`
   - `test -f scripts/ralph-loop/stop-hook.sh && echo OK`
   - `test -f references/ralph-executor-policy.md && echo OK`
   (Se forem adotados nomes diferentes por portabilidade, o doc da volta deve registrar o mapeamento e este check deve refletir os nomes reais.)
2. **Permissões executáveis** (para scripts shell portados):
   - `test -x scripts/ralph-loop/setup-ralph-loop.sh && echo OK`
   - `test -x scripts/ralph-loop/stop-hook.sh && echo OK`
3. **Shellcheck nos scripts novos/portados**:
   - `shellcheck -x scripts/ralph-loop/setup-ralph-loop.sh scripts/ralph-loop/stop-hook.sh`
   (Se houver mais scripts em `scripts/ralph-loop/*.sh`, incluir todos no comando ou rodar `shellcheck -x scripts/ralph-loop/*.sh` e registrar evidência.)
4. **Lint de prompts do repositório**:
   - `python3 scripts/lint_prompts.py --root . --verbose`
5. **(Opcional, recomendável) Shellcheck ampliado via Makefile** quando aplicável:
   - `make shellcheck` (observação: o alvo atual cobre `install/*.sh`, `scripts/githooks/*` e `scripts/ralph-loop/*.sh` em `SHELLCHECK_PATHS` do `Makefile`; use para varredura local ampla quando fizer sentido).

- **Pronto =** (todos verdadeiros no estado final):
  - Itens 1–2 com saída `OK` para os arquivos definidos como meta.
  - Item 3 retorna sem erros (exit 0).
  - Item 4 retorna sucesso (exit 0) conforme implementação atual do linter.
  - `references/ralph-executor-policy.md` existe e contém, no mínimo, seções/cabeçalhos que cobrem: **sandbox/isolamento**, **teto** (voltas/execução), **aprovação humana**, **registro de estado/terminal**, e declaração explícita de que **erro/budget/timeout não constituem sucesso**.

### Avaliação não determinística
Não aplicável (checks são comandos determinísticos e inspeção de presença/conteúdo mínimo via checklist acima). Se em alguma volta surgir revisão qualitativa de texto da política, registrar em `caminho_estado` a rubrica usada (lista de tópicos obrigatórios) e a evidência (trechos conferidos).

## Passos da volta
1. Ler estado/baseline em `docs/loops/.state/fase2-ralph-port-e-policy.state.md` (criar arquivo de estado na primeira volta se não existir, com campos mínimos).
2. Fotografar baseline comparável (ex.: listagem de `scripts/ralph-loop/` ausente/presente, `test -f references/ralph-executor-policy.md`, última saída conhecida de `shellcheck`/lint relevantes) e registrar em estado.
3. Escolher **uma** mudança de maior impacto (pior primeiro). Exemplos ordenáveis: (a) criar estrutura `scripts/ralph-loop/` e portar `setup-ralph-loop.sh` com adaptações mínimas e portáveis; (b) portar `stop-hook.sh` com adaptações mínimas e portáveis; (c) criar `references/ralph-executor-policy.md` com esqueleto completo; (d) ajustar permissões e rodar `shellcheck`; (e) documentar operacionalização de voltas guiadas (seção/ref) alinhada a `references/loop-spec-conventions.md`.
4. Aplicar a mudança (delegar a especialista quando aplicável: ex. edição de shell/Python/docs). **Antes de mover/adaptar scripts que afetam execução**, obter aprovação humana explícita na conversa (registrar em estado a aprovação).
5. Rodar os checks externos aplicáveis à volta (mínimo: os que validam a mudança) e registrar evidência (comandos, exit code/resumo, arquivos tocados).
6. Manter somente se não houver regressão nos checks já exigidos como estáveis; caso contrário, reverter a mudança da volta e registrar motivo.
7. Atualizar `docs/loops/.state/fase2-ralph-port-e-policy.state.md` (iteração, baseline/último resumo, `sem_progresso_count`, decisões recentes, aprovações humanas registradas).

## Estados de parada
- **sucesso:** todos os itens de “Pronto =” em Verificação são verdadeiros, com evidência registrada na última volta (e estado atualizado).
- **sem-progresso:** `sem_progresso_n = 2` voltas consecutivas **sem ganho mensurável**.  
  **Ganho mensurável (definição):** ao menos um dos itens ocorre na volta em relação ao baseline da janela: (i) novo arquivo alvo criado que antes não existia; (ii) check que falhava passa a passar (com evidência); (iii) redução objetiva de erros reportados por `shellcheck`/`lint_prompts.py` sobre os arquivos do escopo desta fase. Caso contrário, contar como sem ganho; ao atingir 2 consecutivas ⇒ estado `sem-progresso`.
- **bloqueado:** dependência externa (arquivo origem ausente em `agents-ecosystem`, ferramenta `shellcheck` indisponível e sem alternativa acordada, conflito de política não resolvido) ou necessidade de decisão humana não obtida após registro claro em estado; parar e relatar bloqueio com `file://` dos artefatos relevantes.
- **esgotado:** atingiu `teto_voltas = 10`. **Erro de comando, timeout ou estouro de budget/teto NUNCA é sucesso.**

## Guardrails
- Teto de voltas: `teto_voltas = 10`.
- Aprovação humana antes de: (a) mover/adaptar scripts que afetam execução (`scripts/ralph-loop/*` e scripts auxiliares), (b) criar/alterar `references/ralph-executor-policy.md`, (c) qualquer ação irreversível/destrutiva/fora do repo, (d) qualquer uso futuro de execução automática (Ralph/shell) fora do escopo desta spec.
- Uma mudança lógica por volta; não declarar sucesso sem evidência dos checks.
- Não versionar segredos/tokens em arquivos de estado ou docs; se estado precisar referenciar caminhos sensíveis, documentar decisão (preferir fora do git se aplicável) — registrar em `caminho_estado`.
- Manter portabilidade: evitar acoplar os scripts portados a caminhos/variáveis exclusivas de Claude Code sem documentar no policy/doc; adaptações devem ser explícitas e justificadas no estado/evidência da volta.

## Memória / estado
- Caminho: `docs/loops/.state/fase2-ralph-port-e-policy.state.md` (criar pasta `docs/loops/.state/` se não existir).
- Campos mínimos sugeridos (markdown livre ou estrutura simples): `iteracao_atual`, `baseline_resumo`, `ultimo_check_resumo`, `sem_progresso_count`, `decisoes_recentes` (lista), `aprovacoes_humanas` (data/assunto), `arquivos_tocados`, `proxima_acao_sugerida`.

## Sub-loops
Nenhum planejado. Se surgir necessidade (ex.: sub-loop dedicado só à política), criar `<outro>-loop.md` na mesma pasta, declarar teto multiplicativo e proibir ciclos; não aninhar sem registro.

## Por que funciona
- **Uma mudança por volta + check externo:** reduz mistura de causas e evita “sucesso” por autoavaliação.
- **Teto e sem-progresso numéricos:** evitam loops infinitos e trabalho improdutivo quando o caminho atual não rende ganho mensurável.
- **Aprovação humana explícita antes de scripts/política:** preserva controle em artefatos que afetam execução e regras de segurança (alinhado a guardrails do Orchestrator).
- **Evidência em arquivos/comandos:** torna o fechamento auditável e reutilizável em `F_SYN`/relatórios.

## Como acionar
### Voltas guiadas (Orchestrator, OpenCode)
O Orchestrator (ou operador guiado por este documento) executa voltas sequenciais:
1. Ler `caminho_estado`, aplicar Passos da volta, registrar evidência a cada check.
2. Nunca parar por “parece bom”; parar apenas em estados terminais acima.
3. Em falhas de comando: se `flaky/ambiente` suspeito, permitir retry controlado com diagnóstico registrado; se falha lógica, corrigir direcionado e evitar repetir a mesma tentativa sem mudança.

Prompt modelo por volta (adaptar):
> “Volta do loop `fase2-ralph-port-e-policy`. Leia estado em `docs/loops/.state/fase2-ralph-port-e-policy.state.md`. Escolha **uma** mudança de maior impacto do escopo (port scripts ralph-loop para `scripts/ralph-loop/`, ou criar/ajustar `references/ralph-executor-policy.md`, ou operacionalizar voltas guiadas). Antes de editar scripts que afetam execução ou a policy, peça e registre aprovação humana. Aplique a mudança, rode os checks externos aplicáveis (`shellcheck -x ...`, `python3 scripts/lint_prompts.py --root . --verbose` conforme aplicável), registre evidência e decisão (manter/reverter). Atualize estado. Declare sucesso só se ‘Pronto =’ for satisfeito com evidência.”

### Ralph (fase 2)
Não disponível automaticamente nesta fase. Usar apenas voltas guiadas até existir `scripts/ralph-loop/` portável **e** `references/ralph-executor-policy.md` aprovada e validada. Após isso, reavaliar adoção de execução automática somente com política vigente e aprovação explícita quando exigido.

**Critério para revisitar fase 2 (execução automática):** (a) `teto_voltas` insuficiente de forma recorrente para concluir etapas similares; (b) custo/tempo de voltas guiadas inviável para o mantenedor; (c) necessidade de contexto fresco entre muitas iterações. Pré-requisitos antes de migrar: doc estável, sandbox definido em policy, tetos e aprovação humana documentados, e scripts em `scripts/ralph-loop/` validados (`shellcheck`, revisão humana).

## Evidência e registro
- Por volta, registrar em `docs/loops/.state/fase2-ralph-port-e-policy.state.md` (ou arquivo de log citado nele): data/hora (opcional), iteração, comandos executados, resumo da saída (ou trecho), exit code/resultado, decisão (manter/reverter), arquivos tocados, aprovação humana (se houver).
- No relatório final (ex.: `F_SYN`), citar caminhos com links `file://` absolutos, por exemplo:  
  - `file:///home/lucinei/projetos/opencode-orchestrator/docs/loops/fase2-ralph-port-e-policy-loop.md`  
  - `file:///home/lucinei/projetos/opencode-orchestrator/references/ralph-executor-policy.md`  
  - `file:///home/lucinei/projetos/opencode-orchestrator/scripts/ralph-loop/setup-ralph-loop.sh`

## Métrica de saúde
- **Fórmula principal:** `mudancas_aceitas / voltas_executadas` (registrar contadores em estado).
- **Secundárias (registrar):** `voltas_com_reversao / voltas_executadas`, motivo de parada (`sucesso|sem-progresso|bloqueado|esgotado`), e número de aprovações humanas solicitadas/concedidas.
- Interpretação: tendência de quedas persistentes em `mudancas_aceitas/voltas_executadas` com checks estáveis sugere `sem-progresso` iminente; parar conforme regra e registrar diagnóstico.
