# Plano de adoção de ferramentas subutilizadas do runtime

Status: proposal-quarantined

> **Status:** proposta não normativa (`proposal-quarantined`) — aguarda decisão humana.
> **Data:** 2026-12-05
> **Base:** `master @ 4941d5c` + mapa funcional não commitado (`docs/FUNCTIONAL_MAP.md`, 116 entradas, `open_gaps=0`).
> **Escopo:** planejamento. **Não** altera SoT (`references/sot-manifest.json`), código, gates ou branch protection.
> **Fontes canônicas consultadas:** `docs/ARCHITECTURE.md`, `docs/CONTROLS_MATRIX.md`, `docs/proposals/s8-runtime-enforcement-lacuna.md`, `docs/proposals/README.md`, `orchestrator-agent.md`, `planner.md`, `skills/external-agent-consultation/SKILL.md`, `skills/quality-analyst/SKILL.md`, `skills/monitor-opencode/SKILL.md`, `references/ralph-executor-policy.md`.

## 1. Objetivo

Levar ferramentas do runtime hoje subutilizadas a **uso real e verificável** na arquitetura do `opencode-orchestrator`, com decisão explícita por ferramenta (**Adotar / Adiar / Rejeitar**), fases pequenas e critérios de aceite literais. O mapa funcional já existe; este plano **não** remapeia funcionalidades.

## 2. Método e base factual

- Catálogo do runtime nesta sessão: `browse`, `automation`, `opencode`, `prompt-compressor`, `sdlc-mcp`, `generate_image`, `generate_video`, `websearch`, `webfetch` + tools core (`read/write/edit/grep/glob/shell/question/todowrite/skill/subagent/execute`).
- Delta de referências no repo (medição reproduzível: `for t in <tool>; do grep -rl --exclude=FUNCTIONAL_MAP.md -F "$t" . | grep -v '^./.git/' | wc -l; done`, desconsiderando `__pycache__` e fixtures de teste):

| Ferramenta | Disponibilidade runtime | Uso atual no repo | Veredito | MoSCoW |
|---|---|---|---|---|
| `browse` | Sim (26 tools) | **Alto** (~16 arquivos relevantes: `orchestrator-agent.md`, `quality-analyst.md`, `skill-library-manager.md`, `skills/external-agent-consultation/*`, `skills/kimi-webbridge/*`) | **Adotar** (já é o transporte primário declarado; falta evidência de preflight/fallback) | **MUST** (correção de contrato) |
| `webfetch` | Sim | Baixo (1: `templates/AGENTS.md.example`) | **Adotar** (orientação explícita; custo quase zero) | **SHOULD** |
| `sdlc-mcp` | Sim (7 tools) | Baixo (2: `planner.md`, `references/delegacao-e-board.md`) | **Adotar condicional** (só no projeto-alvo `sdlc-agentico`) | **SHOULD** |
| `opencode` (worktree/session) | Sim (9 tools) | Baixo (1: `references/ralph-executor-policy.md` cita worktree; `session.move`=0) | **Adotar worktree; Adiar `session.move`** | **SHOULD** (worktree) / **COULD** (`session.move`) |
| `automation` | Sim (5 tools) | Muito baixo (1: `ralph-executor-policy.md` fala em execução automatizada futura) | **Adiar** (piloto após política Ralph aprovada) | **COULD** |
| `prompt-compressor` | Sim (4 tools) | **Zero** | **Adiar** (piloto só com teste de fidelidade; risco de perda de evidência P0) | **COULD** |
| `websearch` | Sim | Zero | **Adiar** (sem necessidade demonstrada; `webfetch` cobre URL conhecida) | **COULD** |
| `generate_image` | Sim | Zero | **Rejeitar** | **WON'T** |
| `generate_video` | Sim | Zero | **Rejeitar** | **WON'T** |

> `[LACUNA runtime]` A presença no catálogo desta sessão **não prova** disponibilidade no runtime do usuário nem enforcement. Toda adoção depende de preflight em execução real; nada aqui promete bloqueio técnico (Degrau B permanece aberto, ver `docs/proposals/s8-runtime-enforcement-lacuna.md`).

## 3. Casos de uso na arquitetura

### 3.1 `browse` (Adotar) — transporte de consulta externa e E2E
- **Onde entra:** `orchestrator-agent.md` (roteamento de consulta externa/E2E), `skills/external-agent-consultation` (transporte primário), `quality-analyst` (E2E).
- **Benefício:** fecha ambiguidade "primário declarado vs. runtime não comprovado"; permite evidência de preflight e fallback `kimi-webbridge` sem retrabalho.
- **Custo:** baixo (documentação + checklist operacional).
- **Risco:** privacidade (sessão autenticada do usuário); conteúdo externo não confiável; relay pode estar desconectado.

### 3.2 `webfetch` / `websearch` (Adotar / Adiar)
- **Onde entra:** `templates/AGENTS.md.example` (`webfetch` para web atual) e regra de rótulo `externa_nao_validada`.
- **Benefício:** evita invenção de dados atuais; `webfetch` é determinístico para URL conhecida.
- **Custo:** muito baixo.
- **Risco:** `websearch` depende de integração selecionada no runtime e gera resultados ruidosos; `webfetch` pode buscar conteúdo obsoleto se a URL for adivinhada.

### 3.3 `sdlc-mcp` (Adotar condicional)
- **Onde entra:** `planner.md` (handoff `sdlc_ingest_plan`) e `references/delegacao-e-board.md` (board path).
- **Benefício:** tracking de board real no projeto `sdlc-agentico`, sem `task_board.json` manual.
- **Custo:** médio (só faz sentido onde o MCP está ativo).
- **Risco:** dados de board podem conter informação sensível; neste repo não há MCP ativo → não usar como gate local.

### 3.4 `opencode` worktree / `session.move` (Adotar / Adiar)
- **Onde entra:** `references/ralph-executor-policy.md` (§2 sandbox) + `docs/loops/*-loop.md` (registro de `worktree_path` no estado).
- **Benefício:** isolamento de execução paralela de loops que alteram arquivos; evita colisão entre voltas/sessões.
- **Custo:** médio (convenção de estado + limpeza).
- **Risco:** worktrees órfãos; `force` remove arquivos não commitados → exigir confirmação explícita.
- **`session.move`:** adiar; não há caso de uso atual (sessão única por projeto).

### 3.5 `automation` (Adiar)
- **Onde entraria:** `skills/monitor-opencode` (timers em vez de polling/sleep) e loops agendados.
- **Benefício:** monitoramento não-bloqueante sem `sleep`.
- **Custo:** médio (depende de política Ralph aprovada e de runner integrado).
- **Risco:** jobs agendados podem rodar sem supervisão humana e consumir teto/custo; exige guardrails de teto e kill-switch.

### 3.6 `prompt-compressor` (Adiar)
- **Onde entraria:** orçamento BL-008 (teto 8192) em delegações C3/C5.
- **Benefício potencial:** reduzir contexto mantendo evidência.
- **Custo:** médio (teste de fidelidade).
- **Risco:** compressão opaca pode **omitir P0-P2** (pedido, segurança, evidência) → só adotar com prova de preservação e registro R8-R10 de truncamento.

### 3.7 `generate_image` / `generate_video` (Rejeitar)
- **Justificativa:** repositório de prompts, contratos e validadores de texto; nenhum requisito visual demonstrável. Adotar violaria "zero gold plating".

## 4. Requisitos (EARS) e critérios de aceite

### RF-01 — Preflight de transporte browser
> WHEN uma consulta externa web ou teste E2E for solicitado, THE SYSTEM SHALL executar o preflight de `browse` e registrar o transporte escolhido (browse ou kimi-webbridge) antes de agir.

**Aceite:**
- `grep -n 'tools.browse.status()' skills/external-agent-consultation/SKILL.md` retorna ≥1 linha.
- `grep -n 'transporte' skills/external-agent-consultation/SKILL.md` documenta fallback.
- `python3 scripts/lint_prompts.py --root . --verbose` exit 0.

### RF-02 — `webfetch` vs `websearch`
> IF a URL de conteúdo atual for conhecida, THEN THE SYSTEM SHALL usar `webfetch`; IF apenas o tema for conhecido, THEN THE SYSTEM SHALL usar `websearch` e rotular o resultado como `externa_nao_validada`.

**Aceite:**
- `grep -n 'webfetch' templates/AGENTS.md.example` ≥1.
- `grep -rn 'externa_nao_validada' docs/ARCHITECTURE.md` ≥1 (rótulo de confiança existente).

### RF-03 — Roteamento condicional do board
> WHILE o projeto-alvo for `sdlc-agentico` com `sdlc-mcp` ativo, THE SYSTEM SHALL emitir o plano no formato aceito por `sdlc_ingest_plan`; IF o MCP estiver ausente, THEN THE SYSTEM SHALL usar o caminho legado (`orchestrator.py`/`task_board.json`) ou declarar `[LACUNA]`.

**Aceite:**
- `grep -n 'sdlc_ingest_plan' planner.md` ≥1.
- `grep -n 'sdlc-mcp' references/delegacao-e-board.md` ≥1.
- Plano de teste contém `tasks[]` com `title`, `description`, `autonomy_class`, `dependencies` (fixture validada por `python3 scripts/validate-contract-schemas.py --type delegation-plan --input <fixture>` se o schema cobrir o formato; senão inspeção manual registrada).

### RF-04 — Isolamento por worktree em loops
> WHEN um loop Ralph for modificar arquivos do repositório, THE SYSTEM SHALL executar em worktree isolado e registrar `worktree_path` no estado do loop; WHEN o loop terminar, THE SYSTEM SHALL remover o worktree sem `force` a menos que o usuário confirme descarte.

**Aceite:**
- `grep -n 'worktree' references/ralph-executor-policy.md` ≥2.
- `grep -rn 'worktree_path' docs/loops/` ≥1 (spec de loop).
- `make shellcheck` exit 0 (se houver script alterado).

### RF-05 — Monitoramento por timer
> WHILE uma execução `opencode run` estiver em background, THE SYSTEM SHALL usar `automation` (timer) em vez de `sleep`/polling ativo; IF `automation` estiver indisponível, THEN THE SYSTEM SHALL declarar `[LACUNA]` e usar o modo guiado.

**Aceite:**
- `grep -n 'automation' skills/monitor-opencode/SKILL.md` ≥1.
- `grep -n 'sleep' skills/monitor-opencode/SKILL.md` ausente ou justificado.
- `python3 scripts/lint_prompts.py --root . --verbose` exit 0.

### RF-06 — Compressão com preservação de evidência
> IF `prompt-compressor` for usado em uma delegação, THEN THE SYSTEM SHALL preservar itens P0-P2 e registrar em R8-R10 (contexto_classe, budget_estimado, truncamento, evidencia_critica_preservada, itens_omitidos_resumo) o que foi comprimido e como recuperar.

**Aceite:**
- Teste de fidelidade: comprimir um resumo fixture com marcadores P0/P1/P2 e verificar `grep -c 'P0'` no comprimido ≥ original.
- `python3 scripts/validate-subagent-summary.py --input <resumo-comprimido>` exit 0.

### RF-07 — Rejeição explícita
> THE SYSTEM SHALL NOT adicionar referências a `generate_image` ou `generate_video` enquanto não houver requisito visual rastreável.

**Aceite:**
- `grep -rn 'generate_image\|generate_video' --exclude-dir=.git .` retorna apenas este plano (ou zero).

## 5. Faseamento incremental

Baseline comum (F0), executar e registrar antes de qualquer fatia:
```bash
git rev-parse HEAD
python3 scripts/lint_prompts.py --root . --verbose
python3 scripts/validate-sot-manifest.py --manifest references/sot-manifest.json
python3 -m pytest -q
make shellcheck
```

| Fatia | Entrega | Check determinístico | Baseline | Rollback | PERT O/M/P (h) → E |
|---|---|---|---|---|---|
| **S1** (RF-01) | Checklist de preflight/fallback browse em `external-agent-consultation` + referência em `orchestrator-agent.md` | `grep -n 'tools.browse.status()' ...` + lint | lint/pytest verdes (F0) | `git revert` do commit da fatia | 2/4/6 → **5,2** |
| **S2** (RF-02) | Orientação `webfetch`/`websearch` + rótulo `externa_nao_validada` em `templates/AGENTS.md.example` | `grep -n 'webfetch' templates/AGENTS.md.example` + `lint --portable` | lint verde | revert | 1/2/4 → **2,8** |
| **S3** (RF-03) | Handoff condicional `sdlc-mcp` vs board legado em `planner.md`/`delegacao-e-board.md` | fixture `tasks[]` validada/inspeção + lint | lint verde | revert | 2/4/8 → **5,6** |
| **S4** (RF-04) | Convenção `worktree_path` no estado de loop + seção no `ralph-executor-policy` | `grep` worktree + `make shellcheck` | shellcheck verde | remover worktree; revert docs | 3/6/10 → **8,0** |
| **S5** (RF-05) | Timer via `automation` no `monitor-opencode` (modo guiado como fallback) | `grep` automation + ausência de sleep + lint | lint verde | revert | 2/5/8 → **6,5** |
| **S6** (RF-06) | Piloto `prompt-compressor` gated por teste de fidelidade | teste de fidelidade + `validate-subagent-summary` | resumo fixture | descartar piloto (zero impacto) | 3/6/12 → **8,4** |
| **S7** (RF-07) | Registro de rejeição (este plano) | `grep` retorna só este plano | — | n/a | 1/1/1 → **1,3** |

**Total estimado (PERT+30%): ~38 h.** Ordem recomendada por impacto/esforço: **S1 → S2 → S3 → S4 → S5 → S6 → S7**.

## 6. Riscos e guardrails

| Risco | Guardrail |
|---|---|
| Prometer enforcement técnico sem evidência | Manter `[LACUNA runtime]` (Degrau B); não classificar como `Runtime-enforced` em `CONTROLS_MATRIX.md` sem prova reproduzível. |
| Privacidade (`browse`, `sdlc-mcp`, `websearch`) | Não enviar segredos; registrar artefatos em `/tmp/opencode/`; validar localmente antes de confiar. |
| Regressão de gates P0 | Toda fatia exige F0 verde; CI `p0-contracts` + `secret-scan` não podem regredir. |
| Orçamento 8192 (BL-008) | Compressor só com fidelidade P0-P2; registrar truncamento R8-R10; `[LACUNA] L-BL008-01` permanece. |
| Portabilidade | Sem paths pessoais absolutos; usar `$OPENCODE_HOME`, `$AGENTS_SKILLS_HOME`, `$OPENCODE_CONFIG_DIR`. |
| Worktree órfão / `force` | Limpeza sem `force` por padrão; confirmação explícita para descarte. |
| Automação sem supervisão | Teto de voltas/custo + kill-switch + aprovação humana antes de habilitar. |
| Mudança de SoT | Qualquer alteração em `references/sot-manifest.json` ou SoT é **Classe C** (aprovação humana + `--update`). |

## 7. Dependências e decisões pendentes (humano)

1. **Aprovar/adiar** `automation` para loops (depende da política Ralph automatizada).
2. **Definir semântica de fidelidade** do `prompt-compressor` (quem valida, qual fixture).
3. **Confirmar disponibilidade** de `sdlc-mcp`/`browse` no runtime do usuário antes de S3/S1.
4. **Decidir** se S1-S3 são documentais (Classe B) ou se tocam SoT (Classe C).
5. **Resolver** `[LACUNA] L-BL008-01` (8192 vs 16384) com o mantenedor.

## 8. Métrica de sucesso

- **Adoção verificável:** 100% das ferramentas marcadas *Adotar* têm ≥1 evidência `file:`/`cmd:` no repo e um guardrail associado.
- **Sem regressão:** `lint`, `validate-sot-manifest`, `pytest` e `shellcheck` permanecem verdes em todas as fatias; 0 regressões P0.
- **Rejeições limpas:** 0 referências a `generate_image`/`generate_video` fora deste plano.
- **Orçamento:** toda compressão usada registra R8-R10; nenhum item P0 omitido sem registro.
- **Prazo de avaliação:** revisar em 30 dias ou após 10 execuções reais (o que ocorrer por último) com evidência de uso por ferramenta.
