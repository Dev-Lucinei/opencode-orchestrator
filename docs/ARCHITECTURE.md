# Arquitetura — `opencode-orchestrator`

Este documento descreve a arquitetura operacional do ecossistema **OpenCode Orchestrator** com base nos artefatos versionados neste repositório. Para layout de instalação, symlinks e troubleshooting de runtime, consulte [`PORTABILITY.md`](PORTABILITY.md).

## 1. Visão geral

O **Orchestrator Agent** ([`../orchestrator-agent.md`](../orchestrator-agent.md)) é o agente primário (`mode: primary`) do OpenCode. Ele atua estritamente como **coordenador e auditor de conformidade**: não implementa código nem edita arquivos do workspace diretamente quando houver subagente adequado.

Responsabilidades centrais:

- **Boot e verificação de ambiente**: confirmar diretrizes do runtime, skills disponíveis, SoTs do orchestrator e estado do projeto-alvo antes de aceitar demandas operacionais.
- **Roteamento e delegação**: classificar a demanda, selecionar subagente especialista antes de `@general`, aplicar orçamento de contexto e contrato de missão.
- **Governança de execução**: aplicar autonomia A/B/C, FSM `F_IN..F_SYN`, WIP/paralelismo, taxonomia de falhas, PSIO e guardas `G-H1..G-H10`.
- **Validação e síntese**: validar Resumo do Subagente (R1-R11), separar dimensões `Decidido/Executado/Evidência/Aceite-Gate` e nunca inferir aprovação humana.

> Observação: `done` (execução técnica do agente) != `completed` (estado no board/sistema de orquestração) != `approved` (aceite de valor pelo PO). Ver [`../references/contrato-resumo-subagentes.md`](../references/contrato-resumo-subagentes.md).

**Camada determinística (executor consultável, não enforcement de runtime):** a FSM tem, além do SoT em texto, um contrato executável (`contracts/fsm.v1.json`, com schema em `schemas/fsm.v1.schema.json`) e um executor em `scripts/deterministic/` que avalia transições, guardas G-H1..G-H10, precedência P0..P5, contadores D4 e teto P9 antes de qualquer mudança de estado. O prompt do orchestrator (§3.9 de `orchestrator-agent.md`) obriga essa consulta via `fsm_cli.py`; bloqueio do executor impede a transição, e indisponibilidade dele é registrada como `[LACUNA]`, sem afirmar validação determinística. O executor delega G-H3/G-H4/G-H10/R11/D4 e a validação de resumos aos validadores do próprio repo, sem duplicá-los, e persiste eventos em `event-log.v1` (fail-open). A camada é **report-only** (ver a matriz canônica §5.3): produz sinal observável, mas não bloqueia merge nem constitui enforcement runtime — o que o OpenCode de fato executa continua sendo decidido pelo agente a partir do SoT em texto. Detalhes: [`../scripts/deterministic/README.md`](../scripts/deterministic/README.md).

## 2. Diagrama de arquitetura

```mermaid
flowchart TD
    U[Usuário] --> O[Orchestrator Agent\nprimary / coordenador-auditor]

    O --> B[Boot obrigatório\nAGENTS.md + skills + SoTs + projeto-alvo]
    B --> FSM

    subgraph FSM[FSM de Orquestração F_IN..F_SYN]
        FIN[F_IN\nIngestão, A/B/C, escopo, socrático curto]
        FCTX[F_CTX\nOrçamento C0-C6, P0-P2, refs decisão/evidência]
        FPLAN[F_PLAN\nTask graph, complexidade, WIP=1, D3: serial 1-2 / paralelo 3-5 / lotes >5]
        FROUTE[F_ROUTE\nEspecialista antes de @general]
        FEXEC[F_EXEC\nExecução delegada + timeouts]
        FVAL[F_VAL\nR1-R11, G-H1..G-H10, falhas, PSIO]
        FSYN[F_SYN\nSíntese: status/evidência/riscos/próxima ação]

        FIN --> FCTX --> FPLAN --> FROUTE --> FEXEC --> FVAL --> FSYN
        FIN -->|Classe C bloqueia / lacuna crítica| FSYN
        FCTX -->|lacuna crítica| FSYN
        FVAL -->|resumo inválido: redelegar 1x| FROUTE
        FVAL -->|replanejar| FPLAN
        FVAL -->|aceitar/escalar/bloquear| FSYN
    end

    FROUTE --> EXP[@explore\ndestino runtime de leitura pura]
    FROUTE --> SPEC[Especialistas de repositório\ncode, arch, arbiter, core, data, quality,\ngovernance, planner, prompt-architect, sdlc-systems-analyst,\nsession-commit, quality-gate-scaffold,\nskillhub-invoker, skill-library-manager,\ngerente-* , tech-lead]
    FROUTE --> GEN[@general\ndestino runtime de fallback geral]

    SPEC --> GATES[Contratos e gates\nR1-R11 + expected_evidence\nG-H1..G-H10\nG0..G5 quando código]
    GEN --> GATES
    EXP --> GATES
    GATES --> FVAL

    DET[Executor determinístico\nscripts/deterministic/\ncontrato fsm.v1.json + fsm_cli.py]
    DET -.->|consulta obrigatória antes de transitar| FSM
    DET -.->|G-H3/G-H4/G-H10/R11 via validadores do repo| GATES
    DET -.->|event-log.v1 fail-open| FSYN

    SK[Skills em $AGENTS_SKILLS_HOME\npayload sob demanda\ncarregar por path/seções necessárias] -.-> SPEC
    SK -.-> GEN

    EXT[Consulta externa / navegação web\nbrowse primário: tools.browse.*\nkimi-webbridge fallback\nexternal-agent-consultation] -.->|P0-P5 / gates de segurança| GEN
    EXT -.->|fallback E2E quando aplicável| SPEC

    SOT[Referências SoT\nreferences/*.md\nsot-manifest.json quando existir] -.-> O
    SOT -.-> GATES
```

## 3. Modus operandi

### 3.1 Boot obrigatório

Conforme [`../orchestrator-agent.md`](../orchestrator-agent.md) e matriz canônica em [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md) §0/§1.1:

1. **Ambiente OpenCode**: confirmar `~/.config/opencode/AGENTS.md` e listar skills em `$AGENTS_SKILLS_HOME/`.
2. **SoTs do orchestrator**: confirmar refs de §5; se existir `$OPENCODE_HOME/references/sot-manifest.json`, no **boot completo** validar obrigatoriamente com `python3 $HOME/.opencode/scripts/validate-sot-manifest.py --manifest $HOME/.opencode/references/sot-manifest.json`. Manifesto ausente => `blocked` com `[LACUNA]`; `sha256 mismatch` => reconciliar e atualizar com `--update` se legítimo. No **boot leve (fast-path)**, dispensar revalidação apenas quando as pré-condições documentadas em [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md) §1.1 e [`../references/orcamento-contexto-adaptativo.md`](../references/orcamento-contexto-adaptativo.md) §3.1 forem satisfeitas e não houver sinal de drift/mudança normativa; se o fast-path não se aplicar, executar boot completo com validação do manifesto.
3. **Projeto-alvo**: se houver `Makefile`, rodar `make lint` quando aplicável; se falhar, parar antes de editar código. Preferir MCP/CLI de tracking do projeto para leitura de estado antes de editar arquivos.
4. **Modo de boot**: boot completo por padrão. Boot leve (fast-path) só quando pré-condições da matriz em [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md) §1.1 e critérios de [`../references/orcamento-contexto-adaptativo.md`](../references/orcamento-contexto-adaptativo.md) §3.1 forem satisfeitos. Fast-path não dispensa A/B/C, restrições/gates aplicáveis, R1-R11 e evidência; incerteza/gate/evidência insuficiente força fluxo completo ou bloqueio.
5. **Aceitar demandas** somente após boot concluído.

### 3.2 Autonomia A/B/C

Fonte: [`../references/autonomia-e-estados.md`](../references/autonomia-e-estados.md).

| Classe | Ação padrão | Confirmação humana | Exemplos |
|---|---|---|---|
| **A** | Executar | Não | Leitura, busca, inventário, análise, validações read-only, lint/test locais, delegação |
| **B** | Executar com evidência | Não | Edição reversível explícita de baixo risco, correções factuais, commits locais triviais quando solicitados (sem push) |
| **C** | Parar no gate | Sim | Promoção `approved/accepted/completed` por decisão formal, DEC/ADR Classe C, append-only/selado, push, destrutivo irreversível, ambiguidade semântica crítica |

Regra anti-microconfirmação: não pedir confirmação para passo A/B coberto por regra. Em dúvida, classificar pela classe mais restritiva e registrar `[LACUNA]`.

### 3.3 FSM `F_IN..F_SYN`

Fonte: [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md).

| Estado | Entrada principal | Saída principal | Guardas/chaves |
|---|---|---|---|
| `F_IN` | Pedido, ambiente, regras | Envelope com `classe_autonomia`, restrições, bloqueio C, `scope_key?` | A/B executa; C para com opções/impacto/rollback/evidência |
| `F_CTX` | Envelope, arquivos/IDs | `context_pack` com budget C0-C6, P0-P2, refs decisão/evidência, lacunas | Nunca truncar P0-P2 silenciosamente |
| `F_PLAN` | Context pack, domínio | `task_graph` com complexidade, dependências, estratégia, WIP=1 | Plano formal de alta complexidade exige aprovação antes de executar; D3: 1-2 independentes serial, 3-5 paralelo sem arquivos em comum, >5 lotes de 3-5 |
| `F_ROUTE` | Task graph, catálogo | `dispatch_plan` com agente, prompt mínimo, paths/IDs, timeout, evidência esperada | Especialista antes de `@general`; skill conhecida despacha direto |
| `F_EXEC` | Dispatch plan | `exec_result` com status bruto, artefatos, logs, timeout | Timeouts: 10s leitura, 60s análise, 300s testes/build |
| `F_VAL` | Exec result + R1-R11 | `validation_decision`: aceitar/redelegar/escalar/continuar/replanejar/bloquear | Resumo inválido => redelegar 1x; persistindo, escalar; G-H1..G-H10 |
| `F_SYN` | Decisão + evidências | Resposta final com dimensões, status, evidência, riscos, próxima ação | `done != completed != approved`; `human_gate_status=recorded != approved` |

Atalhos: `F_IN/F_CTX` podem ir direto a `F_SYN` em bloqueio Classe C ou `[LACUNA]` crítica.

**Executor determinístico:** antes de transitar, o orchestrator consulta `scripts/deterministic/fsm_cli.py` com `contracts/fsm.v1.json` (ver `orchestrator-agent.md` §3.9): `python3 $OPENCODE_HOME/scripts/deterministic/fsm_cli.py --event classify --state F_IN --ctx '{"evidence_status": "current"}'` (exit 0 aceita, 1 bloqueada/inválida, 2 uso/parse). G-H3/G-H4/G-H10 são avaliados pelos validadores do repo via `scripts/deterministic/repo_validators.py` (o G-H3 do repo é mais estrito e prevalece); G-H7/G-H8 continuam locais. Transições e contadores são lidos do contrato, com fallback local registrado em `CONTRACT_SOURCE`.

### 3.4 Delegação, WIP e paralelismo

Fontes: [`../orchestrator-agent.md`](../orchestrator-agent.md), [`../references/delegacao-e-board.md`](../references/delegacao-e-board.md).

- **WIP**: 1 por subagente.
- **Paralelismo (D3)**: 1-2 tarefas independentes => serial por padrão; 3-5 independentes sem arquivos em comum => paralelo; >5 => particionar em lotes de 3-5.
- **Delegação gerencial (execução)**: PO/PM/TL retornam `delegation_plan`; o Orchestrator despacha especialistas e reconcilia antes de responder.
- **`expected_evidence`**: obrigatório por subtarefa no `delegation_plan`.
- **`mission_contract`**: obrigatório quando `agent == "@general"` e houver skill externa, web bridge, PSIO ou output não-trivial.
- **Board condicional**: integração com `task_board.json`/`orchestrator.py` somente quando o projeto-alvo possuir esse ecossistema; nunca editar board diretamente fora do comando canônico.

### 3.5 Orçamento de contexto C0-C6 e prioridade P0-P2

Fonte: [`../references/orcamento-contexto-adaptativo.md`](../references/orcamento-contexto-adaptativo.md).

| Classe | Uso típico | Budget input alvo | Observação |
|---|---|---:|---|
| C0 | Trivial/coordenação | <= 1.500 | Estado mínimo |
| C1 | Leitura focal | <= 3.000 | `grep` + leitura por janela |
| C2 | Implementação localizada | <= 6.000 | Alvo + testes/config relacionados |
| C3 | Análise/auditoria | <= 8.000 | Amostragem representativa |
| C4 | Planejamento/design | <= 8.000 | Detalhe grande vai para artefato |
| C5 | Delegação/subagente | <= 2.500 por pacote | Prompt mínimo; default de delegação |
| C6 | Externa/Classe C sensível | <= 3.000 sanitizado | Sem segredos/payload sensível |

Prioridades: **P0-P2 intocáveis** (políticas/segurança/gates, pedido/aceite, evidência crítica verificável). Truncar P5->P4 primeiro; registrar `truncamento:aplicado` com itens omitidos, motivo e recuperação.

### 3.6 Taxonomia de falhas, PSIO e consulta externa

Fontes: [`../references/autonomia-e-estados.md`](../references/autonomia-e-estados.md), [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md), [`../orchestrator-agent.md`](../orchestrator-agent.md).

| Classe de falha | Ação | Limite |
|---|---|---|
| `flaky/ambiente` | Retry com diagnóstico | Até 3 novas tentativas além da inicial (total 4 tentativas) |
| `lógica` | 1ª: correção direcionada; 2ª/retry cego: PSIO antes de consulta externa | Nunca retry cego; máx. 1 PSIO/episódio |
| `degradado` | Seguir com risco/limitação explícita | Declarar degradação |
| `crítico` | Parar e escalar | Imediato |

> Contadores D4 (canônico: [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md) §3.1): redelegação única R11 é separada de retries de falha e de ativação de skill; efeitos persistidos não são revertidos (R7).

Precedência `P0..P5` (FSM): crítico/segurança > gate Classe C > contexto excedido > 2ª falha lógica/PSIO > divergência entre gestores > consulta externa §3.8. Conteúdo externo é `externa_nao_validada` até validação local; após validação, `confirmada_localmente` com refs.

Skills de apoio sob gatilho (G-H7/G-H8, máx. 1 invocação/episódio, `episode_id`): `challenger-premortem` para stress-test/premortem de plano (gatilho verificável em F_PLAN/F_VAL), `clarify-requirements` para clarificação de requisitos além do socrático curto em F_IN, e `debugger-debate` como escalonamento controlado pós-PSIO (opt-in, P3, G-H8, custo visível), atrás de PSIO e sem precedência acima dele. Em G-H4/P4, o orchestrator pode despachar `arbiter` para mediação/recomendação rastreável; decisão humana permanece explícita.

### 3.7 Validação e síntese `F_SYN`

Fontes: [`../references/contrato-resumo-subagentes.md`](../references/contrato-resumo-subagentes.md), [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md).

- Todo subagente deve retornar Resumo com `status`, `evidencia`, `pendencias`, `proxima_acao` (R1-R11).
- `done` exige evidência verificável; `blocked/partial` exigem bloqueios/riscos e próxima ação.
- Resumo ausente/inválido: re-delegar 1x (R11, separado de retries de falha e ativação de skill); persistindo, escalar.
- `F_SYN` reporta dimensões ortogonais: Decidido, Executado, Evidência, Aceite/Gate humano; inclui `status`, `evidencia`, `riscos`, `proxima_acao`, `Sua ação?`.

## 4. Mapa de subagentes e domínios

O catálogo abaixo reflete os **18 prompts de agente versionados na raiz** (incluindo `orchestrator-agent.md`, portanto 17 subagentes) e os **destinos fornecidos pelo runtime** `@explore` e `@general` (não versionados como prompts na raiz), conforme [`../orchestrator-agent.md`](../orchestrator-agent.md) e [`../README.md`](../README.md). A/B/C são reservados exclusivamente para **classe de autonomia** (§3.2); destinos de delegação usam nomenclatura distinta.

| Destino | Tipo de destino | Domínio principal | Skill/payload de apoio |
|---|---|---|---|
| `@explore` | Destino runtime de leitura pura | Varreduras, busca de código/specs | — |
| `code-implementer` | Especialista de repositório | Código novo, refatoração, bugs | Skill específica do projeto quando aplicável |
| `session-commit` | Especialista de repositório | Commits granulares por contexto | — |
| `quality-gate-scaffold` | Especialista de repositório | Testes, lint, typecheck, CI/CD gates | — |
| `quality-analyst` | Especialista de repositório | Auditoria de qualidade; validação UI/E2E/navegador quando roteado | `browse` primário; `kimi-webbridge` fallback |
| `governance-analyst` | Especialista de repositório | Governança, conformidade, quality gates | — |
| `arch-analyst` | Especialista de repositório | Arquitetura, dependências, integrações | — |
| `arbiter` | Especialista de repositório | Reconciliação G-H4/P4, decisão rastreável com trade-off | — |
| `core-analyst` | Especialista de repositório | Implementação real vs documentação | — |
| `data-analyst` | Especialista de repositório | Dados, ML, pipelines | — |
| `planner` | Especialista de repositório | PSD/planejamento, requisitos, backlog | — |
| `prompt-architect` | Especialista de repositório | Engenharia de prompts/contexto determinístico | — (formato canônico próprio; spec em `../references/prompt-architect-spec.md`) |
| `sdlc-systems-analyst` | Especialista de repositório | Evolução sistêmica do SDLC agêntico (diagnóstico, roadmap por fatias, `delegation_plan`) | — (não substitui `arch-analyst`/`tech-lead`/`gerente-produto` em seus domínios) |
| `skill-library-manager` | Especialista de repositório | Descoberta/roteamento de skills locais (path desconhecido) | `$AGENTS_SKILLS_HOME/` |
| `skillhub-invoker` | Especialista de repositório | Skills remotas SkillHub | — |
| `gerente-projeto` | Especialista de repositório | Escopo, cronograma, riscos, governança | — |
| `gerente-produto` | Especialista de repositório | Backlog, valor, critérios de aceite | — |
| `tech-lead` | Especialista de repositório | Saúde técnica, ADRs, CI/CD, liderança técnica | — |
| `@general` | Destino runtime de fallback geral | Último recurso; escrita+bash restrito; execução de skills sem especialista dedicado | Skills por path; `mission_contract` obrigatório quando aplicável |

## 5. Referências SoT e scripts relevantes

### 5.1 Referências (`references/`)

| Referência | Papel |
|---|---|
| [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md) | Matriz de canonicidade, FSM `F_IN..F_SYN`, boot completo/leve (fast-path), guardas `G-H1..G-H10`, precedência `P0..P5`, contadores D4, teto agregado por episódio P9 (§3.4), template `F_SYN` |
| [`../references/contrato-resumo-subagentes.md`](../references/contrato-resumo-subagentes.md) | Contrato R1-R11 do Resumo do Subagente; distinção `done/completed/approved` |
| [`../references/delegacao-e-board.md`](../references/delegacao-e-board.md) | `delegation_plan`, `mission_contract`, `context_budget`, bridge de board condicional |
| [`../references/autonomia-e-estados.md`](../references/autonomia-e-estados.md) | Classes A/B/C, anti-microconfirmação, estados do subagente, taxonomia de falhas |
| [`../references/orcamento-contexto-adaptativo.md`](../references/orcamento-contexto-adaptativo.md) | C0-C6, P0-P5, truncamento, elegibilidade de contexto para fast-path, lacunas BL-008 |
| [`../references/contrato-missao-general.md`](../references/contrato-missao-general.md) | Missão obrigatória para `@general` em cenários não-triviais/web/skill |
| [`../references/handoff-gestao.md`](../references/handoff-gestao.md) | Payloads e protocolo de divergência entre PM/PO/TL |
| [`../references/padrao-autorizacao-envio-externo.md`](../references/padrao-autorizacao-envio-externo.md) | Autorização/sanitização para envio externo (consultar sob demanda) |
| [`../references/implementer-checklist.md`](../references/implementer-checklist.md) | Checklist operacional do `code-implementer` |
| [`../references/analyst-template.md`](../references/analyst-template.md) | Template base para agentes analistas |
| [`../references/planner-templates.md`](../references/planner-templates.md) | Templates de planejamento/backlog |
| [`../references/prompt-architect-spec.md`](../references/prompt-architect-spec.md) | Especificação do `prompt-architect` |
| `../references/sot-manifest.json` | Manifesto SoT (quando existir); validação obrigatória no boot completo; fast-path só dispensa revalidação sob pré-condições documentadas sem sinal de drift |

### 5.2 Scripts (`scripts/`)

Fonte: [`../scripts/README.md`](../scripts/README.md) e arquivos em `scripts/`.

| Script | Finalidade |
|---|---|
| `scripts/lint_prompts.py` | Lint de frontmatter/referências de prompts `.md` da raiz; valida manifesto SoT antes de prompts |
| `scripts/githooks/pre-commit` | Hook versionado do subset P0 (shellcheck, gitleaks protect opcional, lint, validate-architecture-contract, validate-skills, validate-sot-manifest; pytest opcional com `PRECOMMIT_FULL=1`) |
| `scripts/validate-architecture-contract.py` | Validador estático R12 de invariantes de arquitetura; consome manifesto declarativo `contracts/architecture-anchors.v1.json` |
| `scripts/validate-skills.py` | Validador estático R13 de estrutura/frontmatter/mapeamento de skills empacotadas |
| `scripts/validate-sot-manifest.py` | Valida existência/SHA-256 de SoTs ativas; pode atualizar manifesto com `--update` |
| `scripts/validate-contract-schemas.py` | Validador stdlib de contratos/schemas A-013 (DP-4, delegation_plan, mission_contract, context_budget, ext-registry); inclui gates A-014/A-015. Report-only em CI/Makefile (`make validate-contracts`); ver §5.3. |
| `scripts/validate-subagent-summary.py` | Validador opcional de Resumo do Subagente (R1-R11, A-014/A-015). Report-only em CI/Makefile (`make validate-contracts`); ver §5.3. |
| `scripts/validate-ext-registry.py` | Validação de registro de consultas externas (EXT registry) |
| `scripts/append-ext-registry-v1.py` | Append no registro de consultas externas (v1) |

### 5.2.1 Executor determinístico (`scripts/deterministic/`)

Camada executável da FSM (Fases 1-8 + interface de terminal). Fonte normativa continua sendo o SoT em texto (`references/fsm-orchestrator.md`); o contrato abaixo é derivado dele. Detalhes e relatórios por fase: [`../scripts/deterministic/README.md`](../scripts/deterministic/README.md), `STATUS_FASE1.md` a `STATUS_FASE8.md`, `STATUS_INTERFACE.md`.

| Arquivo | Finalidade |
|---|---|
| `contracts/fsm.v1.json` | Contrato executável da FSM: 7 estados, 13 transições, G-H1..G-H10, P0..P5, D4, P9 `max=12`, C0-C6 com budgets input/output, cap efetivo 8192, fast-path C0-C2 |
| `schemas/fsm.v1.schema.json` | JSON Schema (draft 2020-12) do contrato `fsm.v1.json` |
| `scripts/deterministic/orchestrator_fsm.py` | Executor: transições, guardas, precedência, D4, P9, `event_writer` (fail-open) |
| `scripts/deterministic/contract_loader.py` | Carrega/valida o contrato (`FSM_CONTRACT_PATH` ou `contracts/fsm.v1.json`); falha fechado para caminho explícito ausente |
| `scripts/deterministic/repo_validators.py` | Ponte com os validadores do repo: `validate-fsm-guards.py` via `evaluate()`, `validate-subagent-summary.py` via CLI em subprocesso |
| `scripts/deterministic/summary_validator.py` | Validador local R1-R11 (+ `validate_with_repo()` / `compare_with_repo()`) |
| `scripts/deterministic/context_budget.py` | Classes C0-C6, proxy `ceil(chars/4)`, truncamento; budgets lidos do contrato |
| `scripts/deterministic/mission_contract.py` | Validação de `mission_contract` (schema v1) |
| `scripts/deterministic/event_log.py` | Persistência `event-log.v1` JSONL via `append-event-log.py`/`validate-event-log.py`; `event_id` idempotente `fsm-<run_id>-<seq>` |
| `scripts/deterministic/fsm_cli.py` | CLI do executor (exit 0/1/2); ponto de consulta obrigatória do prompt (§3.9) |
| `scripts/deterministic/interface_terminal.py` | Interface de terminal do executor real (FSM, F_VAL, R1-R11, C0-C6, `mission_contract`, log, testes, fixtures, arquivos, instalar/desinstalar) |
| `scripts/deterministic/run_tests.py` + `tests/` | Suíte do executor: 96 testes unittest (`make deterministic`) |

### 5.3 Matriz canônica de gates P0 (W5-min)

Fonte canônica para gates P0 e validadores opcionais documentados nesta fase. Outros documentos devem apontar para esta seção, sem duplicar regra normativa. Para classificação Normativo/Verificável/Runtime-enforced por controle (GAP-01), ver [`CONTROLS_MATRIX.md`](CONTROLS_MATRIX.md).

**Camadas (distinção obrigatória, S2):** **teste de validador** (unit/fixture tests do script validador; prova comportamento do validador em casos controlados) ≠ **validação de payload real** (conformidade de artefatos representativos produzidos em fluxos reais) ≠ **enforcement runtime** (bloqueio/auditoria pela plataforma/runtime no ponto de execução). **Report-only** produz sinal observável, mas **não é gate bloqueante** e não implica promoção automática a bloqueante/payload real/enforcement.

**Pré-requisito operacional (branch protection, controle externo ao repo):** para que os gates P0 de CI bloqueiem merge na prática, a branch `master` deve ter branch protection configurada no GitHub exigindo os required status checks **`p0-contracts`** e **`secret-scan`** (nomes reais dos jobs em [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)). Hook local/pre-commit **não substitui** branch protection/CI remoto. **Evidência administrativa necessária:** a configuração ativa no GitHub não é comprovada por este repositório; sem evidência administrativa verificável (UI/API/export/log), registrar `[LACUNA operacional]` e não declarar enforcement ativo (ver [`PUBLISHING_CLASS_C.md`](PUBLISHING_CLASS_C.md) G4).

| Gate | Comando canônico | Makefile | pre-commit | CI | Blocking merge? | Best-effort local? | Owner/nota |
|---|---|---|---|---|---|---|---|
| lint prompts | `python3 scripts/lint_prompts.py --root . --verbose` (portátil; `make lint` usa `--portable --sot-manifest references/sot-manifest.json`). CI/pre-commit: `--portable --skip-r12 --skip-r13 --skip-sot` para evitar dupla execução; R12/R13/SoT rodam como gates nomeados separados. | `make lint` (`Makefile`) | Sim, bloqueia (`scripts/githooks/pre-commit`) | Sim, `p0-contracts` (`.github/workflows/ci.yml`) | Sim no CI; merge deve ser bloqueado por branch protection com required checks `p0-contracts` e `secret-scan` (pré-requisito; evidência administrativa necessária; ver nota §5.3 / PUBLISHING_CLASS_C G4) | Não | Gate P0. Flags `--skip-r12/--skip-r13/--skip-sot` reduzem duplicação preservando observabilidade. Evidência: `AGENTS.md:9`, `README.md:124,140`. |
| shellcheck (escopo canônico A-009) | `shellcheck -x install/*.sh scripts/githooks/* scripts/ralph-loop/*.sh` | `make shellcheck` (primitivo) ou `make security` (agregador best-effort; shellcheck+secrets); ambos best-effort se ferramenta ausente (`Makefile`) | Sim, bloqueia se ausente/falha (`scripts/githooks/pre-commit`) | Sim, `p0-contracts` (`.github/workflows/ci.yml`) | Sim no CI; merge deve ser bloqueado por branch protection com required checks `p0-contracts` e `secret-scan` (pré-requisito; evidência administrativa necessária; ver nota §5.3 / PUBLISHING_CLASS_C G4) | Makefile: sim quando ausente; pre-commit: não (requer instalado) | Escopo canônico único. Evidência: `AGENTS.md:9`, `README.md:123,136`. |
| validate-architecture-contract (R12) | `python3 scripts/validate-architecture-contract.py --root . --verbose` | Sem target dedicado; coberto por `make precommit` (`Makefile`) | Sim, bloqueia (`scripts/githooks/pre-commit`) | Sim, `p0-contracts` (`.github/workflows/ci.yml`) | Sim no CI; merge deve ser bloqueado por branch protection com required checks `p0-contracts` e `secret-scan` (pré-requisito; evidência administrativa necessária; ver nota §5.3 / PUBLISHING_CLASS_C G4) | Não | Gate P0. Consome `contracts/architecture-anchors.v1.json` (manifesto declarativo). Evidência: `README.md:124,139`. |
| validate-skills (R13) | `python3 scripts/validate-skills.py --root . --verbose` | Sem target dedicado; coberto por `make precommit` (`Makefile`) | Sim, bloqueia (`scripts/githooks/pre-commit`) | Sim, `p0-contracts` (`.github/workflows/ci.yml`) | Sim no CI; merge deve ser bloqueado por branch protection com required checks `p0-contracts` e `secret-scan` (pré-requisito; evidência administrativa necessária; ver nota §5.3 / PUBLISHING_CLASS_C G4) | Não | Gate P0. Evidência: `README.md:125,140`. |
| validate-sot-manifest | `python3 scripts/validate-sot-manifest.py --manifest references/sot-manifest.json` | `make sot-check` (canônico) / alias `make validate` (`Makefile`) | Sim, bloqueia (`scripts/githooks/pre-commit`) | Sim, `p0-contracts` (`.github/workflows/ci.yml`) | Sim no CI; merge deve ser bloqueado por branch protection com required checks `p0-contracts` e `secret-scan` (pré-requisito; evidência administrativa necessária; ver nota §5.3 / PUBLISHING_CLASS_C G4) | Não | Gate P0. Evidência: `AGENTS.md:12`, `README.md:126,141`. |
| pytest | `python3 -m pytest -q` | `make test` (canônico) (`Makefile`); `make precommit` inclui pytest opcionalmente (`PRECOMMIT_FULL=1`) | Opcional; só com `PRECOMMIT_FULL=1` (`scripts/githooks/pre-commit`) | Sim, `p0-contracts` (`.github/workflows/ci.yml`) | Sim no CI; merge deve ser bloqueado por branch protection com required checks `p0-contracts` e `secret-scan` (pré-requisito; evidência administrativa necessária; ver nota §5.3 / PUBLISHING_CLASS_C G4) | Local pre-commit: opcional por padrão (`PRECOMMIT_FULL=1`) | Gate P0 no CI. Comando direto: `python3 -m pytest -q`. Evidência: `AGENTS.md:5`, `README.md:127,142`. |
| secret-scan (gitleaks) | `gitleaks detect --source . --redact --exit-code 1` | `make secrets` (primitivo) ou `make security` (agregador best-effort; shellcheck+secrets); ambos best-effort se ferramenta ausente (`Makefile`) / gitleaks direto | `gitleaks protect --staged --redact --exit-code 1`; bloqueia em falha; se ausente, AVISO acionável e não bloqueia por onboarding (`scripts/githooks/pre-commit`) | Sim, job `secret-scan` (gate determinístico no CI) (`.github/workflows/ci.yml`) | Sim no CI; merge deve ser bloqueado por branch protection com required checks `p0-contracts` e `secret-scan` (pré-requisito; evidência administrativa necessária; ver nota §5.3 / PUBLISHING_CLASS_C G4) | Makefile/pre-commit: sim quando ausente (gate determinístico permanece no CI) | Gate P0 determinístico no CI. Versão pinada CI: `8.30.1`. Evidência: `AGENTS.md:10`, `README.md:148-161`. |
| validate-contract-schemas.py (A-013) | `python3 scripts/validate-contract-schemas.py --type <tipo> --input <path|->` | `make validate-contracts` (report-only) | Não (não bloqueante) | Step report-only em `p0-contracts` (`continue-on-error: true`, `.github/workflows/ci.yml`, nome "Contract validators (report-only)"); executa **teste de validador** (fixtures/casos controlados), **não** valida payload real nem constitui enforcement runtime. Cobertura redundante com `Run tests`; mantido como sinal report-only explícito. Não requerido como gate de validação de payload real. | Não (report-only para promoção a gate de payload/enforcement; promoção condicionada a critérios objetivos) | Sim | **Owner:** mantenedor/Tech Lead. **Cadência de revisão:** a cada PR que toque contratos/schemas ou revisão semanal [PREMISSA: calibrar após janela inicial]. **Critérios objetivos de promoção a bloqueante:** (1) 0 falhas/ruído falso positivo em janela de 10 execuções CI consecutivas ou 14 dias, o que ocorrer por último; (2) fixtures/testes estáveis cobrindo casos positivos/negativos; (3) decisão registrada; (4) atualização sincronizada da matriz/CI/Makefile/pre-commit/branch protection conforme Classe C. **Observabilidade report-only (B2):** falhas revisadas em (a) logs do step "Contract validators (report-only)" e/ou `Run tests` na PR/CI `p0-contracts`, (b) revisão periódica pelo owner na cadência definida, (c) opcionalmente abrir issue quando falha persistente/ruído acima do limiar [PREMISSA: canal/limiar a calibrar]. Enquanto report-only (sem promoção a gate de payload real): `continue-on-error: true` mantido; sem promoção implícita. Sinal estável: `python3 -m pytest -q tests/test_validate_contract_schemas.py tests/test_validate_subagent_summary.py` (baixo ruído; cobre os dois validadores como **teste de validador**, não payload real). Tipos: `dp4-summary, delegation-plan, mission-contract, context-budget, ext-registry-event, work-item-trace`. Evidência: `scripts/validate-contract-schemas.py:1`, `scripts/README.md`. |
| validate-subagent-summary.py (R1-R11, A-014/A-015) | `python3 scripts/validate-subagent-summary.py --input <path|->` | `make validate-contracts` (report-only) | Não (não bloqueante) | Step report-only em `p0-contracts` (`continue-on-error: true`, `.github/workflows/ci.yml`, nome "Contract validators (report-only)"); executa **teste de validador** (fixtures/casos controlados), **não** valida payload real nem constitui enforcement runtime. Cobertura redundante com `Run tests`; mantido como sinal report-only explícito. Não requerido como gate de validação de payload real. | Não (report-only para promoção a gate de payload/enforcement; promoção condicionada a critérios objetivos) | Sim | **Owner:** mantenedor/Tech Lead. **Cadência de revisão:** a cada PR que toque contratos/schemas/DP-4 ou revisão semanal [PREMISSA: calibrar após janela inicial]. **Critérios objetivos de promoção a bloqueante:** (1) 0 falhas/ruído falso positivo em janela de 10 execuções CI consecutivas ou 14 dias, o que ocorrer por último; (2) fixtures/testes estáveis cobrindo casos positivos/negativos; (3) decisão registrada; (4) atualização sincronizada da matriz/CI/Makefile/pre-commit/branch protection conforme Classe C. **Observabilidade report-only (B2):** falhas revisadas em (a) logs do step "Contract validators (report-only)" e/ou `Run tests` na PR/CI `p0-contracts`, (b) revisão periódica pelo owner na cadência definida, (c) opcionalmente abrir issue quando falha persistente/ruído acima do limiar [PREMISSA: canal/limiar a calibrar]. Enquanto report-only (sem promoção a gate de payload real): `continue-on-error: true` mantido; sem promoção implícita. Sinal estável compartilhado: `python3 -m pytest -q tests/test_validate_contract_schemas.py tests/test_validate_subagent_summary.py` (baixo ruído; **teste de validador**, não payload real). Evidência: `scripts/validate-subagent-summary.py:1`, `scripts/README.md`. |
| validate-fsm-guards (S4) | `python3 scripts/validate-fsm-guards.py --input tests/fixtures/fsm-guards/valid.json` | `make validate-fsm-guards` (report-only) | Não (não bloqueante) | Step report-only em `p0-contracts` (`continue-on-error: true`, `.github/workflows/ci.yml`, nome "Validators wiring (report-only)"); **teste de validador** com fixture controlada, não payload real. | Não | Sim | **Owner:** mantenedor/Tech Lead. Fixture negativa: `tests/fixtures/fsm-guards/invalid.json` (deve falhar). Evidência: `scripts/validate-fsm-guards.py:1`, `tests/test_wired_validators.py`. |
| validate-event-log (S5) | `python3 scripts/validate-event-log.py --input tests/fixtures/event-log/valid.jsonl` | `make validate-event-log` (report-only) | Não (não bloqueante) | Step report-only em `p0-contracts` (`continue-on-error: true`, `.github/workflows/ci.yml`, nome "Validators wiring (report-only)"); **teste de validador** com fixture controlada, não payload real. | Não | Sim | **Owner:** mantenedor/Tech Lead. Fixture negativa: `tests/fixtures/event-log/invalid.jsonl`. Evidência: `scripts/validate-event-log.py:1`, `tests/test_wired_validators.py`. |
| append-event-log (S5, dry-run) | `python3 scripts/append-event-log.py --event tests/fixtures/event-log/append-event.json --log /tmp/opencode/event-log-dryrun.jsonl --dry-run` | `make event-append-dry-run` (report-only) | Não (não bloqueante) | Step report-only em `p0-contracts` (`continue-on-error: true`, `.github/workflows/ci.yml`, nome "Validators wiring (report-only)"); `--dry-run` valida e checa idempotência **sem** escrever log real. | Não | Sim | **Owner:** mantenedor/Tech Lead. Evidência: `scripts/append-event-log.py:1`, `tests/test_wired_validators.py`. |
| validate-ext-registry (A-013) | `python3 scripts/validate-ext-registry.py --input tests/fixtures/ext-registry/valid.jsonl` | `make validate-ext-registry` (report-only) | Não (não bloqueante) | Step report-only em `p0-contracts` (`continue-on-error: true`, `.github/workflows/ci.yml`, nome "Validators wiring (report-only)"); **teste de validador** com fixture controlada, não payload real. | Não | Sim | **Owner:** mantenedor/Tech Lead. Fixture negativa: `tests/fixtures/ext-registry/invalid.jsonl`. Evidência: `scripts/validate-ext-registry.py:1`, `tests/test_wired_validators.py`. |
| deterministic-fsm (Fases 1-8 + interface) | `python3 scripts/deterministic/run_tests.py` | `make deterministic` (report-only) | Não (não bloqueante) | Step report-only em `p0-contracts` (`continue-on-error: true`, `.github/workflows/ci.yml`, nome "Deterministic FSM (report-only)"); executa a suíte do executor (FSM, contrato, validadores do repo, event-log, CLI, fixtures reais, install/smoke, interface de terminal) **apenas neste step dedicado** — não entra no `Run tests` bloqueante (`pytest.ini` cobre só `tests/`). Não payload real. | Não | Sim | **Owner:** mantenedor/Tech Lead. **Critérios de promoção a bloqueante:** mesmos da matriz §5.3 — 0 falso positivo em 10 execuções CI consecutivas ou 14 dias, fixtures estáveis, decisão registrada, atualização sincronizada da matriz/CI/Makefile/pre-commit/branch protection conforme Classe C. Evidência: `scripts/deterministic/run_tests.py`, `scripts/deterministic/STATUS_FASE8.md`, `scripts/deterministic/STATUS_INTERFACE.md`. |
| validate-fsm-contract (S3 anti-drift) | `python3 scripts/validate-fsm-contract.py --contract contracts/fsm.v1.json --schema schemas/fsm.v1.schema.json --fsm-sot references/fsm-orchestrator.md --budget-sot references/orcamento-contexto-adaptativo.md` | `make validate-fsm-contract` (report-only; também chamado por `make validate-deterministic`) | Não (não bloqueante) | Não wired como step dedicado no CI (coberto best-effort por `make audit` local; promoção a step CI exige decisão Classe C e atualização sincronizada). | Não | Sim | **Owner:** mantenedor/Tech Lead. Valida schema estrutural mínimo (stdlib) + paridade contrato↔SoT FSM (estados/transições/guardas/precedência/D4/P9) + budgets C0-C6/cap no SoT de orçamento. Âncora ausente => `[LACUNA]` (fail, não falso positivo). Evidência: `scripts/validate-fsm-contract.py`, `tests/test_validate_fsm_contract.py`. |

| Operational snapshot/docs drift (F3) + tasks-check | `python3 scripts/generate-operational-snapshot.py --output /tmp/opencode/operational-snapshot.json && python3 scripts/generate-operational-snapshot.py --output /tmp/opencode/operational-snapshot.json --check && python3 scripts/render-operational-status.py --input /tmp/opencode/operational-snapshot.json --output /tmp/opencode/STATUS-OPERACIONAL.md && python3 scripts/render-operational-status.py --input /tmp/opencode/operational-snapshot.json --output /tmp/opencode/STATUS-OPERACIONAL.md --check`; tasks-check (report-only): `python3 scripts/validate-project-tasks.py --input docs/status/project-tasks.json --json` | `make status-check` / `make docs-check` (primitivo snapshot+status, report-only/efêmero); `make tasks-check` (report-only) | Não (não bloqueante) | Step report-only em `p0-contracts` (`continue-on-error: true`, `.github/workflows/ci.yml`, nome "Operational snapshot/docs drift (report-only)"); inclui tasks-check report-only. Não constitui enforcement runtime. | Não | Sim (efêmero em `/tmp`) | **Owner:** mantenedor/Tech Lead. **Critério de promoção (Classe C):** após observação de ruído/latência em CI real (TASK-005) e sincronização §5.3/CI/Makefile/pre-commit/proteção/runbook; decisão registrada + autorização explícita Classe C. Enquanto report-only: sem promoção a bloqueante. Evidência: `scripts/generate-operational-snapshot.py:1`, `scripts/render-operational-status.py:1`, `scripts/validate-project-tasks.py:1`, `Makefile` (`status-check`/`tasks-check`). |

**Convenção de menu Makefile (A-011):** `make help` exibe alvos por categoria (help dinâmico; sem target oculto fora da convenção). Use **canônicos** quando existirem; aliases legados são mantidos para compatibilidade (ex.: `make test` canônico; `make sot-check` canônico / alias `make validate`; `make status` canônico / alias `make docs-status`; `make status-check` canônico / alias `make docs-check`). `make check` = checagem local rápida bloqueante (lint + SoT + test). `make reports` agrega validadores report-only/best-effort (não substitui `make check`/`make audit`) e `make status-check` verifica determinismo do snapshot/status efêmero (report-only/efêmero) — **não promovem report-only a bloqueante**.

**Prontidão de promoção (observável):** a decisão de promover um gate report-only a bloqueante (Classe C) usa o artifact do workflow [`gate-metrics`](../.github/workflows/gate-metrics.yml) (semanal + `workflow_dispatch`), calculado por [`scripts/gate-readiness.py`](../scripts/gate-readiness.py). O script é determinístico e sem rede no cálculo: `READY` somente com `>=` 10 sucessos consecutivos, janela `>=` 14 dias e 0 falhas; 0 runs ⇒ `NOT_READY` (`sem dados`). O veredito é evidência, **não** promoção automática: a promoção continua exigindo decisão registrada e os gates binários de Classe C.

## 6. Skills como payload sob demanda

Skills em `$AGENTS_SKILLS_HOME/` são **payload de apoio**, não destino direto de delegação. O Orchestrator passa o caminho da skill; o delegado carrega apenas seções necessárias. Cópia integral só quando o contrato da skill exigir execução isolada e o orçamento permitir.

No repositório (S3 parcial, 10 skills empacotadas, ver [`PORTABILITY.md`](PORTABILITY.md)): `challenger-premortem`, `clarify-requirements`, `critica-construciva`, `debugger-debate`, `external-agent-consultation`, `kimi-webbridge`, `knowledge-graph-extractor`, `loop-spec`, `monitor-opencode`, `notas-revisao-tecnica`. (Nota: `critica-construciva` unifica Crítica + Diagnóstico/PSIO desde 2026-12-03). Skills `grill-me` e `writing-for-agents` são excluídas do pacote público, mas podem existir localmente.

## 7. Consulta externa e navegação browser

- **Primário**: OpenCode `browse` (`tools.browse.*`).
- **Fallback**: `kimi-webbridge` quando `browse` indisponível ou com limitação comprovada.
- **Protocolo/gates**: `external-agent-consultation` para consulta web estruturada; respeitar P0-P5, sanitização e autorização de envio externo.
- **Rótulo de confiança**: output externo/web é `externa_nao_validada` até validação local (`file:`/`cmd:`/`test:`); depois `confirmada_localmente`. Gate A-015 (checkável, heurístico): validador rejeita resumo `done` com `externa_nao_validada` sem `confirmada_localmente`/validação local registrada (`[LACUNA processual]` para semântica fina).
- **Rastreabilidade**: registrar artefatos em `/tmp/opencode/external-consult/` ou path rastreável, conforme contrato operacional.

## 8. Convenções e guardrails

- **Links clicáveis**: em chat/docs Markdown, usar `[basename](file:///caminho/absoluto)`. **Exceção**: em JSON/APIs estruturadas, usar caminho absoluto puro.
- **Evidência verificável**: preferir `arquivo:linha`, comandos, exit codes, contagens e paths. Não inventar resultados.
- **Lacunas**: usar `[LACUNA]`/`[NECESSITA VERIFICAÇÃO]` quando dado ausente/incerto; não inferir silenciosamente.
- **Semântica de status**: `done != completed != approved`; gate humano registrado != aceite de valor PO.
- **Output externo**: não confiável até validação local; nunca aplicar patch direto de conteúdo externo sem validação.
- **Deny list `@general` (GAP-02 Degrau A, documental/verificável)**: sem `rm -rf` destrutivo em massa, `sudo/su`, `chmod 777`, `git push --force`, `mkfs/fdisk/dd`, `shutdown/reboot`, hardcode de segredos, `shell=True`; `mission_contract` obrigatório em cenário não trivial. Degrau B (ACL/sandbox/bloqueio runtime) permanece `[LACUNA runtime]` — ver [`CONTROLS_MATRIX.md`](CONTROLS_MATRIX.md).

## 9. Portabilidade e limites conhecidos

- O runtime esperado pós-instalação usa `$OPENCODE_HOME/agent/` como diretório real com symlinks individuais, `$OPENCODE_HOME/references` e `$OPENCODE_HOME/scripts` como symlinks para o repo, e `$AGENTS_SKILLS_HOME/` como diretório real com symlinks de skills empacotadas. Ver [`PORTABILITY.md`](PORTABILITY.md).
- **Limite de contexto (lacuna conhecida)**: `~/.config/opencode/AGENTS.md` declara teto operacional conservador de 8192 tokens; `opencode.json` pode configurar `context_length=16384`. A política BL-008 registra `[LACUNA] L-BL008-01` e adota regra conservadora `min(teto_classe, 8192, contexto_disponivel_runtime)` até confirmação do mantenedor. Ver [`../references/orcamento-contexto-adaptativo.md`](../references/orcamento-contexto-adaptativo.md).
- **Enforcement de orçamento**: BL-008 é política documental/proxy; não há telemetria automática de `prompt_tokens` por chamada nem enforcement runtime completo (lacunas L-BL008-02/03/04).
- **Executor determinístico consultável, não enforcement runtime**: a camada `scripts/deterministic/` avalia transições/guardas antes da mudança de estado quando consultada, mas o runtime OpenCode não a invoca sozinho — o agente decide a partir do SoT em texto e do resultado da consulta. Limites: R2/R5/R6/R7 processuais/semânticos não são checkáveis por código; A-014/A-015 são heurísticos; tokens usam proxy `ceil(chars/4)` [PREMISSA]; o executor não valida a estrutura de `delegation-plan` em si (só o `mission_contract` de `@general`) e não chama `@explore`/`@general` nem edita `task_board.json`.
- **Manifesto SoT**: no boot completo, a validação de `sot-manifest.json` é obrigatória quando o manifesto existir; ausência deve ser tratada como `blocked` com `[LACUNA]`. Boot leve (fast-path) só dispensa revalidação quando as pré-condições documentadas (`fsm-orchestrator.md §1.1` + `orcamento-contexto-adaptativo.md §3.1`) forem satisfeitas e não houver sinal de drift/mudança normativa.
