# Runbook F4 — Motor FSM: transition-gates + store de contadores + guardas (M2/S14/S15, V2-R4/V2-R6)

Status: draft (F6 consolidação) · Base: `c21fa8d` (branch `feat/remoto-f6-runbooks`) · Owner: code-implementer (F6)
Refs: `workspace/PLANO-EXPANSAO-GATES-V2.md` (F4, M2, S14, S15, V2-R4/V2-R6, V2-R8), `docs/RUNBOOK-F4-FSM-MOTOR-STORE.md` (runbook detalhado), `contracts/transition-gate-v1.json`, `contracts/fsm.v1.json`, `contracts/counter-store-v1.json`

## 1) Propósito

Operar a **FSM mínima F4** no caminho canônico:
- **motor de transition-gate** (`scripts/fsm-gate-motor-f4.py`): avalia `precondition_observable` por evento (13 eventos / 12 pares) a partir de `contracts/transition-gate-v1.json`;
- **store de contadores** (`scripts/counter-store-f4.py`): JSONL append-only canônico, replay com hash e exaustão que aplica `declared_actions` (S14);
- **guardas**: apenas G-H8 é executável (derivada do counter-store); G-H1/G-H2/G-H5/G-H6 são `protocol_only` por contrato; G-H3/G-H4/G-H7/G-H9/G-H10 são rebaixadas a `protocol_only` (fail-closed) quando sem fonte externa confiável (ver inventário no runbook detalhado).

Exit codes: **0** pass/allow; **2** blocked/violação; **3** malformado/erro. `exit 3` nunca é PASS.

## 2) Pré-requisitos

- Repo clonado na base `c21fa8d`; Python 3.12+ (stdlib-only).
- Artefatos F4 presentes:
  - `scripts/fsm-gate-motor-f4.py`, `scripts/counter-store-f4.py`.
  - `tests/test_fsm_gate_motor_f4.py`, `tests/test_counter_store_f4.py`.
- Fontes F1 íntegras (não alterar): `contracts/transition-gate-v1.json`, `contracts/fsm.v1.json`, `contracts/counter-store-v1.json`, `scripts/validate-transition-set.py`, `scripts/validate-counter-store-v1.py`, `scripts/validate-fsm-guards.py`.
- **[LACUNA runtime]**: sem interceptação interna de tool-call; bypass fora do wrapper/motor permanece possível.
- **[LACUNA guardas não-executáveis]**: guardas sem fonte externa confiável não viram gate executável (protocol_only, fail-closed).
- **Proibido tocar (M5/PR #23 congelado):** `scripts/enforce-external-send-gates.py`, `scripts/external_send_harness.py`.

## 3) Comandos

```bash
# 3.1 Publicar tabela evento -> pré-condição (V2-R4)
python3 scripts/fsm-gate-motor-f4.py --mode map

# 3.2 Gate de transição — pré-condição verdadeira => exit 0; falsa => exit 2
# input mínimo: {"event": "<evento>", "state": "<from>", ...campos da precondição...}
python3 scripts/fsm-gate-motor-f4.py --mode gate --input /tmp/f4-envelope.json

# 3.3 Guarda executável G-H8 (derivada do counter-store) — requer --store
python3 scripts/fsm-gate-motor-f4.py --mode guard --input /tmp/f4-guard-gh8.json --store /tmp/f4-store.jsonl

# 3.4 Store: registrar evento / replay com hash / exaustão
python3 scripts/counter-store-f4.py record --store /tmp/f4-store.jsonl --input /tmp/f4-evento.json
python3 scripts/counter-store-f4.py replay --store /tmp/f4-store.jsonl
python3 scripts/counter-store-f4.py exhaustion --store /tmp/f4-store.jsonl

# 3.5 Prova de replay (hash do motor deve casar com validador F1)
H=$(python3 scripts/counter-store-f4.py replay --store /tmp/f4-store.jsonl | awk '/REPLAY_HASH/{print $2}')
python3 scripts/validate-counter-store-v1.py --store /tmp/f4-store.jsonl --expected-hash "$H"

# 3.6 Validador F1 (sem regressão)
python3 scripts/validate-transition-set.py
# esperado: exit 0; events=13 pairs=12

# 3.7 Testes F4
python3 -m pytest -q tests/test_fsm_gate_motor_f4.py tests/test_counter_store_f4.py
# Alternativa (ambiente local opencode): /tmp/opencode/venv-pytest/bin/python -m pytest -q tests/test_fsm_gate_motor_f4.py tests/test_counter_store_f4.py

# 3.8 Confirmação M5 (diff vazio nos congelados PR #23)
git diff 25e5ba0 -- scripts/enforce-external-send-gates.py scripts/external_send_harness.py
```

Notas operacionais (fidelidade ao runbook detalhado): `record` serializa com lock exclusivo `*.lock` (artefato de runtime fora do repo); duplicado idêntico por `event_id` é idempotente (exit 0); conflito de idempotência => exit 3; cauda JSONL corrompida/sem newline final => exit 3 (não truncar/consertar automaticamente); `gate`/`map` rejeitam matriz malformada (exit 3).

## 4) Stop (condições de parada)

1. **Stop imediato:** qualquer saída fora de `0/2/3`, ou traceback/exit 1 em caminho esperado (bug) — não publicar resultado de gate.
2. **Stop de integridade do store:** `lock_indisponivel`, `falha_escrita`, `store_corrompido`, `conflito_idempotencia`, `hash_mismatch` — não anexar, não "consertar" JSONL; preservar store para diagnóstico e escalar.
3. **Stop de escopo/LACUNA:** necessidade de tornar guardas sem fonte externa em gate executável, ou alterar PR #23/SoT/contratos F1 sem decisão — parar e escalar.

## 5) Artefatos

| Artefato | Caminho | Papel |
|---|---|---|
| Motor transition-gate | `scripts/fsm-gate-motor-f4.py` | Avalia precondition_observable por evento; modos gate/guard/map |
| Store de contadores | `scripts/counter-store-f4.py` | record/replay/exhaustion; JSONL canônico + lock + fsync |
| Spec transition-gate (fonte) | `contracts/transition-gate-v1.json` | 13 eventos / 12 pares, preconditions observáveis |
| FSM contrato (fonte) | `contracts/fsm.v1.json` | Fonte de eventos/pares |
| Store schema (fonte) | `contracts/counter-store-v1.json` | Contrato do store S14 |
| Testes motor | `tests/test_fsm_gate_motor_f4.py` | Gate/guardas/map/fail-closed |
| Testes store | `tests/test_counter_store_f4.py` | Record/replay/exaustão/idempotência/corrupção |
| Runbook detalhado (existente) | `docs/RUNBOOK-F4-FSM-MOTOR-STORE.md` | Tabela evento→pré-condição, inventário guardas, semântica P0/P1 |

## 6) Owner

- **Execução/operacional:** orchestrator-local/remoto (Classe B) com evidência.
- **Decisão sobre guardas rebaixadas/fonte externa:** Lucinei (mantenedor) — [LACUNA fonte externa G-H3/G-H4/G-H7/G-H9/G-H10].
- **Gates congelados PR #23:** mantenedor (M5 — diff vazio).

## 7) Rollback

1. Reverter o commit F4 na branch: `git revert <sha>` (não força-push; merge via PR).
2. Preservar o store JSONL para auditoria antes de qualquer limpeza; não truncar linha corrompida automaticamente (decisão do operador/mantenedor).
3. Se necessário, voltar a usar apenas os validadores F1 (`validate-transition-set.py`, `validate-counter-store-v1.py`) para verificação de contrato, sem o motor F4.
4. Não alterar scripts congelados PR #23.

## 8) Simulação

Simulação executável (caminho canônico, local, sem side-effect externo):

```bash
mkdir -p /tmp/opencode/f4-sim
# A) tabela evento->precondição
python3 scripts/fsm-gate-motor-f4.py --mode map | head -5

# B) gate: classify (precondição verdadeira) => exit 0
cat > /tmp/opencode/f4-sim/classify.json <<'JSON'
{"event":"classify","state":"F_IN","envelope":{"classe_autonomia":"B","objetivo":"demo","gate_class_c_blocked":false}}
JSON
python3 scripts/fsm-gate-motor-f4.py --mode gate --input /tmp/opencode/f4-sim/classify.json

# C) store: record + replay (hash determinístico)
cat > /tmp/opencode/f4-sim/ev.json <<'JSON'
{"event_id":"ev-001","episode_id":"ep-001","scope_key":"fsm.dispatch","counter_key":"dispatch","increment":1,"event_type":"dispatch_attempt","ts":"2026-12-16T00:00:00Z"}
JSON
python3 scripts/counter-store-f4.py record --store /tmp/opencode/f4-sim/store.jsonl --input /tmp/opencode/f4-sim/ev.json
python3 scripts/counter-store-f4.py replay --store /tmp/opencode/f4-sim/store.jsonl
```

Resultado esperado:
- `--mode map` => exit 0 e imprime tabela/mapeamento dos 13 eventos.
- gate `classify` com precondição satisfeita => exit 0 (allow/pass conforme contrato do motor).
- `record` => exit 0 com evento gravado; `replay` => exit 0 com `REPLAY_HASH <sha256>` determinístico para o mesmo store.
- Prova cruzada: `validate-counter-store-v1.py --store ... --expected-hash $H` => exit 0.
- Referência de evidência detalhada: `docs/RUNBOOK-F4-FSM-MOTOR-STORE.md`.
