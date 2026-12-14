# Ficha de medição — Follow-up Kimi fallback (daemon ativo)

**Status da ficha:** pré-registrada, APROVADA (pré-condição atendida; runs executados)  
**Data:** 2026-12-14  
**Dono:** Orchestrator-local  
**Escopo:** apenas fallback Kimi (transporte `kimi-webbridge`, porta 10086). Não reexecuta primário browse.  
**Regra:** não-EXT, sem login, sem submit, sem credencial, sem páginas autenticadas. Sem loop stop/restart daemon. Sem retry cego. Sem upgrade automático.

## Pré-condição (bloqueante, verificável)
- Daemon Kimi escutando na porta 10086 **antes de qualquer run contado**, com evidência registrada (`ss`/`curl status`/`health`).
- **Estado atual:** ATENDIDA (start 1x autorizado; daemon running pid 596579 v2.0.34; `extension_connected:true` no poll 1, 2026-12-14T18:16:02Z). Evidência: [evidencias/followup-kimi-preflight.json](file:///home/lucinei/projetos/opencode-orchestrator/workspace/spike-fluidez-navegador/evidencias/followup-kimi-preflight.json) + [evidencias/followup-kimi-poll.json](file:///home/lucinei/projetos/opencode-orchestrator/workspace/spike-fluidez-navegador/evidencias/followup-kimi-poll.json)
- **Nota de roteamento:** rodada anterior marcou BLOCKED sem acionar a skill — falha de roteamento, não indisponibilidade comprovada do daemon.

## Desenho (a executar somente após pré-condição PASS + aprovação via question)
- N=10 runs válidos Kimi (menor que primário; foco em fechar lacuna do smoke) + 1 warmup fora do N.
- Roteiro neutro (Wikipedia pública): abrir `https://www.wikipedia.org/`, snapshot, wait por condição observável (`input[name="search"]` attached / heading), fechar. Sem login/submit/credencial.
- Métricas por run: `preflight_connect_ms`, `ttfa_ms`, `smoke_total_ms`, status terminal (`done|blocked|partial`), `transport_attempted=kimi-webbridge`, `transport_selected`.
- Cronômetro: t0/t1 por fase (mesmo método da ficha primária). p50/p95 se N>=10 válidos.
- Critério PASS (fallback): daemon ativo comprovado; N>=10 válidos `done`; 0 timeout silencioso; 0 sleep fixo; p95_smoke_total <= 30000ms (limiar inicial conservador para fallback local, declarado); evidência por run com hashes.
- Critério FAIL: daemon ativo mas runs falham/timeout silencioso/sleep fixo.
- Critério BLOCKED/Inconclusivo: pré-condição não atendida; N<10 válidos; evidência incompleta.
- Fora do denominador: warmup, runs blocked/partial, primário browse.

## Governança
- Sem commit/push/PR/publicação. Sem tocar fora de `workspace/spike-fluidez-navegador/**`.
- Sem start/stop/restart em loop. No máximo 1 tentativa de verificação por check (já realizada).

## Aprovação
- **Aprovado por Lucinei via question:** SIM (2026-12-14, opção "Aprovar e executar (Recomendado)"). Pré-condição já atendida com evidência.
