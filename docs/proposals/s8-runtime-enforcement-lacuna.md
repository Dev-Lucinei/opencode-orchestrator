# S8 — Enforcement runtime (LACUNA)

Status: proposal-quarantined

> **Status:** registro de lacuna (não normativo)  
> **Data:** 2026-12-04  
> **Fatia:** S8 da proposta [`sdlc_agentico_evolution_s1_s8.md`](sdlc_agentico_evolution_s1_s8.md)

## Classificação

- **Classificação atual:** `[LACUNA runtime]`
- **Escopo repo-local:** este repositório pode definir contratos, validadores, docs e gates verificáveis; **não pode, sozinho, provar enforcement runtime/plataforma**.

## Distinção obrigatória

- **Teste de validador ≠ validação de payload real ≠ enforcement runtime.**
- A existência de prompt, validador, schema ou CI report-only **não** constitui evidência de bloqueio/auditoria em runtime.
- **Report-only ≠ gate bloqueante.**

## Evidência necessária para fechamento (fora do repo)

Fechamento de S8 exige evidência direta de runtime/plataforma, por exemplo:

- bloqueio técnico por mecanismo de runtime/ACL/sandbox/policy engine;
- auditoria de enforcement com logs/rastreabilidade verificável;
- critério de fechamento reproduzível pelo owner/plataforma.

Até lá, toda referência a enforcement runtime deve ser rotulada como `[LACUNA runtime]`.

## Owner sugerido

- Mantenedor/runtime OpenCode/plataforma externa.

## Risco

- Declarar enforcement por convenção documental ou validador estático gera falsa confiança operacional e de segurança.
