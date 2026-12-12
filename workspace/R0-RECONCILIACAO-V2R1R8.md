# R0 — Reconciliação V2-R1..R8 (Plano v2)

- Data: 2026-12-12
- Base: `workspace/PLANO-EXPANSAO-GATES-V2.md` (SHA256 antes: `3be5f03e4b6843866cbffe7d35b0a09ceb87602649e9c018b1f1dd8e5c85cbb2`, 308 linhas)
- Debate: `workspace/DEBATE-EXPANSAO-GATES-V2.md` (SHA256: `ee1a24ee8587db209e4585eda69b32eb606659567d18eb084315d77d700d748f`, 86 linhas)
- Ordem aplicada: R1,R4,R6 → R2,R5 → R3,R7,R8

## Tabela R → seção / critério de aceite binário

| R | Seção(ões) | Correção obrigatória | Critério de aceite binário |
|---|---|---|---|
| V2-R1 | M3, F1 | Adaptador v2 sem tocar harness/PR23; correlação `episode_id<->run_id/ext_id`; matriz completa + regras BLOCKED/FAILED/exit3 | Matriz com colunas obrigatórias; conformidade exit 0; exit 3/BLOCKED/FAILED nunca autorizam side-effect |
| V2-R2 | M6, M7, F2, F3 | Deny-by-construction: argv allowlisted; strings opacas/shell-indireto => exit 2; malformado => exit 3; corpus adversarial | Tabela permitido/proibido/malformado versionada; 0 escapes corpus; malformado => exit 3 |
| V2-R3 | M8, F3, F5 | Control plane schema versionado; proibido report-only em críticos C/segurança/secret-scan/write-scope sensível no caminho canônico | Validador rejeita report-only crítico exit 2; promoção só com evidência completa e aprovador |
| V2-R4 | M2, S15, F1, F4 | 12 pares SoT / 13 eventos contrato; tabela evento→pré-condição; distinguir synthesize/accept; testes cruzados | 13 eventos mapeados; negativos cruzados passam; fora da matriz => exit 2 |
| V2-R5 | M9, F1, F4 | Schema Classe C vinculante (approver, ação, alvo/SHA, CI, scan, janela, nonce store append-only); compatível RC-B | Ausente/mismatch/expirado/reuso nonce => exit 2; válido => exit 0 |
| V2-R6 | M4, S16, S14, F5 | Contrato Resultado Gate v1 único (campos+alias+exit0/2/3+perfis flat/hashiado); envelope correlação; serialização canônica | Saída valida; replay hash idêntico com inputs fixos; exit 3 nunca PASS |
| V2-R7 | M10, F0, F5 | Baseline com fingerprint ambiente/comando/N/p50/p95/tolerância; goldens normalizados; validate-fsm-* report-only até promoção | baseline-f0.json completo; regressão perfil igual => exit 2; validate-fsm-* fora de check/precommit antes promoção |
| V2-R8 | F6, F1-F5 | Runbook mínimo versionado por fase + pacote handoff com artefatos/responsável/evidência | Runbook com campos obrigatórios e simulação registrada; handoff sem artefato => bloqueado |

## Confirmação
- Sem alteração em `scripts/enforce-external-send-gates.py` e `scripts/external_send_harness.py`.
- Spec-only; nenhum código implementado.
