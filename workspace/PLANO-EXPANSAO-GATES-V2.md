# Plano de Expansão v2 — FSM Geral e Governança

Status: **RASCUNHO para revisão técnica do Orchestrator-local. Não aprovado.
Não implementado. Não é promessa.**
Data: 2026-12-12 11:44 (-03). Dono: Tamakoshi.
Base: PR #23 mergeado na master (`25e5ba0`, 2026-12-12 11:36) — **congelado**.
Fontes: `workspace/DEBATE-EXPANSAO-GATES.md` (5 especialistas, NO-GO v1);
análise do Orchestrator-local (10:35, 2026-12-12); `workspace/RECONCILIACAO-FINAL.md`;
`contracts/fsm.v1.json`; `references/fsm-orchestrator.md` (SoT).

## 0. Natureza deste documento — contrato, não promessa

Este plano não afirma o que o sistema **será**. Ele define, para cada mudança,
três coisas verificáveis:

1. **Estado atual** — o que o sistema é hoje, com evidência (arquivo, hash, exit code).
2. **Estado alvo** — o que o sistema deve ser, como comportamento observável.
3. **Critério de aceite** — o teste que decide se o alvo foi atingido (exit code,
   contagem de testes, replay, artefato). Sem critério de aceite, não há item.

Regras de leitura:

- Uma afirmação sem critério de aceite é uma promessa e não vale.
- Onde o alvo não pode ser garantido, o item é marcado `[LACUNA]` com o que ele
  bloqueia. Lacuna declarada não é falha escondida; é o limite do contrato.
- Em conflito entre este plano e o SoT (`references/fsm-orchestrator.md`,
  `contracts/fsm.v1.json`), **o SoT prevalece** e registra-se `[LACUNA]`.
- O PR #23 é base congelada: este plano não altera seu código. Novos gates vivem
  em módulo novo (`scripts/enforce_fsm_gates.py`).

## 1. As 10 mudanças obrigatórias (do Debate)

### M1 — Reclassificar Classe C: commit local = Classe B
- **Fonte:** debate S1 (governance, quality); local S1.
- **Estado atual:** classificação anterior tratava commit local como Classe C.
  Evidência: debate e análise local contestam, ambos com a mesma reclassificação.
- **Estado alvo:** commit local sem push = **Classe B**; push, PR, merge e
  publicação = **Classe C**. A regra vive em um só lugar normativo (SoT/ADR) e é
  referenciada, não duplicada.
- **Critério de aceite:** o SoT registra a taxonomia; um caso de teste de política
  (tabela: ação × classe) passa com exit 0 para as 5 ações.

### M2 — Reconciliar a FSM 1:1 com o SoT: 12 pares / 13 eventos (V2-R4)
- **Fonte:** debate S5 (arch-analyst); local F0; V2-R4.
- **Estado atual:** SoT §2 lista **12 pares de transição canônicos** (inclui `F_IN->F_IN`; `F_VAL->F_EXEC` não é transição canônica em §2). O contrato `contracts/fsm.v1.json` lista **13 eventos** sobre os mesmos 12 pares (`F_VAL->F_SYN` tem dois eventos: `synthesize` e `accept`).
- **Estado alvo:** 1:1 por **evento** com o contrato e por **par** com SoT §2 — 12 pares, 13 eventos, mapeamento evento→pré-condição observável explícito.
- **Critério de aceite (binário):** validador `transition-set` retorna exit 0 somente quando os 13 eventos e os 12 pares correspondem (incluindo `F_VAL->F_SYN` com {synthesize,accept} e distinção semântica observável por evento); divergência => exit 2 com diff listado.
- **Mapeamento V2-R4:** M2/S15/F1/F4.

### M3 — Matriz de fronteira FSM geral ↔ harness externo (V2-R1)
- **Fonte:** debate S6; local F5; V2-R1.
- **Estado atual:** harness PR #23 (INIT,PREFLIGHT_OK,APPROVED,READY_TO_SEND,SENT,CAPTURED,BLOCKED,FAILED) sem correlação formal com FSM geral. **PR #23 congelado (M5): NÃO tocar `scripts/external_send_harness.py` nem `scripts/enforce-external-send-gates.py`.**
- **Estado alvo (adaptador v2, sem tocar harness congelado):** correlação obrigatória `episode_id (FSM) <-> run_id/ext_id (harness)` em envelope v2/log externo. Matriz versionada com colunas: `{harness_state/event,fsm_state,condição,episode_id,run_id,ext_id,erro/exit,next_action}`. Regras: `BLOCKED -> F_VAL/F_SYN blocked` (sem side-effect); `FAILED -> F_SYN blocked`; `exit 3` nunca autoriza side-effect/retry automático cego.
- **Critério de aceite (binário):** (a) matriz com todas as colunas; (b) correlação episode_id<->run_id/ext_id no adaptador v2; (c) conformidade: exit 3/BLOCKED/FAILED nunca autorizam side-effect => exit 0, violação => exit 2.
- **Mapeamento V2-R1:** M3/F1.

### M4 — Catálogo de Contratos de Gate v1
- **Fonte:** debate S7 (arch); local S16.
- **Estado atual:** cada gate define seu próprio formato de saída. O PR #23 usa
  saída JSON de 1 linha, mas não há catálogo canônico.
- **Estado alvo:** catálogo versionado com, por gate: campo canônico de resultado
  + alias aceito, códigos de saída (0 pass / 2 blocked / 3 erro), e 2 perfis de
  telemetria (mínimo e completo). Nenhum gate novo entra sem registro no catálogo.
- **Critério de aceite:** validador de catálogo: todo gate em
  `scripts/enforce_fsm_gates.py` tem entrada no catálogo e emite exatamente o
  formato registrado (teste de conformidade exit 0).
- **Rastreabilidade V2 (PENDENTE):** V2-R6 unifica M4/S16 em contrato/telemetria v1 único (campos canônicos+alias, exit 0/2/3, perfis flat/hashiado, envelope mínimo comum, serialização canônica, correlação adaptador v2) (ver §2.1).

### M5 — PR #23 congelado; novos gates em módulo novo
- **Fonte:** debate S8 (tech-lead); local D3.
- **Estado atual:** PR #23 mergeado na master (`25e5ba0`). Evidência: `git log`
  da master; suíte completa 522 passed no PC local.
- **Estado alvo:** `scripts/enforce-external-send-gates.py` e
  `scripts/external_send_harness.py` não recebem escopo novo. Novos gates vivem em
  `scripts/enforce_fsm_gates.py`. Regressão de qualquer mudança = suíte completa
  + `make validate-harness` verdes.
- **Critério de aceite:** diff vazio nos dois arquivos do PR #23 em todo PR do v2
  (checagem de CI); regressão verde.

### M6 — `enforcement_point` por gate + wrapper mínimo antes de mutar gates (V2-R1/R2)
- **Fonte:** debate S9/S13; local F3; V2-R1/R2.
- **Estado atual:** [LACUNA runtime] — sem interceptação interna de tool-call OpenCode.
- **Estado alvo:** cada gate declara `enforcement_point` (wrapper CLI/hook/CI). Nenhum gate mutado antes de wrapper mínimo. F3 nasce report-only/audit; bloqueante só em fronteira controlada.
- **Critério de aceite (binário):** (a) `enforcement_point` registrado no catálogo (M4); (b) no caminho canônico, violação => exit 2 e sem side-effect; (c) fora do wrapper, bypass **detectável/auditável quando houver trilha** e permanece possível por [LACUNA runtime] — **não afirmar impedimento físico**.
- **Mapeamento V2:** M6/F2/F3.

### M7 — Contratos F3: deny-default, parser, allow-denylist (V2-R2)
- **Fonte:** debate S2/S9; local F3; V2-R2.
- **Estado alvo (deny-by-construction):** aceitar apenas **argv estruturado allowlisted**. Strings opacas/comando shell ou construções perigosas: `bash -lc`, `sh -c`, `python -c`, pipe, subshell, redirecionamento, `&&`, `;`, backticks, `$()`, newline, expansão/env indireta, `xargs`/invocadores indiretos => **BLOCKED exit 2**; malformado não-parseável => **exit 3** (sem side-effect). Tabela canônica `permitido/proibido/malformado` + precedência (deny-default; proibido sempre proibido; allowlist só forma canônica parseável).
- **Critério de aceite (binário):** (a) tabela versionada; (b) corpus adversarial versionado com 0 escapes conhecidos; (c) fora allowlist/proibido => exit 2; malformado => exit 3; (d) cobertura >=90% line+branch módulos novos.
- **Mapeamento V2-R2:** M7/F2/F3.

### M8 — Control plane de promoção (report-only → enforcing) + métricas (V2-R3)
- **Fonte:** debate S11; local S14–S16; V2-R3.
- **Estado alvo:** control plane versionado por gate com schema: `path, gate, mode, window, source_log, fp_definition, fp_count, fp_denominador, latencia_p50_ms, latencia_p95_ms, owner, aprovador, decisão, evidência`. **Proibido report-only** para gates críticos Classe C/segurança/secret-scan/write-scope sensível no caminho canônico; nesses casos `block` ou `disabled` com lacuna/decisão registrada (nunca observação silenciosa). Promoção exige evidência preenchida + revisão Classe C quando bloqueante.
- **Critério de aceite (binário):** (a) schema versionado; (b) promoção só com registro completo e métricas dentro de limiar F0; (c) report-only nunca bloqueia; (d) gate crítico C/segurança/secret-scan/write-scope sensível em report-only no caminho canônico => validador exit 2.
- **Mapeamento V2-R3:** M8/F3/F5.

### M9 — Schema de aprovação Classe C vinculante (V2-R5)
- **Fonte:** debate S12; local F4; V2-R5.
- **Estado alvo (compatível RC-B por versão/adaptador):** schema vinculante v2: `approver_id/fonte_autorizacao, ação, repo, remoto, branch/base/head, target_sha/pr_number, scope, ci_run_id+ci_url+ci_status+ci_sha, scan_run_id/scan_tool+scan_status+scan_sha, payload_hash_alg+payload_hash, target_ref, issued_at, expires_at, single_use_nonce, nonce_store_ref` (append-only). Verificador cruza evidências; ausente/mismatch/expirado/reuso nonce => exit 2.
- **Critério de aceite (binário):** (a) schema versionado; (b) válido => exit 0; (c) ausente/inválido/mismatch/expirado => exit 2 com campo nomeado; (d) reuso nonce (store append-only) => exit 2; (e) compatibilidade RC-B preservada.
- **Mapeamento V2-R5:** M9/F1/F4.

### M10 — Baseline F0: latência, contagem de testes, golden outputs (V2-R7)
- **Fonte:** debate S10; local F0; V2-R7.
- **Estado alvo:** baseline F0 com fingerprint ambiente (OS/Python/máquina/CI), commit SHA, comando exato, N mínimo, definição p50/p95, escopo, tolerância (`p95_atual <= p95_baseline*X%`, X definido). Golden outputs normalizados (remover ts/pid/cwd voláteis); comparar só mesmo perfil. `validate-fsm-*` entra report-only em `audit/reports` (não check/precommit) até promoção M8.
- **Critério de aceite (binário):** (a) `baseline-f0.json` completo; (b) regressão perfil igual/tolerância excedida => exit 2; (c) `validate-fsm-*` não bloqueia check/precommit antes de promoção M8.
- **Mapeamento V2-R7:** M10/F0/F5.

## 1A. Correções obrigatórias incorporadas (V2-R1..R8)

| R | Seção(ões) | Correção obrigatória (resumo) | Critério de aceite binário |
|---|---|---|---|
| V2-R1 | M3, F1 | Adaptador v2 sem tocar harness/PR23; correlação `episode_id<->run_id/ext_id`; matriz completa + regras BLOCKED/FAILED/exit3 | Matriz com colunas obrigatórias; conformidade exit 0; exit 3/BLOCKED/FAILED nunca autorizam side-effect |
| V2-R2 | M6, M7, F2, F3 | Deny-by-construction: argv allowlisted; strings opacas/shell-indireto => exit 2; malformado => exit 3; corpus adversarial | Tabela permitido/proibido/malformado versionada; 0 escapes corpus; malformado => exit 3 |
| V2-R3 | M8, F3, F5 | Control plane schema versionado; proibido report-only em críticos C/segurança/secret-scan/write-scope sensível no caminho canônico | Validador rejeita report-only crítico exit 2; promoção só com evidência completa e aprovador |
| V2-R4 | M2, S15, F1, F4 | 12 pares SoT / 13 eventos contrato; tabela evento→pré-condição; distinguir synthesize/accept; testes cruzados | 13 eventos mapeados; negativos cruzados passam; fora da matriz => exit 2 |
| V2-R5 | M9, F1, F4 | Schema Classe C vinculante (approver, ação, alvo/SHA, CI, scan, janela, nonce store append-only); compatível RC-B | Ausente/mismatch/expirado/reuso nonce => exit 2; válido => exit 0 |
| V2-R6 | M4, S16, S14, F5 | Contrato Resultado Gate v1 único (campos+alias+exit0/2/3+perfis flat/hashiado); envelope correlação; serialização canônica | Saída valida; replay hash idêntico com inputs fixos; exit 3 nunca PASS |
| V2-R7 | M10, F0, F5 | Baseline com fingerprint ambiente/comando/N/p50/p95/tolerância; goldens normalizados; validate-fsm-* report-only até promoção | baseline-f0.json completo; regressão perfil igual => exit 2; validate-fsm-* fora de check/precommit antes promoção |
| V2-R8 | F6, F1-F5 | Runbook mínimo versionado por fase + pacote handoff com artefatos/responsável/evidência | Runbook com campos obrigatórios e simulação registrada; handoff sem artefato => bloqueado |

**Regra de aplicação:** ordem mandatória R1,R4,R6 → R2,R5 → R3,R7,R8 → só então F0. Nenhum código antes da aprovação do plano.

## 2. Requisitos do Local (S14–S16)

### S14 — Store determinístico de contadores (D4 + P9) (V2-R6)
- **Fonte:** local F0/F4; V2-R6.
- **Estado alvo:** store append-only replayável, serialização canônica (JSON ordenado + encoding + schema_version). Chaves: `episode_id`, `scope_key`, `dispatch_id` quando aplicável. Incremento = evento; exaustão aplica ação declarada; `exit 3`/erro interno não conta como sucesso e não reseta contador.
- **Critério de aceite (binário):** (a) replay reproduz mesmo estado/hash; (b) exaustão produz comportamento declarado; (c) exit 3 não incrementa sucesso.
- **Mapeamento V2-R6:** S14/F4.

### S15 — Transition-gate explícito 1:1 com o SoT (V2-R4)
- **Fonte:** local F4; V2-R4.
- **Estado alvo:** gate por **evento** (13 eventos, 12 pares SoT) com pré-condição observável (campos `validation_decision`/estado/guard), efeito permitido e bloqueio exit 2. Tabela evento→pré-condição distingue `synthesize` vs `accept` (`F_VAL->F_SYN`). Transição não listada => exit 2.
- **Critério de aceite (binário):** (a) matriz 13 eventos × gate publicada; (b) testes negativos cruzados synthesize/accept; (c) pré-condição falsa => exit 2; verdadeira => exit 0; (d) fora da matriz => exit 2.
- **Mapeamento V2-R4:** S15/M2/F1/F4.

### S16 — Contrato de Resultado de Gate v1 (telemetria e logging) (V2-R6)
- **Fonte:** local F3/F5; V2-R6.
- **Estado alvo:** contrato Resultado de Gate v1 único (pai/filho de M4, sem duplicação) com campos canônicos+alias, exit 0/2/3, perfis flat/hashiado. Envelope mínimo: `event_id, ts/clock, run_id, episode_id, scope_key, gate_name, mode, decision, exit_code, reason_code, hash/prev_hash` (quando aplicável). Serialização canônica; correlação adaptador v2 (M3). Log append-only verificável por replay.
- **Critério de aceite (binário):** (a) contrato único versionado; (b) saída conforme => exit 0 no validador; (c) replay hash idêntico com inputs fixos/`--now`; (d) exit 3 nunca PASS.
- **Mapeamento V2-R6:** S16/M4/F5.

## 3. Matriz de Implementação

Fases executáveis, com dependência e go/no-go binário por fase. Nenhuma fase
começa sem o aceite da anterior. Nenhuma fase promete o que a próxima deve provar.

| Fase | Descrição | Artefato esperado | Depende de | Critério de aceite (go/no-go) |
|---|---|---|---|---|
| Fase | Descrição | Artefato esperado | Depende de | Critério de aceite (go/no-go) |
|---|---|---|---|---|
| F0 | Baseline: fingerprint ambiente, latência p50/p95 (N/escopo), contagem de testes, golden outputs normalizados | `baseline-f0.json` | PR #23 mergeado | Baseline registrada; regressão perfil igual/tolerância excedida => exit 2; `validate-fsm-*` report-only em audit/reports |
| F1 | Contratos: Resultado Gate v1 (M4/S16), matriz adaptador v2 (M3), schema Classe C (M9), spec transition-gate 13 eventos (S15), store contadores (S14) | Catálogo+matriz+schemas | F0 | Validadores passam; matriz revisada; tabela evento→pré-condição publicada |
| F2 | Enforcement points (M6) + deny-by-construction (M7): argv allowlisted, tabela permitido/proibido/malformado, corpus adversarial | Spec+parser+corpus | F1 | Violação canônica => exit 2; malformado => exit 3; 0 escapes corpus; [LACUNA runtime] registrada |
| F3 | Wrapper report-only + control plane (M8) | Wrapper+control plane | F2 | Sem bloqueio report-only; métricas coletadas; críticos C/segurança/secret-scan/write-scope sensível NÃO report-only no caminho canônico |
| F4 | FSM mínima: 13 eventos/12 pares (M2), transition-gates (S15), store (S14), guardas checkable | Motor+testes | F3 | 13 testes de eventos (incl. negativos synthesize/accept) passam; replay contadores hash idêntico |
| F5 | Log hash-chained + verify/replay (S16); promoção por M8 | Log+verify+promoções | F4 estável | Replay hash idêntico (inputs fixos/--now); promoção só com control plane completo; exit 3 nunca PASS |
| F6 | Operação: runbooks mínimos versionados F1-F5 + simulação/handoff | Runbooks+evidências | F5 | Cada fase tem runbook (propósito/pré-req/comandos/stop 2-3/artefatos/owner/rollback/simulação) e pacote handoff |

Notas de dependência:
- F5 (log) só começa com a FSM estável (F4 aceita) — mesma ordem do plano v1.
- A reclassificação Classe C (M1) é decisão normativa e entra em F1, não em código.
- Os 7 testes do plan-gate (PR #23, master `25e5ba0`) são referência de formato para os testes de gate do v2.
- **V2-R8:** runbook mínimo versionado nasce por fase (F1-F5) e é gate de aceite da fase; F6 consolida simulação/handoff.
- **M5:** diff vazio em `scripts/enforce-external-send-gates.py` e `scripts/external_send_harness.py` em todo PR do v2 (exceto bugfix crítico aprovado explicitamente por Classe C).

## 4. Lacunas e Riscos

- **[LACUNA runtime] — aberta por desenho.** Não há interceptação interna de
  tool-call do OpenCode. O v2 entrega o wrapper canônico obrigatório e gates
  executáveis no caminho crítico, mas **não promete** que o modelo chamará o
  motor. O que o v2 garante é verificável: se o caminho canônico for usado, o
  gate bloqueia (exit 2); se o caminho for contornado, o bypass é detectável
  (M6) — não impedido fisicamente sem interceptação. **Bloqueia:** qualquer
  afirmação de determinismo total. **Não bloqueia:** as fases F0–F6.
- **[LACUNA interceptação] — viabilidade desconhecida.** Se a interceptação
  interna de tool-call é viável no runtime OpenCode é uma pergunta aberta, não
  uma premissa. Um spike de viabilidade (F-1) precede qualquer promessa sobre
  ela. Se o spike provar inviabilidade, a [LACUNA runtime] permanece permanente
  e o contrato do sistema passa a ser "wrapper obrigatório + detecção de bypass",
  não "execução determinística garantida".
- **[LACUNA guardas não-executáveis]** — o contrato declara G-H1, G-H2, G-H5 e
  G-H6 como `checkable: false`. Esses guardas não podem ser gates executáveis;
  o v2 os trata por protocolo e registro, não por exit code. Qualquer plano que
  prometa executá-los é falso.
- **[LACUNA cap de contexto]** — `effective_cap_lacuna` L-BL008-01: 8192 vs 16384
  não confirmado; regra conservadora `min(teto_classe, 8192, contexto_disponível)`.
  O v2 não resolve; registra.
- **Risco de acoplamento:** o LLM é o loop do OpenCode; um motor interno é uma
  ferramenta que o modelo pode não chamar. O v2 mitiga colocando o motor no
  caminho crítico (wrapper obrigatório), mas a mitigação é verificável só onde o
  `enforcement_point` existe (M6).

- **[LACUNA guardas dependentes de input] (V2-R4/V2-R6):** G-H1,G-H2,G-H5,G-H6 permanecem `checkable:false`. G-H3,G-H4,G-H7,G-H8,G-H9,G-H10 são `checkable:true` mas determinísticos só com input canônico/estruturado. G-H9 tem risco de falso +/- sem schema rígido.
- **[LACUNA Degrau A] (V2-R3/V2-R5):** aprovação humana via `question` é Degrau A (documental/verificável), não enforcement técnico/runtime. Branch protection/required checks/CI remota são controles externos ao gate local.

## 5. O que este plano NÃO promete

- Não promete determinismo total antes da interceptação ser provada (ver §4).
- Não promete que o modelo usará o motor — promete que o caminho canônico é
  verificado e o bypass é detectável.
- Não promete cobertura dos guardas G-H1, G-H2, G-H5, G-H6 por máquina.
- Não promete prazos: cada fase tem critério de aceite, não data.
- Não altera o PR #23 nem a master; não implementa nada — este documento é a
  especificação, e a implementação é faseada com go/no-go por fase.

## 6. Próximos passos

1. **Revisão técnica pelo Orchestrator-local** (contrato de delegação, sem
   implementação): confirmar ou contestar cada item das §1–§3 contra o SoT e o
   contrato; veredito por seção (aceito / contestado com evidência).
2. **Aprovação do Plano v2 por Lucinei** (Classe C via ask do local, pacote
   completo): o plano aprovado vira a base de implementação; sem aprovação, nada
   é implementado.
3. **Implementação fase a fase** (F0→F6), cada fase com artefato + exit code +
   validação independente, e go/no-go binário antes da próxima.

## 7. Apêndice — Padrões transplantados do runtime Muse (aprovado por Lucinei, 2026-12-13)

Origem: análise do modus operandi do runtime Muse (Tamakoshi) contra as dores
observadas neste projeto. Quatro padrões aprovados para entrar na fila após
F3/F4, cada um com contrato próprio e go/no-go por item. Nada aqui altera as
fases F0–F6 nem os critérios já aprovados.

### A1. Dedupe de handoff/alerta (encaixe: F3 — monitor/wrapper)

- **Problema observado:** monitor repetiu alerta de estado stale ("F2 não
  autorizada") como notícia nova; falso positivo por falta de registro de
  entrega.
- **Padrão:** registro append-only de entregas (o que foi reportado, quando,
  hash do estado que originou). Alerta só é emitido se o hash de estado mudou
  desde a última entrega do mesmo item; repetição sem mudança é suprimida e
  registrada como suprimida.
- **Artefato:** `contracts/delivery-registry.v1.json` (schema) + validador +
  integração no monitor.
- **Aceite:** replay de um cenário stale conhecido não emite alerta duplicado;
  mudança real de estado emite exatamente um alerta; supressões são auditáveis
  no registro.
- **Stop:** se o dedupe suprimir um alerta de mudança real em teste, item
  volta para desenho — supressão errada é pior que ruído.

### A2. Jobs agendados com dono e condição de parada (encaixe: F3)

- **Problema observado:** monitor de 5 min é imitação sem contrato — sem dono
  formal, sem condição de conclusão, sem evidência por execução.
- **Padrão:** todo job recorrente declara `owner`, `stop_condition`,
  `delivery_destination` e emite evidência por execução (timestamp, exit code,
  artefato). Job sem dono ou sem stop não é criado; job que atinge o stop se
  desativa e reporta uma vez.
- **Artefato:** `contracts/scheduled-job.v1.json` (schema) + validador +
  migração do monitor atual para o contrato.
- **Aceite:** monitor roda sob contrato; execução sem evidência é falha
  detectável; stop atingido desativa o job sem intervenção.
- **Stop:** job que não consegue declarar stop_condition não entra em produção.

### A3. Secure Vault para credenciais + aprovação com escopo/expiração (transversal, Classe C)

- **Problema observado:** token fine-grained do GitHub no sandbox retornou 403
  sem diagnóstico; credencial em arquivo/chat é risco de exposição e de
  diagnóstico impossível.
- **Padrão:** credencial entra por canal seguro, nunca aparece em chat, log ou
  arquivo do repo; o agente opera com referência/surrogate. Aprovação Classe C
  ganha escopo explícito, expiração e histórico consultável (quem aprovou, o
  quê, quando, até quando vale) — estende o schema M9, não o substitui.
- **Artefato:** especificação do vault local (armazenamento, referência,
  rotação) + extensão do `class-c-approval` com `scope`, `expires_at` e
  registro de histórico.
- **Aceite:** nenhum segredo em texto plano no repo/home do projeto (scan
  limpo); aprovação expirada é recusada pelo validador; histórico responde
  "quem aprovou o quê" sem consultar conversa.
- **Stop:** se o vault exigir serviço externo não aprovado, item fica como
  especificação até decisão do mantenedor.

### A4. Política de proatividade/alerta (encaixe: F3 — monitor)

- **Problema observado:** autonomia sem política de interrupção vira ruído ou
  silêncio; hoje o que interrompe o mantenedor é decisão ad hoc de cada agente.
- **Padrão:** arquivo de preferências versionado (o que reportar sem ser
  pedido, o que só registrar, pausa, volume máximo por dia) lido pelo monitor
  antes de emitir qualquer alerta não solicitado. Resultado solicitado sempre
  é entregue; pausa vale só para o não solicitado.
- **Artefato:** `docs/PROACTIVITY_POLICY.md` (formato parseável) + leitura
  obrigatória no caminho de alerta do monitor.
- **Aceite:** alerta fora da política é suprimido e registrado; pausa ativa
  zera alertas não solicitados sem afetar entregas solicitadas.
- **Stop:** política que suprime alerta de gate Classe C é inválida por
  construção — Classe C sempre interrompe.

### A5. Dispatcher com claim/lease/heartbeat, bloqueio tipado e board por replay (encaixe: F6 — operação)

- **Problema observado:** com 3+ workers paralelos, o monitor detecta mas não
  coordena: faltam atribuição atômica, visibilidade de bloqueios e recuperação
  de worker morto, abrindo corrida de tarefa e espera invisível.
- **Padrão:** dispatcher com claim atômico, lease/heartbeat e reclaim de worker
  morto ou claim vencido; circuit breaker após falhas repetidas de spawn.
  Bloqueio tipado fechado (`needs_input`, `needs_classe_c`, `dependency`,
  `failure`) com dono, artefato esperado e condição binária de saída; Classe C
  continua de Lucinei/árbitro, que não decide gate. Board derivado por replay
  do event-log (nunca SoT): tarefa ligada ao hash do contrato; comentário só
  vale se referenciar evento/artefato com hash; correção vira tarefa nova
  ligada, não reabre `done`. Sem auto-decomposição livre sem contrato.
- **Proveniência/lacuna:** análise baseada em trechos indexados/crawl recente
  da página de referência (~1 dia) e em documentação pública do Hermes Kanban
  citada como apoio; não é leitura integral da página — lacuna declarada.
  Decisão registrada: registrar como A5 no apêndice §7 (dispatcher com
  claim/lease/heartbeat + bloqueio tipado + board-projeção por replay), para a
  janela de operação (F6), sem alterar o escopo das fases já mergeadas (F4/F5).
- **Artefato:** `contracts/dispatcher-claim.v1.json` (claim/lease/heartbeat) +
  `contracts/task-blocker.v1.json` (bloqueio tipado) + projeção de board por
  replay do event-log (derivada, não SoT) + validador no padrão F1.
- **Aceite:** dois workers não reclamam a mesma tarefa (claim atômico); claim
  vencido/worker morto é recuperado por reclaim; bloqueio sem dono ou sem
  condição binária de saída é recusado; board reproduzível por replay do
  event-log; comentário sem referência a evento/artefato com hash é rejeitado.
- **Stop:** gatilho de adoção não atingido = permanece report-only
  (especificação). Ativar enforcement só com 3+ workers paralelos sustentados
  ou insuficiência provada do monitor, com contrato próprio e aceite do
  mantenedor. Itens 3 e 4 da análise (bloqueio tipado / board-replay) podem
  entrar antes como checks de manifesto/roteamento, se houver janela. Nunca
  promover board a SoT nem permitir auto-decomposição livre sem contrato.

### A6. Intake com contrato rascunhado para aprovação (encaixe: F4/F5 — motor/FSM; regra documental já no prompt)

- **Problema observado:** a qualidade da delegação depende da destreza de quem
  delega. Com contrato detalhado (Tamakoshi) o orquestrador executa bem; com
  tarefa crua do mantenedor, faltam campos e o sistema ou inventa ou trava.
  O gap é do desenho, não do mantenedor.
- **Padrão:** gate de intake em `F_IN`: tarefa sem contrato completo
  (dono, objetivo, artefato com caminho, checks de aceite, stop, deadline,
  canal; em paralelo `arquivos_permitidos`, `branch`, `base`) não transiciona.
  O orquestrador rascunha o contrato a partir do estado e de precedentes
  aprovados do mesmo tipo de tarefa, declara cada default assumido e coleta
  aprovação/correção via `question` com `(Recomendado)`. O mantenedor decide;
  autorar é do sistema. Contrato aprovado vira precedente/template.
- **Artefato:** `contracts/delegation-contract.v1.json` (schema) + validador no
  padrão F1 + regra de intake no prompt do `orchestrator-agent` (§3 regra 10,
  já aplicada como documental) + registro de precedentes por tipo de tarefa.
  A skill `clarify-requirements` é invocada automaticamente no intake quando a
  tarefa chega crua, sem depender de alguém lembrar.
- **Aceite:** tarefa crua ("revisa o PR X") produz contrato rascunhado em uma
  tela e só executa após aprovação; contrato inválido é recusado pelo
  validador com campo faltante nomeado; segunda tarefa do mesmo tipo reusa o
  precedente.
- **Stop:** rascunho que esconde default assumido é inválido por construção —
  todo preenchimento automático é declarado para correção.

### Ordem sugerida

A1 + A4 junto da F3 (monitor), A2 na mesma janela, A3 em paralelo como
especificação (implementação depende de decisão sobre armazenamento).
A5 como especificação para a janela F6 (operação), sem alterar o escopo das fases já mergeadas; começa report-only e só vira enforcement com gatilho de adoção
(3+ workers paralelos sustentados ou insuficiência provada do monitor).
A6 com a F4/F5 (validador + gate de intake); a regra documental no prompt já
vale desde 2026-12-13.
Cada item só entra em implementação com contrato de delegação próprio e
aceite do mantenedor, como as fases.
