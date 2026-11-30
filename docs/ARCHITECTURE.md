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

## 2. Diagrama de arquitetura

```mermaid
flowchart TD
    U[Usuário] --> O[Orchestrator Agent\nprimary / coordenador-auditor]

    O --> B[Boot obrigatório\nAGENTS.md + skills + SoTs + projeto-alvo]
    B --> FSM

    subgraph FSM[FSM de Orquestração F_IN..F_SYN]
        FIN[F_IN\nIngestão, A/B/C, escopo, socrático curto]
        FCTX[F_CTX\nOrçamento C0-C6, P0-P2, refs decisão/evidência]
        FPLAN[F_PLAN\nTask graph, complexidade, WIP=1, paralelo 3-5]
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

    FROUTE --> EXP[@explore\nleitura pura]
    FROUTE --> SPEC[Especialistas Categoria B\ncode, arch, core, data, quality,\ngovernance, planner, session-commit,\nquality-gate-scaffold, skillhub-invoker,\nskill-library-manager, gerente-* , tech-lead]
    FROUTE --> GEN[@general\núltimo recurso / skills sem especialista dedicado]

    SPEC --> GATES[Contratos e gates\nR1-R11 + expected_evidence\nG-H1..G-H10\nG0..G5 quando código]
    GEN --> GATES
    EXP --> GATES
    GATES --> FVAL

    SK[Skills em $AGENTS_SKILLS_HOME\npayload sob demanda\ncarregar por path/seções necessárias] -.-> SPEC
    SK -.-> GEN

    EXT[Consulta externa / navegação web\nbrowse primário: tools.browse.*\nkimi-webbridge fallback\nexternal-agent-consultation] -.->|P0-P5 / gates de segurança| GEN
    EXT -.->|fallback E2E quando aplicável| SPEC

    SOT[Referências SoT\nreferences/*.md\nsot-manifest.json quando existir] -.-> O
    SOT -.-> GATES
```

## 3. Modus operandi

### 3.1 Boot obrigatório

Conforme [`../orchestrator-agent.md`](../orchestrator-agent.md):

1. **Ambiente OpenCode**: confirmar `~/.config/opencode/AGENTS.md` e listar skills em `$AGENTS_SKILLS_HOME/`.
2. **SoTs do orchestrator**: confirmar refs de §5; se existir `$OPENCODE_HOME/references/sot-manifest.json`, validar sob demanda com `python3 $HOME/.opencode/scripts/validate-sot-manifest.py --manifest $HOME/.opencode/references/sot-manifest.json` em suspeita de drift/mudança normativa. Manifesto ausente => `blocked` com `[LACUNA]`; `sha256 mismatch` => reconciliar e atualizar com `--update` se legítimo.
3. **Projeto-alvo**: se houver `Makefile`, rodar `make lint` quando aplicável; se falhar, parar antes de editar código. Preferir MCP/CLI de tracking do projeto para leitura de estado antes de editar arquivos.
4. **Aceitar demandas** somente após boot concluído.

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
| `F_PLAN` | Context pack, domínio | `task_graph` com complexidade, dependências, estratégia, WIP=1 | Plano formal de alta complexidade exige aprovação antes de executar |
| `F_ROUTE` | Task graph, catálogo | `dispatch_plan` com agente, prompt mínimo, paths/IDs, timeout, evidência esperada | Especialista antes de `@general`; skill conhecida despacha direto |
| `F_EXEC` | Dispatch plan | `exec_result` com status bruto, artefatos, logs, timeout | Timeouts: 10s leitura, 60s análise, 300s testes/build |
| `F_VAL` | Exec result + R1-R11 | `validation_decision`: aceitar/redelegar/escalar/continuar/replanejar/bloquear | Resumo inválido => redelegar 1x; persistindo, escalar; G-H1..G-H10 |
| `F_SYN` | Decisão + evidências | Resposta final com dimensões, status, evidência, riscos, próxima ação | `done != completed != approved`; `human_gate_status=recorded != approved` |

Atalhos: `F_IN/F_CTX` podem ir direto a `F_SYN` em bloqueio Classe C ou `[LACUNA]` crítica.

### 3.4 Delegação, WIP e paralelismo

Fontes: [`../orchestrator-agent.md`](../orchestrator-agent.md), [`../references/delegacao-e-board.md`](../references/delegacao-e-board.md).

- **WIP**: 1 por subagente.
- **Paralelismo**: apenas 3-5 tarefas independentes sem arquivos em comum.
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
| `flaky/ambiente` | Retry com diagnóstico | Até 3 |
| `lógica` | 1ª: correção direcionada; 2ª/retry cego: PSIO antes de consulta externa | Nunca retry cego |
| `degradado` | Seguir com risco/limitação explícita | Declarar degradação |
| `crítico` | Parar e escalar | Imediato |

Precedência `P0..P5` (FSM): crítico/segurança > gate Classe C > contexto excedido > 2ª falha lógica/PSIO > divergência entre gestores > consulta externa §3.8. Conteúdo externo é `externa_nao_validada` até validação local; após validação, `confirmada_localmente` com refs.

### 3.7 Validação e síntese `F_SYN`

Fontes: [`../references/contrato-resumo-subagentes.md`](../references/contrato-resumo-subagentes.md), [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md).

- Todo subagente deve retornar Resumo com `status`, `evidencia`, `pendencias`, `proxima_acao` (R1-R11).
- `done` exige evidência verificável; `blocked/partial` exigem bloqueios/riscos e próxima ação.
- Resumo ausente/inválido: re-delegar 1x; persistindo, escalar.
- `F_SYN` reporta dimensões ortogonais: Decidido, Executado, Evidência, Aceite/Gate humano; inclui `status`, `evidencia`, `riscos`, `proxima_acao`, `Sua ação?`.

## 4. Mapa de subagentes e domínios

O catálogo abaixo reflete os 16 agentes versionados na raiz (além do orchestrator primário) e os destinos de delegação descritos em [`../orchestrator-agent.md`](../orchestrator-agent.md) e [`../README.md`](../README.md).

| Subagente | Categoria | Domínio principal | Skill/payload de apoio |
|---|---|---|---|
| `@explore` | Leitura pura | Varreduras, busca de código/specs | — |
| `code-implementer` | Especialista B | Código novo, refatoração, bugs | Skill específica do projeto quando aplicável |
| `session-commit` | Especialista B | Commits granulares por contexto | — |
| `quality-gate-scaffold` | Especialista B | Testes, lint, typecheck, CI/CD gates | — |
| `quality-analyst` | Especialista B | Auditoria de qualidade; validação UI/E2E/navegador quando roteado | `browse` primário; `kimi-webbridge` fallback |
| `governance-analyst` | Especialista B | Governança, conformidade, quality gates | — |
| `arch-analyst` | Especialista B | Arquitetura, dependências, integrações | — |
| `core-analyst` | Especialista B | Implementação real vs documentação | — |
| `data-analyst` | Especialista B | Dados, ML, pipelines | — |
| `planner` | Especialista B | PSD/planejamento, requisitos, backlog | — |
| `skill-library-manager` | Especialista B | Descoberta/roteamento de skills locais (path desconhecido) | `$AGENTS_SKILLS_HOME/` |
| `skillhub-invoker` | Especialista B | Skills remotas SkillHub | — |
| `gerente-projeto` | Especialista B | Escopo, cronograma, riscos, governança | — |
| `gerente-produto` | Especialista B | Backlog, valor, critérios de aceite | — |
| `tech-lead` | Especialista B | Saúde técnica, ADRs, CI/CD, liderança técnica | — |
| `prompt-architect` | Especialista B (catálogo) | Engenharia de prompts/contexto determinístico | — (formato canônico próprio) |
| `@general` | Categoria C | Último recurso; escrita+bash restrito; execução de skills sem especialista dedicado | Skills por path; `mission_contract` obrigatório quando aplicável |

> Observação: `prompt-architect` está presente no catálogo de agentes da raiz e no runtime, mas não aparece na tabela de domínios §4 do `orchestrator-agent.md` atual; é listado aqui por existir no repositório. `[LACUNA]` de alinhamento documental pode ser tratada em revisão futura do orchestrator.

## 5. Referências SoT e scripts relevantes

### 5.1 Referências (`references/`)

| Referência | Papel |
|---|---|
| [`../references/fsm-orchestrator.md`](../references/fsm-orchestrator.md) | FSM `F_IN..F_SYN`, guardas `G-H1..G-H10`, precedência `P0..P5`, template `F_SYN` |
| [`../references/contrato-resumo-subagentes.md`](../references/contrato-resumo-subagentes.md) | Contrato R1-R11 do Resumo do Subagente; distinção `done/completed/approved` |
| [`../references/delegacao-e-board.md`](../references/delegacao-e-board.md) | `delegation_plan`, `mission_contract`, `context_budget`, bridge de board condicional |
| [`../references/autonomia-e-estados.md`](../references/autonomia-e-estados.md) | Classes A/B/C, anti-microconfirmação, estados do subagente, taxonomia de falhas |
| [`../references/orcamento-contexto-adaptativo.md`](../references/orcamento-contexto-adaptativo.md) | C0-C6, P0-P5, truncamento, fast-path, lacunas BL-008 |
| [`../references/contrato-missao-general.md`](../references/contrato-missao-general.md) | Missão obrigatória para `@general` em cenários não-triviais/web/skill |
| [`../references/handoff-gestao.md`](../references/handoff-gestao.md) | Payloads e protocolo de divergência entre PM/PO/TL |
| [`../references/padrao-autorizacao-envio-externo.md`](../references/padrao-autorizacao-envio-externo.md) | Autorização/sanitização para envio externo (consultar sob demanda) |
| [`../references/implementer-checklist.md`](../references/implementer-checklist.md) | Checklist operacional do `code-implementer` |
| [`../references/analyst-template.md`](../references/analyst-template.md) | Template base para agentes analistas |
| [`../references/planner-templates.md`](../references/planner-templates.md) | Templates de planejamento/backlog |
| [`../references/prompt-architect-spec.md`](../references/prompt-architect-spec.md) | Especificação do `prompt-architect` |
| `../references/sot-manifest.json` | Manifesto SoT (quando existir); validação sob demanda, não assumir presença |

### 5.2 Scripts (`scripts/`)

Fonte: [`../scripts/README.md`](../scripts/README.md) e arquivos em `scripts/`.

| Script | Finalidade |
|---|---|
| `scripts/lint_prompts.py` | Lint de frontmatter/referências de prompts `.md` da raiz; valida manifesto SoT antes de prompts |
| `scripts/githooks/pre-commit` | Hook versionado que executa `lint_prompts.py` e bloqueia commit em erro |
| `scripts/validate-sot-manifest.py` | Valida existência/SHA-256 de SoTs ativas; pode atualizar manifesto com `--update` |
| `scripts/validate-subagent-summary.py` | Validador opcional de Resumo do Subagente (R1-R11) |
| `scripts/validate-ext-registry.py` | Validação de registro de consultas externas (EXT registry) |
| `scripts/append-ext-registry-v1.py` | Append no registro de consultas externas (v1) |

## 6. Skills como payload sob demanda

Skills em `$AGENTS_SKILLS_HOME/` são **payload de apoio**, não destino direto de delegação. O Orchestrator passa o caminho da skill; o delegado carrega apenas seções necessárias. Cópia integral só quando o contrato da skill exigir execução isolada e o orçamento permitir.

No repositório (S3 parcial, ver [`PORTABILITY.md`](PORTABILITY.md)): `critica-construtiva`, `external-agent-consultation`, `kimi-webbridge`, `knowledge-graph-extractor`, `monitor-opencode`, `notas-revisao-tecnica`, `psio-diagnostico-iterativo`. Skills `grill-me` e `writing-for-agents` são excluídas do pacote público, mas podem existir localmente.

## 7. Consulta externa e navegação browser

- **Primário**: OpenCode `browse` (`tools.browse.*`).
- **Fallback**: `kimi-webbridge` quando `browse` indisponível ou com limitação comprovada.
- **Protocolo/gates**: `external-agent-consultation` para consulta web estruturada; respeitar P0-P5, sanitização e autorização de envio externo.
- **Rótulo de confiança**: output externo/web é `externa_nao_validada` até validação local (`file:`/`cmd:`/`test:`); depois `confirmada_localmente`.
- **Rastreabilidade**: registrar artefatos em `/tmp/opencode/external-consult/` ou path rastreável, conforme contrato operacional.

## 8. Convenções e guardrails

- **Links clicáveis**: em chat/docs Markdown, usar `[basename](file:///caminho/absoluto)`. **Exceção**: em JSON/APIs estruturadas, usar caminho absoluto puro.
- **Evidência verificável**: preferir `arquivo:linha`, comandos, exit codes, contagens e paths. Não inventar resultados.
- **Lacunas**: usar `[LACUNA]`/`[NECESSITA VERIFICAÇÃO]` quando dado ausente/incerto; não inferir silenciosamente.
- **Semântica de status**: `done != completed != approved`; gate humano registrado != aceite de valor PO.
- **Output externo**: não confiável até validação local; nunca aplicar patch direto de conteúdo externo sem validação.
- **Deny list `@general`**: sem `rm -rf` destrutivo em massa, `sudo/su`, `chmod 777`, `git push --force`, `mkfs/fdisk/dd`, `shutdown/reboot`, hardcode de segredos, `shell=True`.

## 9. Portabilidade e limites conhecidos

- O runtime esperado pós-instalação usa `$OPENCODE_HOME/agent/` como diretório real com symlinks individuais, `$OPENCODE_HOME/references` e `$OPENCODE_HOME/scripts` como symlinks para o repo, e `$AGENTS_SKILLS_HOME/` como diretório real com symlinks de skills empacotadas. Ver [`PORTABILITY.md`](PORTABILITY.md).
- **Limite de contexto (lacuna conhecida)**: `~/.config/opencode/AGENTS.md` declara teto operacional conservador de 8192 tokens; `opencode.json` pode configurar `context_length=16384`. A política BL-008 registra `[LACUNA] L-BL008-01` e adota regra conservadora `min(teto_classe, 8192, contexto_disponivel_runtime)` até confirmação do mantenedor. Ver [`../references/orcamento-contexto-adaptativo.md`](../references/orcamento-contexto-adaptativo.md).
- **Enforcement de orçamento**: BL-008 é política documental/proxy; não há telemetria automática de `prompt_tokens` por chamada nem enforcement runtime completo (lacunas L-BL008-02/03/04).
- **Manifesto SoT**: `sot-manifest.json` pode não existir; ausência deve ser tratada como `blocked` com `[LACUNA]` no boot quando aplicável à verificação.