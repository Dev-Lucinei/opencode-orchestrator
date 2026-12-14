# RELATÓRIO — Follow-up Kimi fallback

**Data:** 2026-12-14
**Veredito do follow-up:** **PASS** (fallback Kimi medido com execução real; pré-condição atendida; N=10 válidos)

## 1) Correção de roteamento (rodada anterior)
- Rodada anterior marcou BLOCKED sem acionar a skill `kimi-webbridge` — **falha de roteamento**, não indisponibilidade comprovada do daemon.
- Correção autorizada pelo mantenedor: start 1x conforme [skills/kimi-webbridge/references/operations.md](skills/kimi-webbridge/references/operations.md).

## 2) Pré-condição (verificável)
- Start 1x: `~/.kimi-webbridge/bin/kimi-webbridge start` → daemon started (pid 596579) em 127.0.0.1:10086, v2.0.34 (v2.0.41 disponível; **sem upgrade automático**).
- Poll read-only `GET /status` a cada ~2.5s (bound 30s): amostra 1 (2026-12-14T18:16:02.004061+00:00) `running:true`, `extension_connected:true`, `version:v2.0.34`.
- Evidência: [evidencias/followup-kimi-preflight.json](workspace/spike-fluidez-navegador/evidencias/followup-kimi-preflight.json), [evidencias/followup-kimi-poll.json](workspace/spike-fluidez-navegador/evidencias/followup-kimi-poll.json)

## 3) Ficha / aprovação
- Ficha: [followup-kimi-ficha.md](workspace/spike-fluidez-navegador/followup-kimi-ficha.md) (N=10, pré-registrada). 
- Aprovação: SIM (2026-12-14, "Aprovar e executar (Recomendado)") via `question`, antes de qualquer run contado.

## 4) Execução
- Warmup: `kimi-warmup-001` (fora do N) — done (1394ms). navigate+snapshot+wait(selector input[name="search"] matched)+close_tab ok.
- N=10 runs válidos (`kimi-run-001`..`010`): todos `done`. 0 partial/blocked.
- Roteiro neutro (Wikipedia pública): GET /status (P0) → navigate newTab https://www.wikipedia.org/ (P1) → snapshot interactive (P2/TTFA) → wait selector `input[name="search"]` timeout 10000ms (P3, condição observável) → close_tab (P4). Sem login/submit/credencial/não-EXT.

## 5) Métricas (N=10 válidos)
Método (declarado): N=10; p50 = média 5º e 6º valores ordenados (v5+v6)/2; p95 = 10º valor (nearest-rank ceil(0.95*10)).

| Métrica | min | p50 | p95 | max |
|---|---:|---:|---:|---:|
| preflight_connect_ms | 1 | 1.0 | 38 | 38 |
| TTFA (ms) | 704 | 823.0 | 874 | 874 |
| smoke_total_ms | 749 | 863.5 | 1004 | 1004 |

Valores smoke_total_ms ordenados: [749, 807, 816, 826, 854, 873, 904, 911, 936, 1004]

## 6) Critério da ficha (avaliação)
| Critério | Resultado |
|---|---|
| Daemon ativo comprovado | PASS |
| N>=10 válidos done | PASS (10/10) |
| 0 timeout silencioso | PASS |
| 0 sleep fixo | PASS (wait condicional) |
| p95_smoke_total <= 30000ms | PASS (p95=1004ms) |
| Evidência por run com hashes | PASS |

## 7) Lacunas / notas
- Roteiro Kimi foi mais simples que o primário browse (sem click/ref pós-mutação) — mede fluidez do transporte/fallback, não a métrica de ref do primário. Comparação direta de latência com primário não é 1:1 (roteiros diferentes).
- `skill_mismatch`/`update_available` observados no status (Kimi CLI skill 1.9.21, daemon v2.0.34, extensão 2.0.41 disponível) — sem upgrade automático.
- Sem PII/segredo. Sem login/submit/credencial.

## 8) Artefatos / hashes
- [followup-kimi-ficha.md](workspace/spike-fluidez-navegador/followup-kimi-ficha.md) sha256: 9d053dd30cb5cbb12064877e343299616a8c42979d9dd4fa0c8a958b3749a711
- [runs-kimi.jsonl](workspace/spike-fluidez-navegador/runs-kimi.jsonl) sha256: e77cff4d7434ab8b9a15e5f1a68da45e4d0c598b111526e8b625d523a59c014b
- [evidencias/followup-kimi-preflight.json](workspace/spike-fluidez-navegador/evidencias/followup-kimi-preflight.json) sha256: fd8739feee394152d408c5c332015d13da33f5766bb9add88c547e94d53ab5f5
- [evidencias/followup-kimi-poll.json](workspace/spike-fluidez-navegador/evidencias/followup-kimi-poll.json) sha256: 52e59fce403a2845c9e807cb6a89d15957f8820dadefab62904cec23ffb648a4
- [evidencias/kimi-runs-raw.json](workspace/spike-fluidez-navegador/evidencias/kimi-runs-raw.json) sha256: a8a186e96167730ebc702a7baa72255be3395a3e35fc8375f52dd64ab748cef0
- Per-run: `evidencias/kimi-warmup-001.json`, `evidencias/kimi-run-001..010.json`

## 9) O que NÃO foi feito
- Nenhum commit/push/PR/publicação. Nenhum upgrade automático. Nenhum stop/restart em loop. Nenhum arquivo fora de `workspace/spike-fluidez-navegador/**` tocado.

## 10) Correção pós-auditoria (paths pessoais)
- Varredura pelo padrão de path pessoal absoluto (`/home/` + usuário) em `workspace/spike-fluidez-navegador/**` = **zero ocorrências**.
- Arquivos anonimizados: `RELATORIO.md`, `RELATORIO-followup-kimi.md`, `followup-kimi-ficha.md`, `evidencias/followup-kimi-poll.json` (caminho absoluto -> relativo/`~`).
- Divergência de hash por anonimização (métricas/vereditos não alterados; hashes históricos acima preservados): `followup-kimi-ficha.md` atual `7f9215458ac545366be460bd51c027613e9883e7d695fa205df6eb772193c937`; `followup-kimi-poll.json` atual `7820734b45005e8f002bb994b2aa70aa5116f775fc9787a484b559d37ebd9ae3`; `RELATORIO-followup-kimi.md` (este arquivo) alterado pela mesma correção (hash omitido por auto-referência). `runs-kimi.jsonl` inalterado.
