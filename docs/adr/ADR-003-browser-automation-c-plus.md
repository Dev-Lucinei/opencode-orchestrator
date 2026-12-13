# ADR-003 — Arquitetura C+ (Local Execution, Remote Orchestration, Artifact Contract) para automação de navegador

- **Status:** Proposta
- **Data:** 2026-12-11
- **Decisor:** Mantenedor (registro local; decisão de escopo local)
- **Escopo:** arquitetura de automação de navegador / consulta externa com browser; decisão local (sem commit/push/merge/PR/sync remoto). **Nota terminológica:** "Classe C" neste repo refere-se a ações remotas/publicação/ativação/destrutivas que exigem gate explícito — não é sinônimo genérico de "autorização local".

## Contexto / Fatos

- **Browse local conectado (capacidade comprovada):** relay local/host efêmero; extensão conectada. `[LACUNA: detalhes de host/relay efêmeros omitidos por sanitização]`
- **Smoke E2E neutro local PASS (evidência local efêmera):** fluxo `status → navigate example.com (200) → snapshot → eval → close`, com `no_external_submit:true`. Bundle de evidência: `[LACUNA: artefato local efêmero não versionado; smoke_id=SMOKE-BROWSE-NEUTRAL-20261212T005636Z]`.
- **Repo local:** `master` limpo no momento da decisão (fato histórico registrado).
- **Hub remoto/sandbox:** sem inbound e sem browse conectado; saída apenas (sem capacidade de receber conexões de entrada para relay/túnel). `[LACUNA: topologia de rede detalhada omitida por sanitização]`
- **Hardening local aplicado/validado:** lint, SoT/manifest, `validate-ext-registry`, `pytest` verdes no momento da decisão (contagem exata de testes não recalculada nesta sanitarização; não usar "352" como valor canônico).
- **Debate de painel:** `planner`, `data-analyst`, `arbiter`, `sdlc-systems-analyst` + coordenação `Orchestrator-local`. Consenso por **C+** como alvo; **B** rejeitada. Divergência real apenas no desempate operacional A/C, resolvida pela decisão formal do mantenedor: **adotar C+**.

## Decisão

Adotar **C+ (híbrida endurecida: Local Execution, Remote Orchestration, Artifact Contract)** para automação de navegador.

- **A (local-first)** é o **substrato obrigatório** de execução local (onde o browser/relay está disponível e comprovado).
- **B (remoto com túnel / relay exposto)** é **vedada** no contexto atual (sandbox sem inbound; saída apenas).
- A orquestração/auditoria pode permanecer no hub/remoto por **handoff assíncrono** baseado em contrato de artefatos (bundles/registry EXT/hash/evidência), sem expor relay nem abrir inbound.

## Motivos

1. **Satisfaz restrição dura:** sem inbound no sandbox/remoto; não depende de túnel exposto.
2. **Mantém execução onde há capacidade comprovada:** browser/relay local já validado por smoke neutro PASS (evidência local efêmera).
3. **Preserva orquestração e auditoria no hub:** handoff assíncrono permite coordenação sem acoplamento de rede inbound.
4. **Reduz superfície de ataque:** sem relay/túnel exposto para o sandbox/remoto.
5. **Permite trilha auditável por contrato:** bundles, registry EXT, hash e evidência rastreável (`transport_attempted` vs `transport_selected`, fingerprint real ou lacuna explícita).

## Invariantes (obrigatórias)

1. **Execução local apenas:** execução de browser/E2E somente no ambiente local (substrato A obrigatório).
2. **Sem exposição remota:** sem túnel inbound / sem exposição de relay para o sandbox/remoto.
3. **Preflight obrigatório:** antes de agir, executar preflight (status/capacidade/transporte) com evidência raw + bound.
4. **Bloqueio explícito em indisponibilidade:** `connected:false` (ou browse indisponível) => estado **BLOCKED** explícito (sem retry cego/loop).
5. **Gate Humano 1:** obrigatório antes de qualquer submit/envio externo.
6. **Classificação de achado externo:** achado externo = `externa_nao_validada` até validação local; classificação permitida: `informativo | hipotese | confirmado_localmente`.
7. **Evidência rastreável:** bundle/raw/json/sha256 quando aplicável; `transport_attempted` vs `transport_selected` distintos; fingerprint real ou lacuna explícita.
8. **Sem ações remotas não autorizadas:** sem commit/push/merge/PR/sync remoto/ativação remota sem autorização explícita do mantenedor e gates Classe C aplicáveis (`docs/PUBLISHING_CLASS_C.md`).

## Gates / SLOs (registrados; sem comprovação de atendimento)

> Regra: **não declarar SLO atendido sem janela + N + definição pass/fail**. `n=1` **não é baseline**. Itens marcados como `TBD`/baseline pendente são registros de alvo/proposta, não comprovação de atendimento.

| Gate / SLO | Alvo / Critério | Medição / baseline | Status |
|---|---|---|---|
| Preflight (classificação) | <= 5s local; 100% bloqueios com raw preflight + nextStep + bound | `n=1` capacidade pontual | **Baseline TBD (N>=20)** |
| Smoke neutro PASS | p95 <= 15s local | `n=1` (capacidade pontual) | **Baseline TBD (N>=20)** |
| TTFA | p95 <= 10s / p99 <= 20s | não medido | **TBD** |
| TTE smoke | p95 <= 120s | não medido | **TBD** |
| Handoff ack / ponta-a-ponta | ack p95 <= 60s / ponta-a-ponta p95 <= 15min | não medido | **TBD** |
| Completude de bundle | 100% | por execução auditada | **Alvo registrado** |
| Integridade/hash verificada | 100% | por bundle com hash | **Alvo registrado** |
| Exposição de rede inbound | 0 portas inbound | verificação de arquitetura/config | **Alvo registrado (obrigatório)** |
| Segredos em bundles/logs | 0 segredos | revisão/auditoria | **Alvo registrado (obrigatório)** |
| Gate Humano 1 para envio externo | 100% | por evento de envio externo | **Alvo registrado (obrigatório)** |
| Falhas de desconexão | < 2% | janela não definida | **TBD** |
| MTTR reconexão | p95 <= 5min | janela não definida | **TBD** |
| Perda silenciosa | 0 (terminal `done/failed/dead-letter`) | por handoff | **Alvo registrado (obrigatório)** |
| Regressão local (qualidade) | `make lint`, SoT manifest, `validate-ext-registry`, `pytest` verdes | execução local validada no momento da decisão (contagem não recalculada nesta sanitarização) | **Verde (baseline local no momento da decisão)** |

## Lacunas abertas

- **Baseline de latência/flakiness não medido (`n=1`).** `[LACUNA]`
- **Schema canônico do `ExecutionBundle` / `BundleV1-ResultV1` não formalizado.** `[LACUNA]`
- **TTL/política de expiração do bundle/handoff não definida.** `[LACUNA]`
- **Fallback Kimi não exercitado em smoke real (apenas documentado).** `[LACUNA]`
- **Gate técnico runtime (ACL/sandbox) para bloqueios de transporte = Degrau B.** `[LACUNA runtime]`

## Consequências

- **Positivas:** C+ habilita operação segura e auditável agora (substrato A) e evolução incremental para handoff contratual (C) sem mudar a restrição de rede.
- **Restrição mantida:** B permanece vedada até mudança explícita de restrição/rede **e** autorização explícita do mantenedor com gates Classe C aplicáveis.
- **Disciplina de evidência:** promoção de SLOs de "proposto/registrado" para "atendido" exige medição com janela, N e definição pass/fail.
- **Operação:** falhas de disponibilidade de browse devem resultar em `BLOCKED` explícito com evidência, não em retries cegos.

## Evidência

- Playbook smoke: `docs/SMOKE_BROWSE_E2E_PLAYBOOK.md`
- Skill/protocolo consulta externa: `skills/external-agent-consultation/SKILL.md` (e artefatos relacionados em `skills/external-agent-consultation/`)
- Registry EXT (append/validate): `scripts/append-ext-registry-v1.py`, `scripts/validate-ext-registry.py`
- Bundle smoke neutro: `[LACUNA: artefato local efêmero não versionado; smoke_id=SMOKE-BROWSE-NEUTRAL-20261212T005636Z]`
- Validações locais no momento da decisão: `make lint`, SoT/manifest, `validate-ext-registry`, `pytest` verdes (contagem não recalculada nesta sanitarização)
- Registro de governança: `docs/CHANGELOG.md`, `docs/CONTROLS_MATRIX.md`

## Notas de conformidade

- Este ADR registra decisão e invariantes; **não** autoriza por si só execução de ações remotas (commit/push/merge/PR/sync/ativação remota) nem envio externo sem Gate Humano 1.
- Conteúdo factual, sem segredos/credenciais; detalhes de host/artefatos efêmeros sanitizados.
