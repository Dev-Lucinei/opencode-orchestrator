# Plano de implementação: capacidades INTERNAS subutilizadas do opencode-orchestrator

Status: proposal-quarantined

> **Status:** proposta não normativa (`proposal-quarantined`) — aguarda decisão humana.
> **Data:** 2026-12-05
> **Base:** `master @ 4941d5c` + artefatos não commitados (`docs/FUNCTIONAL_MAP.md`, `scripts/functional-map-audit.py`, `tests/test_functional_map_audit.py`, `docs/proposals/plano-adocao-ferramentas-subutilizadas.md`).
> **Escopo:** planejamento das capacidades **repo-owned** (`scripts/`, `skills/`, prompts de subagente, `.github/workflows`, gates do Makefile/CI/pre-commit, comandos/flags e guardas da FSM). **Não** altera SoT (`references/sot-manifest.json`), código, gates ou branch protection.
> **Fora de escopo:** ferramentas externas do runtime (MCP `browse`, `sdlc-mcp`, `automation`, `prompt-compressor`, `websearch`, `generate_image/video`, `opencode` worktree). Essas estão cobertas por [`plano-adocao-ferramentas-subutilizadas.md`](plano-adocao-ferramentas-subutilizadas.md); aqui apenas referenciadas quando há interface.
> **Fontes canônicas consultadas:** `docs/ARCHITECTURE.md` (§5.3 matriz de gates), `docs/CONTROLS_MATRIX.md`, `Makefile`, `.github/workflows/{ci,gate-metrics,s3-cadence}.yml`, `scripts/githooks/pre-commit`, `scripts/README.md`, `scripts/validate-fsm-guards.md`, `references/sot-manifest.json`, `docs/loops/*-loop.md`, `docs/FUNCTIONAL_MAP.md`.

## 1. Objetivo

Identificar capacidades internas que **existem** no repo mas **não estão ligadas** a superfícies de execução (Makefile/CI/pre-commit), gates, fluxos ou testes; e produzir um plano incremental com decisão explícita por item (**Adotar / Adiar / Rejeitar**), MoSCoW, fatias verificáveis, requisitos EARS, riscos e delegação. Não se remapeia funcionalidade: `docs/FUNCTIONAL_MAP.md` (116 entradas, `open_gaps=0`) já é o inventário.

## 2. Critério de "subutilizado" (aplicado)

Uma capacidade é **subutilizada** quando, apesar de existir, não é exercitada por nenhuma superfície de execução/gate/fluxo/teste, ou tem uso apenas parcial:

- script com **0-1 refs executáveis** (Makefile, `.github/`, `scripts/githooks/`, `install/`, prompts raiz, `references/`, `skills/`; exclui docs e tests);
- **flag/subcomando nunca chamado**;
- **validator sem teste negativo**;
- **gate report-only sem prazo/critério de promoção**;
- **skill sem dispatch real**;
- **guarda FSM definida sem teste**;
- **workflow sem uso programado**.

Classificação: `subutilizado` (0 refs) · `parcial` (1 ref ou usado só em report-only/sem teste) · `plenamente usado` · `novo-legítimo` (criado por loop recente; ausência de wiring não é dívida, mas é decisão a tomar).

**Medição reprodutível** (contagens de refs por script, excluindo `docs/`, `tests/`, `__pycache__`):

```bash
for f in $(ls scripts/*.py scripts/ralph-loop/* | xargs -n1 basename); do
  n=$(grep -rl --exclude-dir=.git --exclude-dir=docs --exclude-dir=tests \
        --exclude-dir=__pycache__ -F "$f" . | wc -l)
  echo "$n  $f"
done | sort -n
```

> O script conta a **própria** definição; portanto `debt-audit.py` e `functional-map-audit.py` exibem `1`, mas têm **0 refs externas** (só docs). Interprete `1` como 0 externo.

## 3. Inventário-diagnóstico

Contagens de base: **19 scripts** (17 `*.py` + 2 `*.sh` do `ralph-loop`), **10 skills**, **3 workflows**, **17 prompts de subagente** (raiz, exceto docs), **16 arquivos de teste**, **22 targets do Makefile**, **116 entradas** no mapa funcional.

| # | Item | Tipo | Onde é referenciado | Classificação | Veredito | MoSCoW |
|---|---|---|---|---|---|---|
| I-01 | `scripts/functional-map-audit.py` | script | Só `docs/FUNCTIONAL_MAP.md` + loop; **0 refs executáveis** | subutilizado (novo-legítimo) | **Adotar** (target Makefile + step CI report-only após commitar o mapa) | **SHOULD** |
| I-02 | `scripts/debt-audit.py` | script | Só `docs/loops/enforcement-observability*` + ADR; **0 refs executáveis** | subutilizado (novo-legítimo) | **Adotar** target; **Adiar** CI | **COULD** |
| I-03 | `scripts/append-ext-registry-v1.py` | script | 1: `skills/external-agent-consultation/workflows/consultar-agente-externo.md` | parcial | **Adotar** `make ext-append-dry-run` (paridade com `event-append-dry-run`) | **SHOULD** |
| I-04 | `scripts/ralph-loop/setup-ralph-loop.sh`, `stop-hook.sh` | script | 1 doc: `references/ralph-executor-policy.md`; **não instalados** (`install/` sem ref) | parcial | **Adiar** (Ralph experimental; sem runner aprovado) | **WON'T (agora)** |
| I-05 | `scripts/gate-readiness.py` | script | 2: `gate-metrics.yml`, `debt-audit.py`; **sem target local** | parcial | **Adotar** target `make gate-readiness` (artifact local, `[LACUNA]` se ausente) | **COULD** |
| I-06 | Guardas FSM `G-H1..G-H10` vs `validate-fsm-guards.py` | guarda | Makefile + CI report-only + teste; cobertura mínima documentada (G-H3/G-H4/G-H10, R11, D4, FAST_PATH, A-015) | parcial | **Adiar** (escopo S4 mínimo explícito; novas fixtures quando a FSM evoluir) | **COULD** |
| I-07 | `validate-event-log.py`, `append-event-log.py`, `validate-ext-registry.py` | gate | Makefile + CI report-only + teste negativo | parcial | **Adiar** promoção a bloqueante | **COULD** |
| I-08 | `scripts/validate-gates-matrix.py` | gate | Makefile + CI report-only + teste | parcial | **Adiar** promoção | **COULD** |
| I-09 | `scripts/validate-s3-corpus-report.py` | gate | Makefile + CI report-only + `s3-cadence` + teste | parcial | **Adiar** promoção | **COULD** |
| I-10 | `validate-contract-schemas.py`, `validate-subagent-summary.py` | gate | Makefile + CI report-only + teste; **critério de promoção já documentado** (§5.3) | parcial | **Adiar** promoção (já tem critério; falta janela de evidência) | **COULD** |
| I-11 | `scripts/emit-fsyn-event.py` | comando/FSM | `orchestrator-agent.md` + `references/fsm-orchestrator.md` §5 + teste; **fail-open, não enforça** | parcial | **Adiar** enforcement | **COULD** |
| I-12 | workflows `gate-metrics.yml`, `s3-cadence.yml` | workflow | Agendados (semanal) + `workflow_dispatch`; **sem alerta em falha** (só artefato) | parcial | **Adiar** alerta (issue em falha) | **COULD** |
| I-13 | 10 skills (`skills/*/SKILL.md`) | skill | Todas referenciadas 4-14× em prompts/references | plenamente usado | **Manter** (sem ação) | — |
| I-14 | 17 prompts de subagente | subagente | Todos citados em `orchestrator-agent.md` | plenamente usado | **Manter** | — |
| I-15 | `lint_prompts`, `validate-sot-manifest`, `validate-architecture-contract`, `validate-skills` | gate | Makefile + CI **bloqueante** + pre-commit | plenamente usado | **Manter** | — |
| I-16 | Makefile `update`, `s3-baseline`, `precommit`, `secrets`, `shellcheck` | comando | Manual/best-effort por design | plenamente usado | **Manter** | — |
| I-17 | Novo workflow dedicado para auditorias funcionais | workflow | Não existe | — | **Rejeitar** (usar step report-only no `ci.yml`; evitar gold plating) | **WON'T** |

**Resumo do diagnóstico:** dos 19 scripts, 2 têm 0 refs externas (I-01, I-02; ambos novo-legítimos), 5 têm 1 ref ou uso só documental/parcial (I-03, I-04, I-05, I-11 e os report-only I-06..I-10), e o restante está plenamente wired. Nenhuma skill ou prompt de subagente está órfão. O gap dominante não é "ferramenta sem uso", e sim **gates report-only sem critério/janela de promoção padronizado** e **auditores de loop sem target de descoberta**.

## 4. Casos de uso concretos

### 4.1 I-01 `functional-map-audit` (Adotar)
- **Onde entra:** target `make functional-map-audit` e step report-only em `ci.yml` (`continue-on-error: true`), após `docs/FUNCTIONAL_MAP.md` estar commitado.
- **Benefício:** impede o mapa de virar documento morto; o check externo do loop vira sinal de PR contínuo (`open_gaps>0` ⇒ exit 2 visível).
- **Risco:** depende do mapa commitado; se `docs/FUNCTIONAL_MAP.md` divergir do filesystem, o step falha (desejado, mas ruidoso). Mitigação: report-only + `make` target local.

### 4.2 I-02 `debt-audit` (Adotar target, Adiar CI)
- **Onde entra:** target `make debt-audit` no Makefile.
- **Benefício:** descoberta do check do loop sem depender de conhecimento tribal.
- **Risco:** roda `make audit` (timeout 180s) e codifica a fórmula de **um** loop; colocá-lo no CI acoplaria o CI ao estado de um loop específico. Por isso CI fica **adiado**.

### 4.3 I-03 `append-ext-registry-v1` (Adotar)
- **Onde entra:** target `make ext-append-dry-run` espelhando `event-append-dry-run` (dry-run, sem escrever registry real).
- **Benefício:** paridade de tratamento Event Log vs EXT registry; dry-run testável.
- **Risco:** criar fixture de evento EXT se ainda não existir (verificar `tests/fixtures/ext-registry/`).

### 4.4 I-05 `gate-readiness` (Adotar target)
- **Onde entra:** target `make gate-readiness` com `--artifact` de um path local (ex.: `/tmp/opencode/gate-metrics.json`); se ausente, o script já retorna `[LACUNA]`/exit 3 (não inventa dados).
- **Benefício:** permite ao mantenedor calcular prontidão localmente antes de decidir promoção (Classe C).

### 4.5 I-06..I-12 (Adiar com critério)
- **Onde entrariam:** promoção de gates a bloqueante (Classe C), fixtures FSM adicionais, alerta de workflow, enforcement do event log.
- **Por que adiar:** falta evidência/janela (`gate-readiness` READY), ou dependem de decisão humana de Classe C, ou de runtime não comprovado (`[LACUNA runtime]`, Degrau B).

## 5. Requisitos (EARS) e critérios de aceite literais

### RF-01 — Descoberta e sinal do auditor de mapa funcional (I-01)
> WHEN `docs/FUNCTIONAL_MAP.md` estiver presente no repositório, THE SYSTEM SHALL expor `make functional-map-audit` e executar o auditor como step **report-only** no job `p0-contracts` do `ci.yml`.

**Aceite:**
- `make -n functional-map-audit` imprime `python3 scripts/functional-map-audit.py --root .` (ou equivalente).
- `python3 scripts/functional-map-audit.py --root . --json` retorna `open_gaps` como inteiro (exit 0 se 0; exit 2 se >0).
- `grep -n 'functional-map-audit' .github/workflows/ci.yml` ≥1, dentro de step com `continue-on-error: true`.
- `python3 scripts/lint_prompts.py --root . --verbose` exit 0.

### RF-02 — Descoberta do auditor de dívida (I-02)
> THE SYSTEM SHALL expor `make debt-audit` sem incluí-lo no CI enquanto o loop `enforcement-observability` for o único consumidor.

**Aceite:**
- `make -n debt-audit` imprime a invocação de `scripts/debt-audit.py`.
- `grep -n 'debt-audit' .github/workflows/*.yml` retorna **zero** (adiado por decisão).

### RF-03 — Paridade de dry-run do EXT registry (I-03)
> WHEN o mantenedor executar `make ext-append-dry-run`, THE SYSTEM SHALL validar um evento EXT e checar idempotência **sem** escrever o registry real.

**Aceite:**
- `make ext-append-dry-run` exit 0 e **não** cria/altera registry versionado.
- `git status --porcelain` não lista arquivo de registry após o comando.
- `python3 -m pytest -q tests/test_wired_validators.py` continua verde.

### RF-04 — Prontidão de gate calculável localmente (I-05)
> WHEN um artifact `gate-metrics` local for fornecido, THE SYSTEM SHALL permitir `make gate-readiness` e emitir `READY`/`NOT_READY`; IF o artifact estiver ausente, THEN THE SYSTEM SHALL declarar `[LACUNA]` (exit 3) sem inventar dados.

**Aceite:**
- `make gate-readiness ARTIFACT=/tmp/opencode/gate-metrics.json` repassa o path ao script.
- Com artifact inexistente: exit 3 e mensagem `[LACUNA]`.
- `python3 -m pytest -q tests/test_gate_readiness.py` verde.

### RF-05 — Padronizar critério de promoção dos gates report-only (I-06..I-10)
> THE SYSTEM SHALL documentar, para cada gate report-only de §5.3, owner, cadência e critério objetivo de promoção (referenciando `gate-readiness.py`), sem promovê-los.

**Aceite:**
- `grep -c 'Prontidão de promoção\|Critérios objetivos de promoção' docs/ARCHITECTURE.md` ≥ número de gates report-only documentados.
- `python3 scripts/validate-gates-matrix.py --root . --verbose` exit 0 (anti-drift).
- Nenhum item marcado como bloqueante sem decisão Classe C registrada.

### RF-06 — Rejeição explícita de gold plating (I-17)
> THE SYSTEM SHALL NOT criar workflow dedicado para auditorias de mapa/dívida enquanto um step report-only no `ci.yml` bastar.

**Aceite:**
- `ls .github/workflows/` permanece com 3 arquivos (ou aumento justificado por PR que também atualize §5.3 e `validate-gates-matrix`).

## 6. Faseamento incremental

**Baseline F0** (executar e registrar antes de qualquer fatia):

```bash
git rev-parse HEAD
python3 scripts/lint_prompts.py --root . --verbose
python3 scripts/validate-sot-manifest.py --manifest references/sot-manifest.json
python3 -m pytest -q
make shellcheck
python3 scripts/validate-gates-matrix.py --root . --verbose
```

| Fatia | Entrega | Check determinístico | Baseline | Rollback | PERT O/M/P (h) → E = ((O+4M+P)/6)×1,3 |
|---|---|---|---|---|---|
| **S1** (RF-01, I-01) | Target `functional-map-audit` + step report-only no CI | `make -n functional-map-audit`; `grep` no `ci.yml`; lint | F0 verde + mapa commitado | `git revert` da fatia | 1/2/4 → **2,8** |
| **S2** (RF-02, I-02) | Target `debt-audit` (sem CI) | `make -n debt-audit`; `grep` CI = 0 | F0 verde | revert | 1/1/2 → **1,5** |
| **S3** (RF-03, I-03) | Target `ext-append-dry-run` + fixture EXT | `make ext-append-dry-run`; `git status` limpo; pytest | F0 verde | revert | 1/2/3 → **2,4** |
| **S4** (RF-04, I-05) | Target `gate-readiness` com `ARTIFACT` | `make gate-readiness`; exit 3 com `[LACUNA]`; pytest | F0 verde | revert | 1/2/4 → **2,8** |
| **S5** (RF-05, I-06..I-10) | Linhas de critério de promoção em §5.3/CONTROLS_MATRIX (doc-only, Classe B) | `validate-gates-matrix`; grep dos critérios | F0 verde | revert docs | 2/4/6 → **5,2** |
| **S6** (RF-06, I-17) | Registro da rejeição (este plano) | `ls .github/workflows` mantém 3 | — | n/a | 1/1/1 → **1,3** |

**Total estimado (PERT+30%): ~16 h.** Ordem por impacto/esforço: **S1 → S3 → S2 → S4 → S5 → S6** (S1 e S3 têm maior valor/risco; S5 é doc-only mas toca governança e depende de decisão humana).

## 7. Riscos e guardrails

| Risco | Guardrail |
|---|---|
| Promover gate report-only sem decisão | Promoção é **Classe C**: exige `gate-readiness` `READY` + decisão registrada + atualização sincronizada (§5.3/CI/Makefile/pre-commit/branch protection). Este plano **não** promove nada. |
| Prometer enforcement sem prova | Manter `[LACUNA runtime]` (Degrau B, `docs/proposals/s8-runtime-enforcement-lacuna.md`); não rotular `Runtime-enforced` em `CONTROLS_MATRIX.md` sem evidência reproduzível. |
| Regressão de gates P0 | Toda fatia exige F0 verde; `p0-contracts` + `secret-scan` não podem regredir. |
| Mapa funcional divergir do filesystem | `functional-map-audit` é report-only no CI; divergência aparece como sinal, não bloqueia merge. |
| `debt-audit` acoplar CI a um loop | Mantê-lo fora do CI (Adiado) até haver política geral de auditoria de loops. |
| Orçamento 8192 (BL-008) | Fatias são pequenas e de baixo contexto; registrar truncamento R8-R10 quando aplicável; `[LACUNA] L-BL008-01` permanece. |
| Portabilidade | Sem paths pessoais absolutos; usar `$OPENCODE_HOME`, `$AGENTS_SKILLS_HOME`, `$OPENCODE_CONFIG_DIR` e paths relativos ao repo. |
| Mudança de SoT | Qualquer alteração em `references/sot-manifest.json` ou SoT textual é **Classe C** (`--update` + aprovação humana). |
| Workflow adicional = gold plating | Rejeitado (I-17); reutilizar `ci.yml` report-only. |

## 8. Dependências e decisões humanas

1. **Commitar** `docs/FUNCTIONAL_MAP.md`, `scripts/functional-map-audit.py` e `tests/test_functional_map_audit.py` antes de S1 (senão o step do CI falha por mapa ausente).
2. **Confirmar** se S5 (doc-only em `ARCHITECTURE.md`/`CONTROLS_MATRIX.md`) é Classe B ou toca SoT (Classe C).
3. **Decidir** se `debt-audit` permanece ferramenta de loop (Adiar CI) ou vira auditoria geral (reavaliar).
4. **Definir** o path convencionado do artifact `gate-metrics` para uso local em S4.
5. **Confirmar** se o Ralph (`setup-ralph-loop.sh`/`stop-hook.sh`) será instalado/suportado (hoje Adiado).
6. **Resolver** `[LACUNA] L-BL008-01` (8192 vs 16384) com o mantenedor.

## 9. Métrica de sucesso

- **Wiring verificável:** 100% dos itens marcados *Adotar* têm ≥1 evidência `file:`/`cmd:` no repo e um check determinístico.
- **Sem regressão:** `lint`, `validate-sot-manifest`, `validate-gates-matrix`, `pytest` e `shellcheck` permanecem verdes em todas as fatias; 0 regressões P0.
- **Report-only disciplinado:** todo gate report-only tem owner, cadência e critério de promoção documentados; nenhuma promoção implícita.
- **Sem gold plating:** 0 workflows novos sem PR sincronizado com §5.3.
- **Prazo de avaliação:** revisar em 30 dias ou após 10 execuções de CI (o que ocorrer por último), usando o artifact de `gate-metrics`.

## 10. Delegação sugerida (`delegation_plan`)

| Fatia | Subagente | Objetivo | Evidência esperada |
|---|---|---|---|
| S1 | `quality-gate-scaffold` | Criar target Makefile + step report-only no `ci.yml` | diff `Makefile`/`ci.yml`; `make -n functional-map-audit`; lint verde |
| S2 | `quality-gate-scaffold` | Target `debt-audit` sem CI | diff Makefile; `make -n debt-audit` |
| S3 | `code-implementer` | Target `ext-append-dry-run` + fixture EXT | diff Makefile/fixture; `make ext-append-dry-run`; pytest |
| S4 | `code-implementer` | Target `gate-readiness` com `ARTIFACT` | diff Makefile; exit 3 `[LACUNA]`; `tests/test_gate_readiness.py` |
| S5 | `governance-analyst` | Padronizar critérios de promoção em §5.3/CONTROLS_MATRIX | diff docs; `validate-gates-matrix` verde; decisão registrada |
| S6 | n/a | Registro da rejeição (este documento) | `ls .github/workflows` mantém 3 |
