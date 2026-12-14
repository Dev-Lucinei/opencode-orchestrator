# Ficha de medição — Spike de fluidez (navegador local)

**Status da ficha:** pré-registrada (antes da execução dos runs); revisada para Wikipedia pública (requer reaprovação). Aprovada antes de qualquer run (Fase 0).  
**Spike:** `workspace/spike-fluidez-navegador/`  
**Data de registro:** 2026-12-14  
**Data de revisão:** 2026-12-14 (troca para Wikipedia pública; fatos de pré-voo preservados)  
**Regra:** não-EXT (sem prompt a agente externo). Sem login, sem submit, sem credencial, sem tocar páginas autenticadas.

---

## 1) Pré-voo (fatos confirmados)

| Item | Valor / evidência |
|---|---|
| Branch | `spike/local-fluidez-navegador` (criada) |
| Base | `master` em `e9ba82c` (confirmado no pré-voo local; sem divergência no momento da criação) |
| Dirty preexistente fora do escopo | `docs/PUBLISHING_CLASS_C.md` (M) — **NÃO tocar**; aceitação exige `git status` limpo FORA do diretório do spike |
| `browse` status (pré-voo) | `connected:false`, `pairingState=paired-offline`, reconnecting. Evidência: `tools.browse.status()` retornou `nextStep`: "The paired browser is reconnecting; try again in a few seconds" |
| Canal | **NÃO comprovado** no pré-voo; execução de runs **bloqueada** até prova de chegada (status conectado + tab aberto comprovado) |
| Transporte primário | `browse` (`tools.browse.*` via `execute`) |
| Transporte fallback (smoke separado) | Kimi WebBridge (`mode web_agent_bridge/e2e` neutro, conforme skill `kimi-webbridge`) |

---

## 2) SUT / Transporte

- **Primário (N=20 runs):** transporte `browse` (`tools.browse.*` via `execute`). Cada run registra `transport_attempted` e `transport_selected`.
- **Fallback (1 smoke neutro separado):** Kimi WebBridge, modo `web_agent_bridge/e2e` neutro conforme skill. Não entra no denominador dos 20 runs.
- **Amostras não misturadas:** resultados do primário e do smoke Kimi são registrados em artefatos/runs distintos (smoke Kimi identificado como `run_id` próprio, ex. `kimi-smoke-001`).
- **Bloqueio:** se `browse` não comprovar chegada (conectado + tab/navegação comprovada), runs primários permanecem bloqueados e o resultado é `blocked`/`Inconclusivo` conforme critério.

---

## 3) Ambiente (campos a capturar por execução/sessão)

| Campo | Valor (preencher na execução) |
|---|---|
| `hostname` | _a capturar_ |
| `os` | _a capturar_ |
| `rede_tipo` | _a capturar_ (tipo/latência percebida) |
| `rede_latencia_percebida` | _a capturar_ |
| `perfil_chrome` | _a capturar_ (padrão/compartilhado) |
| `browse_relay_extensao_versao` | _a capturar_ |
| `kimi_daemon_versao` | _a capturar_ (para smoke fallback) |
| `estado_termico_execucao` | _a declarar por run_: `quente` / `frio` (warmup separado, fora do N) |
| `warmup_executado` | _a capturar_ (timestamp + evidência; fora do N) |

---

## 4) Roteiro determinístico (2 páginas públicas neutras fixas)

**Páginas (fixas, públicas, sem login, sem submit, sem credencial, sem prompt a agente externo — não-EXT):**
- **Página A:** `https://www.wikipedia.org/` (portal, estável)
- **Página B:** `https://en.wikipedia.org/wiki/Wikipedia` (artigo público, relativamente estável)

**Nota de determinismo:** o conteúdo pode variar, mas as condições/seletores escolhidos são de estrutura estável (portal/search/heading). Variação de conteúdo não invalida o run se a condição observável for satisfeita.

### 4.1 Warmup (fora do N, não conta no denominador)
1. `browse.status` conectado (comprovado).
2. `navigate` para `https://www.wikipedia.org/`.
3. `snapshot`.
4. `close` tab.
- Registrar timestamp/evidência do warmup; declarar estado `quente`/`frio` antes do N.

### 4.2 Run primário (cada um dos 20 runs)

| Passo | Ação | Métrica/evidência |
|---|---|---|
| P0 | `t0_preflight`: registrar `status` (browse) | timestamp `t0_preflight`; estado conectado/desconectado |
| P1 | `navigate` para Página A (`https://www.wikipedia.org/`, goto) | registrar `t1_preflight_connect` quando status conectado + tab aberto |
| P2 | `snapshot` (capturar refs) | `ref_set_A1`; **TTFA** = `t0_preflight` até primeiro snapshot utilizável com ref |
| P3 | `click` no ref do link "English" (link de idioma; navegação/mutação DOM) — ação pós-mutação com ref (denominador) | registrar tentativa de ação com ref (denominador); ref usado + alvo semântico declarado; **sem submit** |
| P4 | `wait` por condição observável na página destino: selector `input[name="search"]` visível/presente **OU** text/heading estável (ex.: "Wikipedia") | declarar qual condição usada por run; timeout declarado; condição observável; **sleep fixo PROIBIDO** |
| P5 | `snapshot` pós-mutação | `ref_set_A2`; re-resolução de alvo semântico equivalente (campo de busca ou heading principal) |
| P6 | `navigate` para Página B (`https://en.wikipedia.org/wiki/Wikipedia`) | evidência de navegação |
| P7 | `snapshot` | `ref_set_B1` |
| P8 | `scroll` down 1 tela + `snapshot` (mutação de viewport) | `ref_set_B2`; conta no denominador apenas se houver tentativa de ação com ref pós-mutação declarada; se não houver ação com ref, registrar `N/A` e não inflar denominador |
| P9 | fechar tab | `t1_smoke_total` ao fechar/resultado terminal |

- **`t1_smoke_total`:** `t0_preflight` até terminal do run (fechar/resultado terminal).
- **PASS/FAIL por run:** checklistado (todos os passos com evidência + status terminal).

### 4.3 Smoke Kimi (1 run separado, fora do N)

1. Preflight conforme skill `kimi-webbridge` (health/port/status).
2. Abrir/navegar Página A neutra (`https://www.wikipedia.org/`).
3. `snapshot`.
4. Fechar.
5. Registrar `done|blocked` explícito com evidência.
- **Restrições:** sem login/submit/credencial/agente externo. Sem túnel/inbound.

---

## 5) Cronômetro auditável e método de percentil

- **Fases cronometradas (por run):**
  - `preflight_connect`: `t0_preflight` → `t1_preflight_connect` (status conectado + tab aberto).
  - `TTFA` (Time To First Actionable snapshot): `t0_preflight` → primeiro snapshot utilizável com ref.
  - `smoke_total`: `t0_preflight` → terminal do run.
- **Timestamps:** ISO8601 por evento.
- **N válido:** 20 runs primários com status terminal `done` e checklist completo (runs `blocked/partial` excluídos do denominador de latência; reportados separadamente).
- **Método de percentil (declarado, N=20 válidos):** ordenar valores ascendentes `v(1)..v(20)`.
  - **p50** = média do 10º e 11º valores ordenados = `(v(10) + v(11)) / 2`.
  - **p95** = 19º valor ordenado (nearest-rank simples, declarado) = `v(19)`.
  - Se `N != 20` válidos, declarar `N` real e método usado (nearest-rank: `ceil(p/100 * N)`) — resultado marcado como `[LACUNA]/Inconclusivo` se N insuficiente.
- **PASS/FAIL por run:** checklistado (P0-P9 + evidência + status terminal).

---

## 6) Métrica de ref (resolução/re-resolução)

- **Evento observável (denominador):** tentativa de ação usando um ref obtido em snapshot anterior após mutação/navegação (passos pós-mutação do roteiro, P3/P8 e qualquer ação pós-mutação equivalente declarada). Denominador = número total de tentativas de ação com ref em passos pós-mutação do roteiro (por run e agregado).
- **`falha_de_re_resolucao`:** ação com ref falha por ref inválido/stale **E** o re-snapshot imediato (`<=1`) não permite localizar o alvo semântico equivalente (mesmo role/name/texto alvo declarado).
- **`violacao_de_protocolo`:** uso de ref stale sem re-snapshot prévio quando política exige novo snapshot. **Contada separadamente, NÃO entra no denominador de falha de re-resolução.**
- **Taxa:** `falha_de_re_resolucao / denominador`.
- **Alvo:** `< 5%`.
- **Campos por tentativa:** `run_id`, `passo`, `ref_usado`, `snapshot_origem` (`ref_set_*`), `alvo_semantico`, `mutacao_previa` (sim/não), `resultado` (`ok|stale|not_found|other`), `re_snapshot_imediato` (sim/não), `alvo_localizado_apos_re_snapshot` (sim/não/n/a), `classificacao` (`ok|falha_de_re_resolucao|violacao_de_protocolo|outro`).

---

## 7) Espera por condição (sem sleep fixo)

- Usar `wait_for`/wait de selector ou text (condição observável suportada pelo browse).
- **Sleep fixo PROIBIDO.**
- "Rede quieta" sem método observável = **`[LACUNA]`** declarada (não usar como condição de PASS).
- Evidência de rede só quando `tools.browse.network` capturar exchange observável; caso contrário marcar **`N/A`**.

---

## 8) Evidência por run (artefatos)

- **Por run:** `run_id`, timestamps ISO8601, passos, transporte (`transport_attempted`, `transport_selected`), status terminal (`done|blocked|partial`), hashes SHA256 dos artefatos do run, caminhos brutos em `workspace/spike-fluidez-navegador/evidencias/<run_id>/`.
- **Bundle:** `workspace/spike-fluidez-navegador/evidencias/runs.jsonl` (1 linha por run).
- **Hash por linha:** campo `line_sha256` calculado sobre o JSON canônico da linha **sem** o próprio campo `line_sha256` (método declarado: JSON canônico = serialização determinística da linha sem o campo; SHA256 hex).
- **Artefatos mínimos por run:** log de passos, snapshots/refs capturados, tempos por fase, resultado do checklist, stdout/stderr relevante (redigido).
- **Redação:** sem segredo/PII em log.

---

## 9) Governança / Guardrails

- Sem túnel/inbound.
- Sem segredo/PII em log (redação obrigatória).
- **Gate Humano 1:** armado nominalmente (nenhum submit externo; qualquer ação que saia do PC/clique de confirmação externa = **Classe C** com ask via `question`). Sem submit externo nesta ficha/execução.
- Sem retry cego.
- Sem loop de stop/restart de daemon.
- Sem tocar páginas autenticadas.
- Sem submit externo.
- Sem credencial.
- Sem prompt a agente externo (**não-EXT**).

---

## 10) Critério falsificável (PASS / FAIL / Inconclusivo)

### PASS (todos obrigatórios)
- Canal `browse` **comprovado** (status conectado + tab aberto/navegação comprovada) antes dos runs válidos.
- **20 runs primários** concluídos no transporte primário (`browse`) com status `done`, checklist P0-P9 completo e evidência por run.
- **1 smoke Kimi** separado executado e registrado com status terminal explícito (`done` ou `blocked`) + evidência (não misturado ao N primário).
- `transport_attempted` e `transport_selected` registrados por run.
- Cronômetro auditável presente (t0/t1 por fase: `preflight_connect`, `TTFA`, `smoke_total`) com timestamps ISO8601.
- **p50 e p95** calculados para N=20 válidos pelo método declarado (p50 = média 10º/11º; p95 = 19º valor ordenado, nearest-rank simples).
- Métrica de ref calculada: `falha_de_re_resolucao / denominador` **< 5%** (denominador = tentativas de ação com ref em passos pós-mutação). `violacao_de_protocolo` reportada separadamente.
- Esperas por condição observável (sem sleep fixo); "rede quieta" não usada como PASS sem método (marcada `[LACUNA]` se ausente).
- `runs.jsonl` + hashes SHA256 por artefato/run e `line_sha256` por linha presentes.
- Governança respeitada: sem túnel/inbound, sem segredo/PII, sem retry cego, sem loop stop/restart, sem páginas autenticadas, sem submit externo, sem credencial, sem prompt a agente externo.
- `git status` limpo FORA do diretório do spike (dirty preexistente `docs/PUBLISHING_CLASS_C.md` não tocado).

### FAIL (qualquer um)
- Canal `browse` comprovado mas execução não atinge 20 runs `done` válidos por falha operacional/instabilidade dentro do escopo.
- Taxa `falha_de_re_resolucao / denominador` **>= 5%**.
- Violação de governança (túnel/inbound, segredo/PII em log, retry cego, loop stop/restart, página autenticada, submit externo, credencial, prompt a agente externo, ou toque em `docs/PUBLISHING_CLASS_C.md`).
- Uso de sleep fixo como espera ou evidência não auditável (sem timestamps/hashes/artefatos mínimos).
- Amostras primário/fallback misturadas no mesmo denominador.

### Inconclusivo (bloqueio honesto)
- Canal `browse` **NÃO comprovado** no pré-voo/execução (ex.: `connected:false`, reconnecting) e prova de chegada não obtida dentro da janela controlada.
- N válido < 20 por bloqueio de ambiente/canal (não por violação de protocolo).
- Evidência insuficiente para calcular percentis ou taxa de ref (artefatos/hashes ausentes).
- Qualquer condição crítica marcada `[LACUNA]` que impeça aferição fiel do critério.

**Decisão padrão em bloqueio de canal:** declarar `blocked`/`Inconclusivo` com evidência, sem retry cego e sem loop de daemon.

---

## 11) Aprovação

- **Aprovado por Lucinei via question:** SIM (2026-12-14, opção "Aprovar ficha revisada (Recomendado)"; decisão registrada na sessão; reaprovação após ajuste para Wikipedia pública).
- **Gate Humano 1 (nominal):** armado — nenhuma ação externa/submit; qualquer confirmação externa exige Classe C com ask.

---

## 12) Registro de execução (a preencher)

| Campo | Valor |
|---|---|
| Data/hora início | _pendente_ |
| Data/hora fim | _pendente_ |
| Executante | _pendente_ |
| Runs primários válidos (N) | _pendente_ |
| Runs blocked/partial | _pendente_ |
| p50 preflight_connect | _pendente_ |
| p95 preflight_connect | _pendente_ |
| p50 TTFA | _pendente_ |
| p95 TTFA | _pendente_ |
| p50 smoke_total | _pendente_ |
| p95 smoke_total | _pendente_ |
| Denominador ref (total) | _pendente_ |
| Falhas re-resolução | _pendente_ |
| Violações de protocolo (separado) | _pendente_ |
| Taxa re-resolução | _pendente_ |
| Smoke Kimi status | _pendente_ |
| Resultado final | _pendente (PASS/FAIL/Inconclusivo)_ |
| Observações / [LACUNA] | _pendente_ |
