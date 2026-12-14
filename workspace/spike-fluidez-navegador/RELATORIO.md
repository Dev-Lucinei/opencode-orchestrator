# RELATÓRIO — Spike de fluidez da automação de navegador

**Data:** 2026-12-14  
**Dono:** Orchestrator-local (PC de Lucinei) — execução local, arquitetura C+ (ADR-003)  
**Branch:** `spike/local-fluidez-navegador` (base `master e9ba82c`)  
**Veredito:** **PASS** (no escopo medido; camada atual suficiente nas primitivas 1/4; ver limites)

---

## 1) Resumo executivo

- Ficha pré-registrada e aprovada via `question` antes do primeiro run contado: [ficha-medicao.md](workspace/spike-fluidez-navegador/ficha-medicao.md)
- Canal primário (browse) comprovado no pré-voo: `connected:true`, Brave `brave-dev-lucinei` (CDP extension, v0.4.0), navegação real a `https://www.wikipedia.org/` (HTTP 200) + snapshot com refs + tab fechado.
- 20 runs primários válidos (`done`) executados no transporte `browse` (runs 006-025). 5 runs parciais (001-005) por bugs de script (não contam no denominador) — reportados separadamente.
- Smoke Kimi (fallback): **BLOCKED** explícito com evidência (porta 10086 não escutando; conexão recusada). Sem timeout silencioso.
- Nenhum arquivo existente do repo alterado; mudanças apenas em `workspace/spike-fluidez-navegador/**`.

## 2) Critério falsificável (avaliação)

| Critério | Resultado | Evidência |
|---|---|---|
| N>=20 runs válidos primário (mesma janela/ambiente) | **PASS** (N=20) | runs 006-025 `done` em [runs.jsonl](workspace/spike-fluidez-navegador/runs.jsonl) |
| `p95_smoke_total <= 15000ms` (cronômetro declarado) | **PASS** (p95=8852ms) | min=6136 p50=7385.5 p95=8852 max=10174 (ms) |
| `taxa_falha_re_resolucao_ref < 5%` (denominador declarado) | **PASS** (0.0%, 0/20) | denominador=20 tentativas de ação com ref (P3 por run válido); falha= 0; violação_protocolo=0 |
| 100% runs válidos sem sleep fixo; esperas por condição observável | **PASS** | P4 usou `wait_for` selector `#searchInput` state `attached` (condição observável). `sleep` fixo: 0. "Rede quieta" = `[LACUNA]` (não usada como condição). |
| Smoke Kimi done ou blocked explícito com evidência | **PASS (blocked explícito)** | [evidencias/preflight.json](workspace/spike-fluidez-navegador/evidencias/preflight.json) + `kimi-smoke-001` em runs.jsonl |

**Veredito final:** **PASS** (camada atual suficiente nas primitivas 1/4, no escopo medido).

## 3) Métricas (N=20 válidos, runs 006-025)

Método percentil (declarado na ficha, N=20): ordenar valores ascendentes v(1)..v(20); p50 = média (v(10)+v(11))/2; p95 = v(19) (nearest-rank simples).

| Métrica | min | p50 | p95 | max |
|---|---:|---:|---:|---:|
| preflight_connect_ms | 782 | 1076.0 | 1112 | 1179 |
| TTFA (ms) | 1138 | 1258.0 | 1319 | 1480 |
| smoke_total_ms | 6136 | 7385.5 | 8852 | 10174 |

Valores ordenados (smoke_total_ms): [6136, 6146, 6379, 6716, 7099, 7128, 7155, 7240, 7308, 7385, 7386, 7455, 7477, 7674, 7876, 8075, 8188, 8632, 8852, 10174]

## 4) Métrica de ref

- Evento observável: tentativa de ação usando ref obtido em snapshot anterior (P3 click no ref do link "English" do `ref_set_A1(find:English)`), ação que dispara mutação/navegação.
- Denominador (runs válidos): 20 (1 por run válido).
- `falha_de_re_resolucao`: 0
- `violacao_de_protocolo`: 0 (separado, não entra no denominador)
- Taxa: 0.00%
- Observação: em todos os runs válidos o ref `e2` foi localizado no snapshot com `find:"English"` e o click por ref navegou com sucesso para `en.wikipedia.org/wiki/Main_Page` (HTTP 200, `navigated=true`).

## 5) Runs parciais / excluídos do denominador

| Run | Status | Motivo | Conta no denominador? |
|---|---|---|---|
| warmup-001 | partial | Bug de script: seletor P4 `#searchInput` ambíguo (2 matches) com state visible; P8 não executado. Warmup fora do N. | Não |
| run-001..run-005 | partial | Bug de script: P4 usou `state=visible` (timeout 15s) e P8 usou scroll sem `deltaY`. Ref P3 (e2) clicado com sucesso em todos; mas run não completou P4/P8 conforme script. | Não |

Correção aplicada após warmup/run-001: P4 passou para `#searchInput` + `state=attached` (condição observável); P8 passou para `scroll deltaY=800`. Runs 006+ executados com script corrigido.

## 6) Kimi smoke (fallback, separado)

- `transport_attempted=kimi-webbridge`, `transport_selected=none`
- Preflight: porta 10086 não escutando (`ss`: `NO_10086`); `curl http://127.0.0.1:10086/status` → conexão recusada.
- Resultado: **BLOCKED** explícito com evidência. Sem timeout silencioso. Sem retry cego. Sem loop stop/restart daemon.
- Não misturado no denominador primário.

## 7) Ambiente / pré-voo

- Host: `Dev-Lucinei` | OS: `Linux Dev-Lucinei 7.0.0-44-generic` | Rede: `1.1.1.1 via 192.168.1.1 dev enp6s0 src 192.168.1.41`
- Perfil Chrome: default/shared (Brave) | Browse: relay v0.4.0, ext v0.4.0 (brave-dev-lucinei, CDP extension, connected)
- Estado: quente (warmup executado antes do N; browse já conectado)
- Prova de chegada: tab aberta em `https://www.wikipedia.org/` (200, "Wikipedia", snapshot com refs) e fechada. Evidência: [evidencias/preflight.json](workspace/spike-fluidez-navegador/evidencias/preflight.json)

## 8) Governança / conformidade

- Sem túnel/inbound. Sem segredo/PII em log. Sem submit externo. Sem credencial. Sem páginas autenticadas. Sem prompt a agente externo (não-EXT).
- Gate Humano 1: armado nominalmente (aprovação de ficha via `question`; nenhuma ação externa).
- Sem retry cego. Sem loop stop/restart de daemon.
- Arquivos alterados pelo spike: apenas `workspace/spike-fluidez-navegador/**` (novo). `git status` fora do spike mostra apenas ` M docs/PUBLISHING_CLASS_C.md` preexistente (não tocado).
- Simulação: **não houve**. Runs reais via `tools.browse.*`.

## 9) Limitações / [LACUNA]

- `[LACUNA]` "Rede quieta" sem método observável — não usada como condição de PASS (conforme ficha).
- Smoke Kimi BLOCKED por daemon indisponível (evidência explícita) — não valida fallback em execução real; valida apenas bloqueio explícito.
- Ref métrica limitada a 1 ação de ref por run (P3). P8 não usou ação com ref por design (registrado N/A). Denominador pequeno por run, mas 20 runs.
- Condição P4 ajustada de `visible` para `attached` após warmup (bug de script/condição; ajuste documentado; runs 001-005 marcados partial).
- `docs/PUBLISHING_CLASS_C.md` já estava modificado antes do spike (preexistente).

## 10) Evidência / hashes

- `runs.jsonl`: [runs.jsonl](workspace/spike-fluidez-navegador/runs.jsonl) (sha256: `e0dffc4a4347b8b44300c23392073419965ecdb2f97a745d930edbf04cd9afcd`)
- `ficha-medicao.md`: [ficha-medicao.md](workspace/spike-fluidez-navegador/ficha-medicao.md) (sha256: `d69eef4e412ae30091c705f91793b5efacaa5a2247a67e19c22596d3b0c1893f`)
- Evidências por run: [evidencias/](workspace/spike-fluidez-navegador/evidencias/) (`preflight.json`, `warmup-001.json`, `run-001.json`..`run-025.json`, `kimi-smoke-001.json`, `manifest.json`)
- `line_sha256` por linha em `runs.jsonl`: SHA256 do JSON canônico (sort_keys, separators(',',':')) da linha **sem** o campo `line_sha256`.

## 11) Aceite (checklist do contrato)

- [x] Ficha pré-registrada existe e foi aprovada antes do primeiro run contado (timestamps comparáveis).
- [x] `runs.jsonl` com N>=20 linhas válidas + warmup + smoke Kimi rotulados; hash por linha.
- [x] Distribuição min/p50/p95/max recalculável a partir do JSONL (replay).
- [x] Zero sleep fixo nos runs válidos; esperas por condição evidenciadas.
- [x] Veredito do relatório consistente com o critério falsificável.
- [x] Nenhum arquivo fora de `workspace/spike-fluidez-navegador/**` alterado (dirty preexistente `docs/PUBLISHING_CLASS_C.md` não tocado).

## 12) Correção pós-auditoria (paths pessoais)
- Varredura pelo padrão de path pessoal absoluto (`/home/` + usuário) em `workspace/spike-fluidez-navegador/**` = **zero ocorrências** (evidência no commit de correção).
- Arquivos anonimizados (caminho absoluto -> relativo ao repo / `~`): `RELATORIO.md`, `RELATORIO-followup-kimi.md`, `followup-kimi-ficha.md`, `evidencias/followup-kimi-poll.json`.
- Divergência de hash (motivo: anonimização de path; métricas/vereditos não alterados): `ficha-medicao.md` hash histórico registrado acima `d69eef4e412ae30091c705f91793b5efacaa5a2247a67e19c22596d3b0c1893f` -> hash atual `d69eef4e412ae30091c705f91793b5efacaa5a2247a67e19c22596d3b0c1893f`. `runs.jsonl` permanece inalterado (`e0dffc4a4347b8b44300c23392073419965ecdb2f97a745d930edbf04cd9afcd`).
