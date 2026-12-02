# Política do Executor Ralph (fase 2 — portabilidade)

> Documento de política para execução iterativa estilo “Ralph” no ecossistema OpenCode Orchestrator.  
> Convenções gerais de loops: [`loop-spec-conventions.md`](loop-spec-conventions.md). Scripts portados (referência): `scripts/ralph-loop/setup-ralph-loop.sh`, `scripts/ralph-loop/stop-hook.sh`.  
> **Estado atual:** execução **automatizada** completa depende de integração com o runtime (hook/stop do Orchestrator/OpenCode). Até lá, o uso predominante é **voltas guiadas** conforme specs em `docs/loops/`.

## 1. Escopo
- **Guiado (recomendado agora):** o Orchestrator conduz voltas lendo `docs/loops/<slug>-loop.md` e o estado em `docs/loops/.state/<slug>.state.md`, aplicando checks externos e parando em estados terminais. Os scripts em `scripts/ralph-loop/` podem ser usados como apoio para inicializar estado/formatos, **sem** assumir que o stop hook do Claude Code funciona nativamente.
- **Automatizado (futuro):** execução em laço com runner/hook integrado ao runtime, usando o arquivo de estado definido abaixo. Só após esta política aprovada, scripts validados (`shellcheck`) e sandbox/tetos explícitos.

## 2. Sandbox e isolamento
- Executar mudanças de código/scripts em **workspace isolado** quando possível (ex.: worktree/clone dedicado) para loops que alteram arquivos do projeto.
- Não rodar comandos destrutivos fora do escopo do repositório/projeto definido na spec do loop.
- Não gravar segredos em arquivos de estado (`*.state.md`, `*.local.md`) nem em logs versionados; se necessário referenciar caminhos sensíveis, documentar decisão e preferir artefatos ignorados pelo git quando aplicável.
- Scripts portados devem ser revisados (`shellcheck`) antes de uso em automação; adaptações de portabilidade devem ser registradas (comentários ou histórico de commits).

## 3. Teto (voltas / execução / custo)
- Toda spec de loop deve declarar **`teto_voltas`** (obrigatório) e, quando aplicável, **teto de custo/tempo** em texto.
- Em execução guiada, o Orchestrator encerra em `esgotado` ao atingir o teto **sem** declarar sucesso.
- Em execução automatizada futura, o runner deve impor o mesmo teto lido do estado e encerrar com estado terminal registrado (não sucesso por estouro).
- Recomenda-se começar com tetos conservadores (ex.: 5–15 voltas) até haver evidência de estabilidade do check e do processo.

## 4. Aprovação humana
Exigir aprovação humana explícita (registrada na conversa e/ou em `caminho_estado`) antes de:
- mover/adaptar scripts que afetam execução (`scripts/ralph-loop/*` e afins);
- criar/alterar esta política ou outras políticas de executor;
- ações irreversíveis, destrutivas, mudanças em produção, dados sensíveis ou fora do escopo do repo;
- habilitar qualquer modo automatizado que reexecute comandos automaticamente sem supervisão aprovada.

A ausência de aprovação registrada **bloqueia** o avanço dessas etapas (estado `bloqueado` ou pausa).

## 5. Registro de estado e terminal
- **Arquivo de estado:** caminho definido na spec do loop (ex.: `docs/loops/.state/<slug>.state.md`). Para scripts portados, o padrão legado pode ser `.claude/ralph-loop.local.md` com override via `RALPH_STATE_FILE`; a spec do loop deve declarar o caminho canônico usado.
- **Campos mínimos recomendados:** `iteracao_atual`, `baseline_resumo`, `ultimo_check_resumo`, `sem_progresso_count`, `decisoes_recentes`, `aprovacoes_humanas`, `arquivos_tocados`, `proxima_acao_sugerida` (conforme `loop-spec-conventions.md`).
- **Estados terminais** (sempre explícitos): `sucesso`, `sem-progresso`, `bloqueado`, `esgotado`. O registro deve indicar qual estado foi atingido e a evidência (comandos, saídas resumidas, caminhos `file://`).
- **Evidência (P5) e gate (P3):** registrar evidência conforme `references/loop-spec-conventions.md §5` (`evidencia_minima_ref@versao` e regra de bump) e, em voltas guiadas, preencher `LoopGate v1` (§5.2) no **state primário** antes de declarar `sucesso`. Relatórios/F_SYN podem referenciar via `file://`, mas **não** devem duplicar o registro do `LoopGate v1` como fonte da verdade (ver `loop-spec-conventions.md §5.2`).
- **Proibição absoluta:** **erro de comando, falha de ferramenta, timeout, estouro de teto (voltas/custo/tempo) NUNCA constituem sucesso.** Declarar sucesso exige evidência do check externo definido na spec, registrada e coerente com `LoopGate v1: OK` quando aplicável.

## 6. Relação com voltas guiadas e com `scripts/ralph-loop/`
- `setup-ralph-loop.sh`: inicializa/atualiza estado em Markdown com frontmatter YAML contendo ao menos `active`, `iteration`, `session_id`, `max_iterations`, `completion_promise`, `started_at` e o prompt no corpo. Respeita `RALPH_STATE_FILE` quando definido (default `.claude/ralph-loop.local.md`). Não substitui o julgamento humano sobre manter/reverter mudanças.
- **Campo `session_id` (contrato):** preenchido a partir de `CLAUDE_CODE_SESSION_ID` quando a variável existe no ambiente; caso contrário fica vazio (`""`). `stop-hook.sh` só aplica isolamento por sessão se **ambos** `session_id` (no estado) e `session_id` (no `HOOK_INPUT`) estiverem presentes e iguais; se ausentes, o comportamento legado pode prosseguir conforme o script. Em voltas guiadas manuais, `session_id` pode ser ignorado ou deixado vazio — documentar no estado se for usado para rastreio.
- **Contrato de `HOOK_INPUT`/transcript (referência Claude Code):** `stop-hook.sh` espera JSON no stdin com pelo menos `transcript_path` (caminho para arquivo JSONL). O transcript é lido como linhas JSON; são consideradas mensagens com `"role":"assistant"` e o texto é extraído de blocos `content` do tipo `text` (últimos ~100 blocos de assistente inspecionados). Requer `jq` e `perl` (para extrair `<promise>…</promise>`). Em runtimes OpenCode ou outros, esse contrato **não é garantido**; adapte o hook ou use apenas `setup-ralph-loop.sh` + protocolo de voltas guiadas.
- **Teste de fumaça offline (recomendado antes de automação):** com `RALPH_STATE_FILE` apontando para arquivo temporário, rodar `setup-ralph-loop.sh "prompt de teste" --max-iterations 1 --completion-promise "DONE"` e verificar presença de frontmatter e campos `iteration: 1`, `max_iterations: 1`, `completion_promise: "DONE"` (ou `null`). Exemplo rápido: `RALPH_STATE_FILE=$(mktemp) bash scripts/ralph-loop/setup-ralph-loop.sh "teste" --max-iterations 1 --completion-promise "DONE" && head -30 "$RALPH_STATE_FILE"`.
- `stop-hook.sh`: lógica inspirada no ecossistema Claude Code. Em runtimes OpenCode, pode exigir adaptação; até integração formal, trate como **referência** e não como hook automático garantido.
- **Adapter (obrigatório antes de automação real):** qualquer automação futura exige uma camada de **adapter** documentada (contrato de entrada/saída, mapeamento de hooks/runtime, variáveis de ambiente e caminhos de estado) e **não** deve validar presença de efeitos do hook Claude Code como requisito universal no OpenCode. Evidências de sucesso/falha do loop devem vir do **state primário** + checks externos da spec, não da suposição de que o stop-hook foi executado.
- Toda iteração guiada deve registrar evidência no estado/relatório mesmo que scripts tenham sido usados para bootstrap.

## 7. Evolução para automação (checklist mínimo antes de habilitar)
- [ ] Spec do loop com F2 validado e `executor_futuro`/decisão documentada.
- [ ] `scripts/ralph-loop/*` revisados (`shellcheck`) e comportamento documentado (incluindo limitações de runtime).
- [ ] Política aprovada (este arquivo) e aprovações humanas registradas para o escopo de automação.
- [ ] Sandbox e tetos testados em cenário controlado.
- [ ] Mecanismo de parada/teste de “erro não é sucesso” verificado.
