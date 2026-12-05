---
nome: "Enforcement e Observabilidade dos Validadores"
slug: "enforcement-observability"
categoria: "Cobertura"
gatilho: "manual"
base_teorica: "loop iterativo guiado (Estágio S/E1) sobre dívida de enforcement: validadores órfãos, event log operacional, gate readiness, baseline S3 e gates verdes"
versao: "0.1.0"
executor_preferido: "in_session_guided"
executor_futuro: "ralph_shell_fase2"
sem_progresso_n: 2
caminho_estado: "docs/loops/.state/enforcement-observability.state.json"
teto_voltas: 8
teto_custo_opcional: "até 8 voltas guiadas; sem custo financeiro externo previsto"
aprovacao_humana_antes:
  - "promoção de qualquer gate de report-only para bloqueante (CI/Makefile/pre-commit)"
  - "mudança de SoT que exija validate-sot-manifest.py --update (recalcular sha256/last_verified_at)"
  - "git push, publicação, criação de remote ou qualquer ação remota"
  - "ação destrutiva (apagar/sobrescrever arquivos, reescrever histórico, force)"
---

# Enforcement e Observabilidade dos Validadores

## Descrição
Loop iterativo guiado que reduz a dívida de enforcement observável neste repositório: validadores existentes mas órfãos (não chamados por nenhuma superfície de execução), event log do FSM sem emissão operacional real em `F_SYN`, ausência de gate de readiness que consuma o artifact do workflow de métricas, baseline S3 do manifest apenas legado, e gates determinísticos de `make audit` quebrados. Cada volta fecha o gap de maior impacto e é medida por um check externo único e determinístico.

## Use quando
- Houver dívida acumulada entre “validadores/scripts existem” e “validadores são de fato executados” (enforcement real vs. documentação).
- For necessário tornar observável o progresso rumo a gates verdes e a um event log operacional, com evidência por volta.
- O mantenedor quiser conduzir isso em voltas guiadas pequenas e verificáveis, sem automação Ralph nesta fase.

## Meta
Estado final concreto e verificável: `scripts/debt-audit.py --json` retorna `exit 0` **e** `open_gaps == 0`, com `LoopGate v1: OK (G1–G4)` registrado no state primário e evidência por volta no log legível. Ou seja, os 8 gaps possíveis abaixo estão fechados simultaneamente.

Definição de `open_gaps` (fórmula declarada; o script da volta 1 deve implementá-la):
```
open_gaps = gaps_validadores_orfaos
          + gap_event_log_operacional
          + gap_gate_readiness
          + gap_baseline_s3
          + gap_gates_verdes
```
Cada parcela vale `0` (atendido) ou `1` (aberto), exceto `gaps_validadores_orfaos` que varia de `0..4`. **`open_gaps == 0` é a única definição de sucesso**; máximo documentado = 8.

Critérios por parcela (fonte da verdade para a implementação do script):
1. **Validadores órfãos (0..4):** para cada um de `validate-fsm-guards.py`, `validate-event-log.py`, `append-event-log.py`, `validate-ext-registry.py`, conta `1` gap se ele **não** for referenciado em pelo menos uma das superfícies de execução: `Makefile`, `.github/workflows/*.yml`, `scripts/githooks/pre-commit`. Cada validador conta no máximo 1.
2. **Event log operacional (0..1):** `0` apenas se houver emissão **real** do event log pelo FSM em `F_SYN`, implementada **e** documentada (decisão do mantenedor: exige emissão real; requer ADR + atualização de SoT, ambos Classe C). Caso contrário `1`.
3. **Gate readiness (0..1):** `0` se `scripts/gate-readiness.py` existe **e** consome o artifact do workflow de métricas; senão `1`.
4. **Baseline S3 estruturado (0..1):** `0` se o baseline existe em JSON no manifest **e** há leitura compatível com o formato legado **e** detecção de `baseline_drift`; senão `1`.
5. **Gates verdes (0..1):** `0` se `make audit` não falha nos gates determinísticos; senão `1`.

Contrato mínimo de saída do audit (`--json`): objeto com `open_gaps` (int), `gaps` (lista de `{id, aberto, detalhe}`), `checked_at` (ISO-8601) e `resumo`. Códigos de saída: `0` se `open_gaps == 0`; `2` se `open_gaps > 0`; `1` (ou outro não-0/não-2) em erro de execução do próprio script. **Erro nunca é sucesso.**

### Bootstrap (volta 1)
`scripts/debt-audit.py` ainda **não existe**. A volta 1 deve criá-lo: read-only, somente stdlib, suporte a `--json` e `--help`, implementando exatamente a fórmula acima. **Enquanto o script não existir, o estado do loop é `bloqueado` (check ausente), nunca `sucesso`.** O script é especificado aqui, não criado nesta tarefa.

## Verificação (o check que manda)
A cada volta, **rode o check externo** e **registre a evidência** conforme `references/loop-spec-conventions.md §5`. O avaliador não infere sucesso sem essa evidência. `evidencia_minima_ref: loop-spec-conventions.md#5@1.0`. Evidências e o `LoopGate v1` ficam no **state primário** (`caminho_estado`); log legível e relatórios/F_SYN referenciam via `file://`, mas **não** duplicam o `LoopGate v1` como fonte da verdade.

- **Check:** `python3 scripts/debt-audit.py --json` (a partir da raiz do repo). Enquanto ausente: `test -f scripts/debt-audit.py` falha ⇒ estado `bloqueado`.
- **Pronto =** `exit 0` **e** `open_gaps == 0` na saída JSON.
- **Tipos de evidência aplicáveis:** A (script shell/Python), B (docs de loop), C (Makefile/CI/pre-commit quando tocados).

## Passos da volta
1. Ler estado em `docs/loops/.state/enforcement-observability.state.json` (criar na primeira volta com os campos mínimos de “Memória / estado”).
2. Fotografar baseline comparável (se ainda não existir): saída JSON de `debt-audit.py` (ou `check_ausente` antes do script existir) e registrar em `baseline`.
3. Escolher **uma** mudança de maior impacto (pior primeiro), priorizando por `open_gaps` decrescente.
4. Aplicar a mudança (delegar a subagente especializado quando aplicável). Se a mudança for Classe C, **parar e pedir aprovação humana** antes.
5. Rodar o check externo e registrar evidência (P5: sem segredos; comando, exit, trecho relevante).
6. Preencher/atualizar **`LoopGate v1`** (campo `loopgate` do state JSON) antes de declarar sucesso.
7. Manter a mudança só se `open_gaps` não regrediu; senão reverter e registrar.
8. Atualizar estado: `iteracao_atual`, `open_gaps`, `ultimo_check_resumo`, `sem_progresso_count`, `decisoes_recentes`, `loopgate`.

## Estados de parada
- **sucesso:** `python3 scripts/debt-audit.py --json` retorna `exit 0` **e** `open_gaps == 0` **e** `LoopGate v1: OK (G1–G4)` registrado no state com evidências verificáveis.
- **sem-progresso:** `sem_progresso_n` (2) voltas consecutivas sem **redução** de `open_gaps` no audit. Ganho mensurável = queda do inteiro `open_gaps` em relação ao baseline da última melhoria. Registrar baseline e contador no state.
- **bloqueado:** check ausente/indisponível (`scripts/debt-audit.py` não existe ou falha de execução), dependência Classe C aguardando aprovação humana (ex.: promoção de gate, `--update` de SoT, push), ou limite de ambiente impedindo a volta.
- **esgotado:** `iteracao_atual >= teto_voltas` (8) ou teto de custo atingido. **Erro, timeout ou teto estourado NUNCA é sucesso.**

## Guardrails
- Teto de voltas: `teto_voltas: 8`.
- Aprovação humana antes de: promover gate a bloqueante; mudar SoT com `validate-sot-manifest.py --update`; `git push`/publicação; ação destrutiva.
- Uma mudança por volta; nunca declarar sucesso sem evidência do check e sem `LoopGate v1: OK`.
- O audit é read-only; nenhuma volta pode editar seu próprio critério para “fechar” gaps artificialmente (anti-reward-hacking: mudar a fórmula exige decisão registrada de `decisoes_recentes` e aprovação quando alterar SoT).
- Não registrar segredos/tokens no state ou no log de evidência.

## Memória / estado
- Caminho: `docs/loops/.state/enforcement-observability.state.json` (state primário, JSON).
- Log legível: `docs/loops/enforcement-observability-evidence.md`.
- Campos mínimos (JSON): `iteracao_atual`, `baseline`, `open_gaps`, `ultimo_check_resumo`, `sem_progresso_count`, `decisoes_recentes`, `loopgate`.
- `loopgate` segue o formato canônico de §5.2: `LoopGate v1: <OK|FAIL> (G1–G4) — evidencia_minima_ref: loop-spec-conventions.md#5@1.0 — evidencia: <refs> — acao: <n/a ou ação>`.

## Por que funciona
- **Check externo único** (`debt-audit.py`) evita autoavaliação do agente e “loop theater”.
- **Fórmula explícita de `open_gaps`** transforma dívida difusa em inteiro comparável, permitindo medir progresso e detectar estagnação.
- **Estado bloqueado até o script existir** impede declarar sucesso por ausência de evidência.
- **Sem-progresso por ausência de redução** força parada em 2 voltas sem ganho, evitando ciclos improdutivos.
- **LoopGate v1 no state primário** garante evidência verificável e aprovações registradas antes de qualquer sucesso.
- **Aprovação humana para Classe C** separa decisões de governança de execução técnica.

## Como acionar
### Voltas guiadas (Orchestrator, OpenCode)
O Orchestrator conduz voltas sequenciais seguindo “Passos da volta”, registrando evidência a cada volta e parando apenas nos estados acima. Não há comando `/goal` obrigatório; o controle é o protocolo deste documento.

Prompt modelo por volta (adaptar):
> “Volta do loop `enforcement-observability`. Leia o estado em `docs/loops/.state/enforcement-observability.state.json`. Se `scripts/debt-audit.py` não existir, crie-o na volta 1 conforme a spec (read-only, stdlib, `--json`, `--help`). Rode `python3 scripts/debt-audit.py --json`. Registre evidência e `LoopGate v1` no state. Se `open_gaps == 0`, declare sucesso. Se `sem_progresso_count >= 2`, declare sem-progresso. Respeite o teto de 8 voltas.”

### Ralph (fase 2)
Não disponível nesta fase. Requer `scripts/ralph-loop/` portável e `references/ralph-executor-policy.md`; até lá, apenas voltas guiadas ou execução manual documentada.

## Evidência e registro
- Por volta, no **state primário**: comando executado, resumo/trecho da saída JSON (`open_gaps`, `gaps` fechados), decisão (manter/reverter), timestamp e `LoopGate v1`.
- No log legível (`docs/loops/enforcement-observability-evidence.md`): uma entrada por volta com `cmd`, `exit`, `open_gaps` antes/depois e arquivos tocados.
- No relatório final/F_SYN: referenciar via `file://`; não duplicar o `LoopGate v1` como verdade fora do state.

## Métrica de saúde
- Fórmula: `gaps_fechados / voltas_executadas` (quanto maior, melhor; alvo: fechar os 8 gaps dentro de 8 voltas).
- Registrar também: motivos de parada (sucesso/sem-progresso/bloqueado/esgotado), voltas com reversão e `sem_progresso_count` máximo observado.
