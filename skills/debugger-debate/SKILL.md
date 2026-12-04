---
name: debugger-debate
type: skill
version: 1.0.0
description: Conduz debate multiagente controlado para bugs lógicos complexos, atrás de PSIO no FSM do Orchestrator. Produz recomendação auditável (diagnóstico, reparo ou reconciliação de spec) sem correção automática. Use quando PSIO falhar/bloquear em P3, quando houver bug crítico com hipóteses conflitantes, ou quando o usuário pedir debate de debugging, segunda opinião estruturada ou julgamento de hipóteses.
tags:
  - debugging
  - debate
  - causa-raiz
  - escalonamento
  - fsm
---

# debugger-debate

## Description

Esta skill define um protocolo de escalonamento controlado para falhas lógicas complexas no ecossistema OpenCode Orchestrator. Ela **não substitui PSIO**: entra apenas após PSIO falhar/bloquear em contexto P3, ou quando houver bug crítico com hipóteses conflitantes e gatilho verificável. O resultado é uma recomendação auditável do juiz — **não é correção automática nem decisão humana**.

Protocolo detalhado: `references/debate-protocol.md`.

## Behavior

1. **Verificar elegibilidade e P0 (OBRIGATÓRIO)**:
   - Confirmar gatilho verificável: `PSIO falhou/bloqueou` em P3, OU `bug crítico com hipóteses conflitantes` com evidência (`file:`/`cmd:`/`event:`/`mcp:`).
   - **Nunca executar antes de PSIO quando P3 se aplica**. Se P3 aplicável e PSIO não executado, retornar `blocked` e apontar próxima ação para `$AGENTS_SKILLS_HOME/critica-construciva/SKILL.md` (Modo Diagnóstico/PSIO).
   - **P0:** se houver dado sensível/segredo no material, ou envio externo não autorizado seria necessário, **bloquear** (`status: blocked`) e escalar conforme `references/fsm-orchestrator.md` P0. Não sanitizar por conta própria para "dar um jeito".

2. **Controlar episódio e opt-in (OBRIGATÓRIO)**:
   - Exigir `episode_id` no formato `<scope_key>|<skill_or_flow>|<artifact_ref_or_hash>|<attempt_n>` (SoT: `references/fsm-orchestrator.md` §3.0/§4.2).
   - **Máx. 1 invocação por `episode_id` (G-H8).** Se já houve invocação no mesmo `episode_id`, bloquear repetição; exigir novo episódio ou escalar.
   - Antes de rodar, apresentar **custo/tempo visível** (N debatedores × R rodadas + 1 juiz; timeout 10 min por chamada; 1 retry de transporte por chamada) e obter **opt-in explícito** do usuário/orquestrador. Sem opt-in, `status: blocked` com próxima ação objetiva.

3. **Executar setup travado (OBRIGATÓRIO)**:
   - Capturar parâmetros para a execução inteira: `mode` (`diagnosis` | `repair` | `spec-reconciliation`), `N` solvers (default 3), `R` rodadas (default 2), `quorum = max(2, ceil(2*N/3))`.
   - Registrar problema `P` com evidências e refs verificáveis. Sem evidência mínima, `DIAGNÓSTICO BLOQUEADO` (ver Error Handling).
   - Materializar artefatos em `/tmp/opencode/debugger-debate/<episode_id>/` ou path rastreável informado; registrar path no resultado.

4. **Executar debate conforme protocolo (OBRIGATÓRIO)**:
   - Seguir `references/debate-protocol.md`: snapshot por rodada, debatedores independentes, juiz isolado com rubrica congelada.
   - **Sem early stopping.** Rodadas fixas 0..R.
   - Timeout duro 10 min por chamada; **1 retry apenas para falha de transporte**. Falha de debatedor gera `status: timeout|error|invalid-output` e **nunca é substituída em silêncio**.
   - Sem quórum automático, não inventar vencedor: retornar estado e opções (continuar com menos, repetir falhos, cancelar).

5. **Produzir saída auditável (OBRIGATÓRIO)**:
   - Entregar recomendação do juiz, hipóteses descartadas, evidências (`file:`/`cmd:`/`event:`), riscos, próxima ação.
   - Rotular claramente: **recomendação, não correção automática nem decisão humana**. Em `spec-reconciliation`, a decisão final é humana.
   - **R7:** não reverter efeitos já persistidos; registrar refs de efeitos observados.

6. **Emitir Resumo do Subagente quando delegado (OBRIGATÓRIO)**:
   - Quando invocado como subagente, incluir bloco `## Resumo do Subagente` conforme `$OPENCODE_HOME/references/contrato-resumo-subagentes.md` (R1-R11).
   - Mapear saída de domínio para status canônico:

   | Situação | `status` | Observação |
   |---|---|---|
   | Debate concluído com recomendação do juiz e evidência verificável | `done` | Recomendação ≠ correção aplicada ≠ decisão humana; próxima ação pode apontar para `F_EXEC`/`F_PLAN`/decisão humana |
   | Debate inconclusivo, sem quórum, opt-in ausente, ou evidência insuficiente | `blocked` ou `partial` | `[LACUNA]` + `bloqueios/riscos` + `próxima ação recomendada` obrigatórios |
   | Juiz falhou após preservar artefatos | `blocked` | Não inventar vencedor; oferecer repetir juiz/escolha humana/cancelar |

## Error Handling

| Condição | Sinal | Ação obrigatória | Anti-pattern | Recuperação |
|---|---|---|---|---|
| P3 aplicável sem PSIO prévio | Sem evidência de PSIO no episódio/escopo | `blocked`; apontar para PSIO | Pular PSIO por "bug difícil" | Executar PSIO primeiro; retomar com novo `episode_id` se necessário |
| P0 / dado sensível / envio externo não autorizado | Segredo, credencial, dado pessoal, destino externo não autorizado | `blocked`; escalar P0 | Sanitizar ad hoc e enviar | Remover dado sensível com autorização, ou escalar decisão humana |
| Repetição no mesmo `episode_id` | Tentativa de 2ª invocação (G-H8) | `blocked`; exigir novo episódio ou escalar | Reexecutar "só mais uma rodada" no mesmo episódio | Criar novo `episode_id` com gatilho verificável |
| Sem opt-in de custo/tempo | Usuário/orquestrador não confirmou | `blocked` antes de qualquer chamada de debatedor | Rodar por padrão "porque é útil" | Apresentar custo/tempo e aguardar opt-in explícito |
| Falha de debatedor | timeout/erro/saída inválida | Registrar status; 1 retry só para transporte; não substituir em silêncio | Descartar silenciosamente e fingir N completo | Aplicar quórum; se abaixo, retornar opções ao usuário |
| Juiz falha | timeout/erro/saída inválida | Preservar artefatos; não inventar vencedor | Escolher vencedor por conveniência | Oferecer repetir juiz, escolha humana ou cancelar |
| Evidência insuficiente | Sem repro/log/resultado esperado | `DIAGNÓSTICO BLOQUEADO` | Inferir causa sem evidência | Solicitar dados mínimos; retomar quando verificável |
