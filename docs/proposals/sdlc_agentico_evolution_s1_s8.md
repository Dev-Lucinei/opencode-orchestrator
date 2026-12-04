# Proposta — Evolução SDLC Agêntico (S1–S8)

Status: proposal-quarantined

> **DOCUMENTO NÃO NORMATIVO — PROPOSTA/QUARENTENA**
>
> Este documento registra propostas de evolução do SDLC agêntico do repositório `opencode-orchestrator`. É **não normativo**, potencialmente **stale** e não autoriza promoção de status, implementação implícita, aceite ou conclusão. As regras vigentes permanecem nas fontes canônicas (SoT): [`../../orchestrator-agent.md`](../../orchestrator-agent.md), [`../../references/fsm-orchestrator.md`](../../references/fsm-orchestrator.md), [`../../references/contrato-resumo-subagentes.md`](../../references/contrato-resumo-subagentes.md), [`../../references/delegacao-e-board.md`](../../references/delegacao-e-board.md), [`../../references/autonomia-e-estados.md`](../../references/autonomia-e-estados.md), [`../../references/orcamento-contexto-adaptativo.md`](../../references/orcamento-contexto-adaptativo.md) e [`../ARCHITECTURE.md`](../ARCHITECTURE.md).

## 1. Contexto e baseline

- **Repo:** `/home/lucinei/projetos/opencode-orchestrator` (branch `master`, working tree limpo na baseline de análise).
- **Baseline observada:** commit `e288f0f` (`Merge pull request #2 from Dev-Lucinei/feat/sdlc-systems-analyst`).
- **Motivação:** as propostas S1–S8 foram analisadas em sessão anterior, mas não existiam como backlog/ADR rastreável no repositório. Este artefato registra a proposta para rastreabilidade, sem torná-la normativa.
- **Escopo deste documento:** apenas registro de proposta. Não altera SoTs canônicos, contratos normativos, prompts de agente, scripts ou CI.

## 2. Princípio de classificação

Para evitar ambiguidade de governança e validação, toda capacidade/fatia deve ser classificada explicitamente:

| Classificação | Significado | Evidência mínima esperada | Não confundir com |
|---|---|---|---|
| **Normativo** | Regra/contrato declarado em SoT ou documento normativo aprovado. | Texto normativo versionado + referência canônica + decisão registrada quando aplicável. | Implementação, teste ou enforcement automático. |
| **Verificável** | Existe verificação automatizada ou procedimento repetível que checa conformidade observável. | Script/teste/check, fixture/corpus, comando, log/artefato, critério objetivo de pass/fail. | Garantia semântica completa ou enforcement em runtime. |
| **Runtime-enforced** | O runtime/plataforma impede ou audita a violação no momento da execução. | Evidência direta de runtime (bloqueio, auditoria, policy engine, log de enforcement). | Validador estático, teste de contrato, revisão humana ou convenção de prompt. |

### Distinções obrigatórias

- **Teste de validador ≠ validação de payload real:** teste do validador comprova comportamento do validador (fixtures/casos controlados); validação de payload real comprova conformidade de artefatos produzidos em fluxos reais/representativos.
- **Validação de payload real ≠ enforcement runtime:** validar payload (mesmo real) é verificação ex post/execution-adjacent; enforcement runtime impede/audita no ponto de execução pela plataforma/runtime.
- **Report-only ≠ gate bloqueante:** execução report-only produz sinal observável, mas não bloqueia merge/execução por si só.

## 3. Capacidades e lacunas (baseline proposta)

| Capacidade | Estado observado (baseline) | Classificação atual | Lacuna / risco | Fatia relacionada |
|---|---|---|---|---|
| Contrato de resumo DP-4 | SoT em [`../../references/contrato-resumo-subagentes.md`](../../references/contrato-resumo-subagentes.md); validadores em [`../../scripts/validate-subagent-summary.py`](../../scripts/validate-subagent-summary.py) e [`../../scripts/validate-contract-schemas.py`](../../scripts/validate-contract-schemas.py). | Normativo + parcialmente verificável (report-only) | Possível divergência entre núcleo DP-4/A-014/A-015 e schemas/validadores; `schemas/*.v1.schema.json` e `SCHEMAS_DIR` (definido, mas não utilizado em `validate-contract-schemas.py`) requerem decisão clara. | S1, S2 |
| Gates CI/contratos | CI possui step report-only "Contract validators (report-only)"; matriz em [`../ARCHITECTURE.md`](../ARCHITECTURE.md) §5.3. | Verificável (report-only) | Risco de confundir teste de validador com validação de payload real; passos redundantes/nomes podem gerar falsa confiança. | S2, S3 |
| Validação de payload real | [LACUNA] Sem corpus/pipeline explícito de payload real representativo para DP-4/delegation_plan/mission_contract em modo observável. | Lacuna | Ruído desconhecido, falso positivo/negativo em campo real não medido. | S3 |
| FSM executável mínima | FSM documentada em [`../../references/fsm-orchestrator.md`](../../references/fsm-orchestrator.md); [LACUNA] ausência de guardas/contadores críticos testáveis como módulo executável mínimo nesta proposta. | Normativo (documental) | Regressões de guardas/contadores podem passar sem teste determinístico. | S4 |
| Event log geral | EXT registry existe para consultas externas (`scripts/validate-ext-registry.py`, `scripts/append-ext-registry-v1.py`); [LACUNA] event log geral de auditoria/retomada repo-local. | Parcial (domínio EXT) / Lacuna (geral) | Sem trilha geral versionada para auditoria/retomada; risco de acoplamento indevido ao EXT registry. | S5 |
| Evidência tipada + trace E2E | [LACUNA] extensão DP-4 compatível e template Work Item Trace piloto não registrados como capacidade verificada. | Lacuna | Rastreabilidade ponta a ponta limitada. | S6 |
| Integração `sdlc-systems-analyst` | Arquivo [`../../sdlc-systems-analyst.md`](../../sdlc-systems-analyst.md) existe na raiz; [LACUNA] confirmar roteabilidade/listagem em §2/§4 do Orchestrator e alinhamento DP-4 nesta baseline. | Parcial / [LACUNA] | Drift contratual ou agente não roteável. | S7 |
| Enforcement runtime | Fora do escopo repo-local. | [LACUNA runtime] | Não há evidência direta de bloqueio/auditoria em runtime no repo. | S8 |

## 4. Achados prioritários

| Prioridade | Achado | Impacto | Evidência/observação | Ação proposta |
|---|---|---|---|---|
| P0 | Núcleo contratual DP-4/A-014/A-015 pode divergir entre SoT, validadores e schemas. | Contratos ambíguos, validação inconsistente, promoção prematura de gates. | Presença de dois validadores e `SCHEMAS_DIR` ocioso em `validate-contract-schemas.py`; decisão sobre `schemas/*.v1.schema.json` pendente. | S1: inventariar divergências e registrar decisão explícita. |
| P1 | CI/report-only pode ser lido como validação de payload real. | Falsa confiança operacional. | Step report-only em CI e matriz §5.3 com linguagem técnica; necessidade de explicitar camadas. | S2: higiene documental/CI. |
| P1 | Ausência de corpus de payload real observável. | Ruído/falhas de campo desconhecidos. | Não há fatia/corpus dedicado registrado nesta baseline. | S3 após S1. |
| P2 | FSM sem testes determinísticos mínimos para guardas/contadores críticos. | Regressão silenciosa em regras operacionais. | FSM normativa existe; falta camada executável mínima proposta. | S4. |
| P2 | Falta event log geral repo-local para auditoria/retomada. | Baixa rastreabilidade e retomada difícil. | EXT registry cobre domínio específico, não auditoria geral. | S5 com especificação aprovada; sem acoplar ao EXT registry. |
| P3 | Rastreabilidade E2E e integração de agente especialista podem ter drift. | Lacunas de governança e roteamento. | Necessidade de piloto de trace e verificação de integração do `sdlc-systems-analyst`. | S6, S7. |
| P3 | Enforcement runtime depende de plataforma externa. | Limite estrutural do repo. | Sem controle runtime no repo-local. | S8: registrar `[LACUNA runtime]` até evidência. |

## 5. Roadmap S1–S8

| Fatia | Resultado | Dependências | Owner/agente sugerido | Critério de aceite | Evidência esperada | Riscos/notas |
|---|---|---|---|---|---|---|
| S1 - SoT contratos | Um núcleo DP-4/A-014/A-015; decisão clara sobre `schemas/*.v1.schema.json`. | Nenhuma externa | `code-implementer` + `quality-analyst` | Testes de paridade passam; `validate-subagent-summary.py` e `validate-contract-schemas.py` concordam nos mesmos fixtures; `SCHEMAS_DIR` usado ou removido com decisão documentada. | diff + `pytest -q` + doc de decisão | Não promover gate a bloqueante sem evidência de baixo ruído; registrar `[LACUNA]` se semântica fina não for checkável. |
| S2 - Higiene CI/gates | CI/matriz descrevem corretamente camadas de validação. | S1 recomendada | `quality-gate-scaffold`/`code-implementer` | Step redundante removido/renomeado; docs deixam explícito que teste de validador não valida payload real. | `ci.yml`, `ARCHITECTURE.md`, run CI | Evitar falsa equivalência entre report-only, payload real e enforcement. |
| S3 - Corpus/payload real | Validação de payloads reais em modo observável. | S1 | `quality-analyst` + `code-implementer` | Corpus/fixtures representativos de resumos/delegation_plan/mission_contract; execução não bloqueante com relatório de ruído; caminho de falha definido. | artefato de corpus + log CI + taxa falso positivo/negativo observada | Começar observável; não bloquear antes de calibrar ruído. Separar payload real de fixtures sintéticas de validador. |
| S4 - FSM executável mínima | Guardas/contadores críticos testáveis. | S1 útil | `code-implementer` + `arch-analyst` | Testes determinísticos cobrem R11, D4, G-H3/G-H4/G-H10, fast-path inválido, A-015. | `pytest -q` verde; `scripts/validate-fsm-guards.py` + `scripts/validate-fsm-guards.md` + `tests/test_validate_fsm_guards.py` | Não transformar proposta em engine runtime completa sem decisão; manter escopo mínimo, determinístico e subordinado ao SoT textual (`fsm-orchestrator.md`) para evitar dupla fonte de verdade. |
| S5 - Event log geral | Auditoria/retomada repo-local. | S4 ou especificação aprovada | `code-implementer` + `tech-lead` | Schema versionado, append atômico, idempotência por `event_id`, lock, retenção/redação; domínio separado do EXT registry. | testes concorrência/corrupção/replay; doc schema | Não acoplar ao EXT registry; definir fronteira repo-local vs serviço externo; tratar privacidade/retenção; escopo de maior complexidade operacional (considerar quebrar em spec+schema primeiro e escrita concorrente/lock/replay depois). |
| S6 - Evidência tipada + trace E2E | Rastreabilidade ponta a ponta compatível. | S1, S3 | `planner` + `code-implementer` | Extensão DP-4 compatível; template Work Item Trace adotado em pelo menos 1 fluxo piloto. | schema/doc + exemplo validado | Manter compatibilidade com DP-4; piloto não implica rollout global. |
| S7 - Integração do agente | `sdlc-systems-analyst` roteável e sem drift contratual. | Nenhuma | `code-implementer` | Agente listado em §2/§4 do Orchestrator; DP-4 alinhado ao SoT; fronteira de papel documentada; lint passa. | diff + `lint_prompts.py` | Verificar antes de editar; evitar duplicar regra normativa fora dos SoTs. |
| S8 - Enforcement runtime | Capacidade técnica fora do repo. | Owner/runtime | Runtime OpenCode/plataforma | Evidência direta de bloqueio/auditoria em runtime. | evidência de runtime; até lá `[LACUNA runtime]` | Não declarar enforcement por existência de prompt/validador; depende de owner/plataforma externa. |

## 6. Riscos e fronteiras

- **Repo-local vs runtime/serviço externo vs decisão humana:** este repo pode definir contratos, scripts, docs e gates verificáveis; não pode, sozinho, provar enforcement runtime/plataforma. Decisões de promoção, aceite e política permanecem humanas quando classificadas como Classe C.
- **Event log geral ≠ EXT registry:** o EXT registry cobre consultas externas; um event log geral de auditoria/retomada deve ter domínio, schema e governança próprios, sem acoplamento implícito.
- **Teste de validador ≠ validação de payload real ≠ enforcement:** manter as três camadas separadas em docs, CI e critérios de aceite.
- **Report-only antes de bloqueante:** promoção a gate bloqueante exige evidência de baixo ruído, fixtures estáveis, decisão registrada e sincronização de matriz/CI/pre-commit/branch protection conforme classe aplicável.
- **Não normatividade:** este documento não altera precedência dos SoTs, não cria obrigação operacional e não deve ser citado como fonte canônica.

## 7. Próximo passo recomendado

Abrir **S1** com um inventário objetivo de divergências DP-4/A-014/A-015 entre SoT, validadores e schemas, e registrar decisão explícita sobre `schemas/*.v1.schema.json` (usar, versionar e alinhar `SCHEMAS_DIR`; ou remover/redefinir com decisão documentada). A saída de S1 deve incluir diff, `pytest -q` e documento de decisão, sem promover enforcement/gates além do escopo aprovado.

## 8. Referências

- [`../proposals/README.md`](README.md) — quarentena de propostas não normativas.
- [`../ARCHITECTURE.md`](../ARCHITECTURE.md) — arquitetura e matriz de gates P0.
- [`../../orchestrator-agent.md`](../../orchestrator-agent.md) — prompt/spec operacional do Orchestrator.
- [`../../references/contrato-resumo-subagentes.md`](../../references/contrato-resumo-subagentes.md) — SoT DP-4/R1-R11/A-014/A-015.
- [`../../references/fsm-orchestrator.md`](../../references/fsm-orchestrator.md) — SoT FSM.
- [`../../references/delegacao-e-board.md`](../../references/delegacao-e-board.md) — SoT delegação/board.
- [`../../scripts/validate-subagent-summary.py`](../../scripts/validate-subagent-summary.py) — validador de resumo DP-4.
- [`../../scripts/validate-contract-schemas.py`](../../scripts/validate-contract-schemas.py) — validador de contratos/schemas.
- [`../../.github/workflows/ci.yml`](../../.github/workflows/ci.yml) — workflow CI.
