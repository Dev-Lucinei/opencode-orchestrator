FONTE DA INGESTÃO (não é schema): spec do painel-orquestracao: docs/specs/contrato-resumo-subagentes.md (fonte externa; ver proveniência no histórico do contrato) (schema_version f0.1, ao tempo da escrita). Este arquivo NORMATIZA AGENTES; NÃO define envelope nem semântica de ingestão.

# Contrato Canônico de Resumo de Subagentes (v1.0)

## Objetivo

Todo subagente que devolve resultado ao orchestrator DEVE emitir o resumo abaixo, além da saída de domínio do seu papel. O resumo é a interface mínima de verificação entre subagente e orchestrator; sem ele, a delegação é inválida.

## Exceção de formato atômico

O `prompt-architect` preserva sua forma canônica de um único artefato: o resumo canônico pode ser emitido como bloco final dentro do próprio artefato, antes do último fence, sem texto externo. Essa exceção não altera os campos obrigatórios nem os estados aceitos.

## Template obrigatório

```markdown
## Resumo do Subagente
- objetivo: [o que foi pedido, em uma linha]
- ação executada: [o que foi feito, em uma linha por ação]
- resultado/artefato: [paths, links ou descrições dos artefatos]
- evidência: [testes, logs, diffs, checks — verificáveis; use [LACUNA] se indisponível]
- status: done | blocked | partial
- bloqueios/riscos: [obrigatório e não vazio se status ∈ {blocked, partial}]
- decisão pendente: [decisões/aceites pendentes, ex.: aceite do PO; obrigatório se houver pendência]
- próxima ação recomendada: [obrigatório se status ∈ {blocked, partial}]
- contexto_classe: [opcional/condicional: C0|C1|C2|C3|C4|C5|C6; ver orçamento adaptativo]
- budget_estimado: [opcional/condicional: input<=N, output<=N; [PREMISSA] tokens_est=ceil(chars/4) se proxy]
- truncamento: [opcional/condicional: none | aplicado | [LACUNA]]
- evidencia_critica_preservada: [opcional/condicional: sim | nao | [N/A]]
- itens_omitidos_resumo: [condicional: obrigatório se truncamento=aplicado; lista curta paths/seções + motivo + como recuperar]
```

## Regras

- **R1.** `status` ∈ {`done`, `blocked`, `partial`}. Nenhum outro valor é aceito.
- **R2.** Os três estados são distintos e não intercambiáveis; `done` NÃO significa `completed` e NÃO significa `approved` (ver Distinção semântica).
- **R3.** `done` exige evidência verificável no campo `evidência`. Sem evidência, o subagente não pode declarar `done` — use `partial` com `[LACUNA]`.
- **R4.** `blocked` e `partial` exigem `bloqueios/riscos` não vazio E `próxima ação recomendada` não vazia.
- **R5.** `decisão pendente` é obrigatório quando houver aceite ou decisão externa pendente (ex.: aceite do PO). Recomendado em `blocked`/`partial`.
- **R6.** Use `[LACUNA]` para qualquer dado ausente, incerto ou não verificável; nunca infira silenciosamente nem complete com plausibilidade.
- **R7.** Reentrega idempotente = novo registro. Uma reemissão do resumo NÃO altera efeitos já persistidos; cada emissão é um registro independente e o consumidor deduplica.
- **R8 (BL-008, opcional/condicional).** Campos `contexto_classe`, `budget_estimado`, `truncamento`, `evidencia_critica_preservada`, `itens_omitidos_resumo` são **opcionais** para compatibilidade, mas **recomendados** em delegações C5, tarefas C2-C4/C6, ou quando houver omissão de contexto. **A-014:** quando `truncamento=aplicado`, os campos R8-R10 tornam-se **obrigatórios/consistentes**: `contexto_classe`, `budget_estimado`, `evidencia_critica_preservada` e `itens_omitidos_resumo` devem estar presentes e não vazios; `evidencia_critica_preservada` não pode ser `nao`. Política: `$OPENCODE_HOME/references/orcamento-contexto-adaptativo.md`.
- **R9 (BL-008).** Se `truncamento:aplicado`, `itens_omitidos_resumo` deve ser não vazio (o que foi omitido, motivo, como recuperar). P0-P2 não podem ser truncados silenciosamente: `evidencia_critica_preservada=nao` ou indicação de omissão de P0/P1/P2 em `itens_omitidos_resumo` invalida o resumo (gate checkável A-014, heurístico; `[LACUNA processual]` para semântica fina). Se desconhecido, usar `[LACUNA]` e `status` não pode ser `done` sem justificativa explícita.
- **R10 (BL-008).** `budget_estimado`/contagem de tokens pode usar proxy declarado (`[PREMISSA] tokens_est=ceil(chars/4)`) ou `[LACUNA]` quando telemetria indisponível. Não inventar medição runtime.
- **R11 (BL-014).** O Orchestrator valida o resumo contra R1-R11 e gates adicionais checkáveis (A-014/A-015) quando aplicáveis. Resumo ausente/inválido ⇒ re-delegar **1x** pedindo correção; persistindo, escalar ao usuário com evidência da falha de contrato. Re-delegação é separada de retry técnico e de ativação de skill/PSIO (SoT contadores: `fsm-orchestrator.md §3.1`); não altera efeitos já persistidos (R7).
- **A-015 (gate checkável adicional, segurança externa).** Evidência externa deve ser rotulada `externa_nao_validada` até validação local; após validação local, `confirmada_localmente` com ref `file:`/`cmd:`/`test:`. Se o resumo contiver `externa_nao_validada` e `status=done` sem `confirmada_localmente` registrada, o validador falha. Heurístico, baixo falso positivo preferido; limites `[LACUNA processual]` (não detecta toda inferência semântica de validação).

## Metadados observáveis opcionais (extensão compatível, não-envelope)

Campos abaixo são **opcionais** e NÃO alteram enums/status/envelope da spec upstream. Usar apenas quando verificáveis; caso contrário omitir ou `[LACUNA]`.

| Campo | Quando | Exemplo |
|---|---|---|
| `timeout_aplicado` | delegação com timeout | `60s` |
| `wip_respeitado` | paralelismo/delegação | `sim` |
| `skill_path_usado` | skill carregada | `$AGENTS_SKILLS_HOME/.../SKILL.md` |
| `episode_id` | fluxo com FSM/reconciliação | `<scope_key>|<flow>|<hash>|<attempt_n>` |
| `retry_hipotese` | **obrigatório quando `attempt_n >= 2`** na mesma falha | hipótese alterada na tentativa atual |
| `diferenca_vs_anterior` | **obrigatório quando `attempt_n >= 2`** na mesma falha | o que mudou objetivamente vs. tentativa `N-1` |

> `[LACUNA]` Confirmar com SoT do painel se estes campos podem ser promovidos à spec upstream; até lá, tratá-los como metadados locais não-normativos (sem alterar enums/envelope). Em `attempt_n >= 2`, `retry_hipotese`, `diferenca_vs_anterior` e evidência verificável no campo `evidência` são **condicionais obrigatórios**: ausência ou `[LACUNA]` nesse conjunto bloqueia retry cosmético em `F_VAL` (SoT: `fsm-orchestrator.md §3.1`).

## Distinção semântica

| Termo | Dono | Significado |
|---|---|---|
| `done` | agente | Execução técnica concluída dentro do escopo pedido. |
| `completed` | OPS | Task do board marcada como concluída no sistema de orquestração. |
| `approved` | PO | Valor aceito pelo Product Owner via Decision/Acceptance. |

`done` não implica `completed`; `completed` não implica `approved`. Aceite de valor é ato exclusivo do PO e sempre exige evidence verificável.
- **Gate humano vs. aceite de valor:** `human_gate_status=recorded` (confirmação operacional no fluxo) não implica `approved` PO.

## Mapeamento de saídas de domínio de skills (R1)

Quando um delegado executar skill com formato próprio (ex.: `critica-construciva` em Modo Crítica ou Modo Diagnóstico/PSIO), deve entregar a saída de domínio seguida do bloco `## Resumo do Subagente` canônico (nunca dentro de fence que inviabilize parsing), mapeando o estado para `{done, blocked, partial}`:

| Situação / saída de domínio | `status` canônico | Observação |
|---|---|---|
| Execução/crítica concluída com evidência verificável | `done` | Crítica ≠ aprovação; gate humano pendente vai em `decisão pendente` |
| PSIO `Refinamento permitido` ou `Pivô obrigatório` com evidência | `done` ou `partial` | `done` para o diagnóstico concluído; próxima ação aponta para `F_EXEC` ou `F_PLAN` |
| PSIO `DIAGNÓSTICO BLOQUEADO` ou crítica sem material suficiente | `blocked` ou `partial` | `[LACUNA]` + `bloqueios/riscos` + `próxima ação recomendada` obrigatórios |

Campos opcionais de rastreabilidade (`scope_key`, `episode_id`, refs no formato `tipo:valor` com `file:|cmd:|event:|mcp:`) podem ser incluídos no bloco de metadados/evidência do agente sem alterar enums ou envelope de ingestão da spec de origem.

## Direção única

Este arquivo é VISÃO CONSUMIDORA da spec do painel (schema_version f0.1, ao tempo da escrita; caminho: `spec do painel-orquestracao: docs/specs/contrato-resumo-subagentes.md (fonte externa; ver proveniência no histórico do contrato)`). Ele NUNCA redefine enums, campos ou o envelope de ingestão: a spec do painel permanece a fonte da verdade (SoT) para ingestão e persistência. Qualquer mudança de enum, campo ou envelope deve ser feita lá, não aqui. Citações a `schema_version: f0.1` neste arquivo são apenas proveniência textual, não definição.
