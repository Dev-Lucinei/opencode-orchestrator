# Retro de delegação (pipeline / loops guiados)

**Escopo:** registro curto de falhas/gaps de delegação e regras preventivas para loops/guiado (ex.: Ralph Fase 2). **Não contém segredos/tokens** e **não substitui** o estado operacional por loop.

## Como usar
- Registrar **apenas** quando houver aprendizado de processo (falha de delegação, drift docs↔código, dependência não checada, fronteira runtime omissa, exceção aprovada relevante). Evitar copiar logs extensos: referenciar `file://` e `docs/loops/.state/<slug>.state.md`.
- Uma entrada por ocorrência relevante. Usar gatilhos objetivos:
  - `FAIL` com bloqueio/retrabalho relevante; `done/sucesso` declarado sem evidência mínima; padrão recorrente (≥2 ocorrências); exceção aprovada; **não** registrar triviais.

## Esqueleto de entrada (copiar)
```markdown
### YYYY-MM-DD — <título curto>
- **Contexto:** <loop/fase/ciclo + link file://>
- **Gatilho:** <FAIL_retrabalho | done_sem_evidencia | padrao_recorrente | excecao_aprovada | outro>
- **Causa classificada:** <ex.: doc-drift | dependencia_nao_checada | fronteira_runtime_omissa | falta_de_gate | outro>
- **Regra/ação acionável:** <verbo + critério verificável>
- **Evidência:** <links file://, comandos/saídas resumidas referenciadas no state, etc.>
- **Status:** aberto | adotado | descartado
- **Owner/Próxima ação (opcional):** <texto curto>
```

## Entradas
### 2026-02-17 — Exemplo âncora Fase 2 Ralph (drift + dependência perl)
- **Contexto:** `opencode-orchestrator` / loop `fase2-ralph-port-e-policy` (voltas guiadas). Refs: `file:///home/lucinei/projetos/opencode-orchestrator/docs/loops/fase2-ralph-port-e-policy-loop.md`, `file:///home/lucinei/projetos/opencode-orchestrator/docs/loops/.state/fase2-ralph-port-e-policy.state.md`.
- **Gatilho:** `FAIL_retrabalho` (gaps identificados em revisão crítica: doc drift + robustez dependência + evidência incompleta no state).
- **Causa classificada:** `doc-drift` e `dependencia_nao_checada` (spec dizia que `make shellcheck` não cobria `scripts/ralph-loop/*.sh` mas o `Makefile` já cobria; `stop-hook.sh` usava `perl` sem checagem prévia clara).
- **Regra/ação acionável:** (a) ao alterar alvos/paths de lint em `Makefile`, atualizar a spec do loop e docs operacionais no mesmo conjunto de mudanças; (b) scripts portados devem checar dependências críticas (ex.: `perl`/`jq`) antes do uso ou documentar pré-requisitos de forma explícita e registrar fronteira de runtime na policy.
- **Evidência:** entradas “Gap 2” e “Gap 3” (e fechamento) em `fase2-ralph-port-e-policy.state.md` (2026-02-17 no histórico do repo), ajustes em `docs/loops/fase2-ralph-port-e-policy-loop.md`, `scripts/ralph-loop/stop-hook.sh` e `references/ralph-executor-policy.md` (§6).
- **Status:** adotado
- **Owner/Próxima ação:** manter regra em `loop-spec-conventions.md`/policy ao portar scripts; incluir checagem de deps em revisões de scripts Ralph.