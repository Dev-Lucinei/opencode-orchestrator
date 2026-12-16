# Runbook F5 — Hash-chained gate-result log + Verify/Replay + M8-b (S16/V2-R6)

Status: draft (F6 consolidação) · Base: `c21fa8d` (branch `feat/remoto-f6-runbooks`) · Owner: code-implementer (F6)
Refs: `workspace/PLANO-EXPANSAO-GATES-V2.md` (F5, M4, M8, S16, V2-R6, V2-R8), `docs/RUNBOOK-F5-HASH-CHAIN-LOG-M8B.md` (runbook detalhado), `contracts/gate-result-v1.json`, `contracts/control-plane-f3.json`, `workspace/baseline-f0.json`

## 1) Propósito

Operar a trilha **hash-chained append-only** de resultados de gate (S16/M4) e o cross-check executável de limiar F0 (M8-b), com replay determinístico e detecção de adulteração:
- **Append** (`scripts/append-gate-result-log.py`): canonicaliza gate-result, calcula hash SHA-256, encadeia `prev_hash` (GENESIS=`0"*64` no primeiro), append JSONL sob lock+fsync. Duplicata de `event_id` => exit 2; base/log malformado ou cadeia/hash inválido => exit 3 (fail-closed).
- **Verify/Replay** (`scripts/verify-gate-result-log.py`): revalida contrato (perfil hashed), recalcula hash, verifica cadeia e emite `replay_hash` determinístico = `sha256_hex("\n".join(hashes_em_ordem))`. Adulteração => exit 2; malformado/uso/log vazio => exit 3.
- **Cross-check M8-b** (`scripts/validate-baseline-f0-m8b.py`): compara `p95_atual <= p95_baseline * (1 + x_percent/100)` contra `workspace/baseline-f0.json`; regressão/missing => exit 2; malformado/uso => exit 3.

## 2) Pré-requisitos

- Repo clonado na base `c21fa8d`; Python 3.12+ (stdlib-only).
- Artefatos F5 presentes:
  - `scripts/append-gate-result-log.py`, `scripts/verify-gate-result-log.py`, `scripts/validate-baseline-f0-m8b.py`.
  - `tests/test_f5_hash_chain_m8b.py`.
- Fontes: `contracts/gate-result-v1.json`, `contracts/control-plane-f3.json`, `workspace/baseline-f0.json`.
- Contrato: perfil `hashed` (campos canônicos + `hash`; `prev_hash` gravado no log). Serialização canônica: JSON UTF-8, chaves lexicográficas, separators `(',',':')`.
- **[LACUNA]** Gate Classe C (`F1-class-c-approval-v2`) permanece `disabled` por issue #35 aberta — manter disabled até evidência completa + aprovação Classe C (V2-R3). Nenhuma promoção realizada.
- **Proibido tocar (M5/PR #23 congelado):** `scripts/enforce-external-send-gates.py`, `scripts/external_send_harness.py`.

## 3) Comandos

```bash
# 3.1 Validar control plane F3 (M8) — deve permanecer verde
python3 scripts/validate-control-plane-f3.py

# 3.2 Preparar um gate-result de entrada (exemplo mínimo, ts fixo para replay)
mkdir -p /tmp/opencode/f5-sim
cat > /tmp/opencode/f5-sim/gate-pass.json <<'JSON'
{"event_id":"evt-001","ts":"2026-01-01T00:00:00Z","run_id":"run-1","episode_id":"ep-1","scope_key":"scope.a","gate_name":"F1-gate-result-v1","mode":"report-only","decision":"pass","exit_code":0,"reason_code":"ok"}
JSON

# 3.3 Append (idempotência por event_id; --now fixa ts para replay determinístico)
python3 scripts/append-gate-result-log.py --input /tmp/opencode/f5-sim/gate-pass.json --log /tmp/opencode/f5-sim/gr.jsonl --now 2026-01-01T00:00:00Z

# 3.4 Verify + replay hash
python3 scripts/verify-gate-result-log.py --log /tmp/opencode/f5-sim/gr.jsonl

# 3.5 Demo replay determinístico (2 execuções => mesmo hash)
rm -f /tmp/opencode/f5-sim/a.jsonl /tmp/opencode/f5-sim/b.jsonl
python3 scripts/append-gate-result-log.py --input /tmp/opencode/f5-sim/gate-pass.json --log /tmp/opencode/f5-sim/a.jsonl --now 2026-01-01T00:00:00Z
python3 scripts/append-gate-result-log.py --input /tmp/opencode/f5-sim/gate-pass.json --log /tmp/opencode/f5-sim/b.jsonl --now 2026-01-01T00:00:00Z
python3 scripts/verify-gate-result-log.py --log /tmp/opencode/f5-sim/a.jsonl
python3 scripts/verify-gate-result-log.py --log /tmp/opencode/f5-sim/b.jsonl

# 3.6 Cross-check M8-b (self-comparison documentada; não presume PASS em perfil diferente)
python3 scripts/validate-baseline-f0-m8b.py --help

# 3.7 Testes F5
python3 -m pytest -q tests/test_f5_hash_chain_m8b.py
# Alternativa (ambiente local opencode): /tmp/opencode/venv-pytest/bin/python -m pytest -q tests/test_f5_hash_chain_m8b.py

# 3.8 Confirmação M5 (diff vazio nos congelados PR #23)
git diff 25e5ba0 -- scripts/enforce-external-send-gates.py scripts/external_send_harness.py
```

Nota: o runbook detalhado (`docs/RUNBOOK-F5-HASH-CHAIN-LOG-M8B.md`) inclui uma demo de adulteração com here-doc python3 para alterar um JSONL e observar `verify` retornar exit 2; o binário `python3` existe no repo/ambiente. A adulteração também pode ser feita por qualquer editor que mude o campo sem recalcular hash.

## 4) Stop (condições de parada)

1. **Stop imediato:** qualquer saída de append/verify/M8-b fora de `0/2/3`, ou `exit 0` em log adulterado/log vazio/malformado (PASS por omissão proibido).
2. **Stop de promoção Classe C:** tentativa de promover `F1-class-c-approval-v2` para `block` sem evidência completa + aprovador e sem resolução da issue #35 — manter `disabled` e registrar lacuna.
3. **Stop de escopo:** necessidade de alterar scripts congelados PR #23, SoT do FSM, manifesto SoT ou o plano v2 — interromper e pedir decisão do mantenedor.

## 5) Artefatos

| Artefato | Caminho | Papel |
|---|---|---|
| Append hash-chained | `scripts/append-gate-result-log.py` | Append JSONL canônico com prev_hash/hash, lock, fail-closed |
| Verify/replay | `scripts/verify-gate-result-log.py` | Valida cadeia/hash/contrato; replay hash determinístico |
| Cross-check M8-b | `scripts/validate-baseline-f0-m8b.py` | Compara p95 actual vs baseline F0 (x_percent=20 por contrato) |
| Control plane (M8) | `contracts/control-plane-f3.json` | Evidência de gates; F1-class-c-approval-v2 permanece disabled (issue #35) |
| Baseline F0 | `workspace/baseline-f0.json` | Fonte do limiar p95/tolerance (somente leitura) |
| Contrato gate-result | `contracts/gate-result-v1.json` | Campos/perfis/hash (S16/V2-R6) |
| Testes F5 | `tests/test_f5_hash_chain_m8b.py` | Hash-chain, replay determinístico, adulteração, M8-b, control plane |
| Runbook detalhado (existente) | `docs/RUNBOOK-F5-HASH-CHAIN-LOG-M8B.md` | Evidência/simulação detalhada F5 |

## 6) Owner

- **Execução/operacional:** orchestrator-local/remoto (Classe B) com evidência.
- **Promoção M8 de gates críticos (Classe C):** Lucinei (mantenedor), com evidência preenchida + aprovador no control plane. `F1-class-c-approval-v2` permanece **disabled** enquanto issue #35 estiver aberta.
- **Gates congelados PR #23:** mantenedor (M5 — diff vazio).

## 7) Rollback

1. Reverter o commit F5 na branch: `git revert <sha>` (não força-push; merge via PR).
2. Restaurar `contracts/control-plane-f3.json` para última versão válida e rodar `python3 scripts/validate-control-plane-f3.py` (exit 0).
3. Remover `scripts/append-gate-result-log.py`, `scripts/verify-gate-result-log.py`, `scripts/validate-baseline-f0-m8b.py` e o runbook/teste F5 se necessário. Logs JSONL em `/tmp` são descartáveis; logs operacionais devem ser preservados para auditoria antes de remoção.

## 8) Simulação

Simulação executável (local, sem side-effect externo):

```bash
mkdir -p /tmp/opencode/f5-sim
cat > /tmp/opencode/f5-sim/gate-pass.json <<'JSON'
{"event_id":"evt-001","ts":"2026-01-01T00:00:00Z","run_id":"run-1","episode_id":"ep-1","scope_key":"scope.a","gate_name":"F1-gate-result-v1","mode":"report-only","decision":"pass","exit_code":0,"reason_code":"ok"}
JSON
rm -f /tmp/opencode/f5-sim/a.jsonl /tmp/opencode/f5-sim/b.jsonl
python3 scripts/append-gate-result-log.py --input /tmp/opencode/f5-sim/gate-pass.json --log /tmp/opencode/f5-sim/a.jsonl --now 2026-01-01T00:00:00Z
python3 scripts/append-gate-result-log.py --input /tmp/opencode/f5-sim/gate-pass.json --log /tmp/opencode/f5-sim/b.jsonl --now 2026-01-01T00:00:00Z
python3 scripts/verify-gate-result-log.py --log /tmp/opencode/f5-sim/a.jsonl
python3 scripts/verify-gate-result-log.py --log /tmp/opencode/f5-sim/b.jsonl
```

Resultado esperado:
- as duas execuções de append (mesmo input + `--now` fixo) produzem o mesmo `hash`/cadeia para conteúdo equivalente;
- `verify-gate-result-log.py` retorna exit 0 e emite `replay_hash` determinístico; os dois logs devem produzir o mesmo `replay_hash`.
- adulteração de campo sem recalcular hash => `verify-gate-result-log.py` exit 2 (`hash_mismatch` ou `prev_hash_chain_mismatch`).
- `validate-control-plane-f3.py` => exit 0 (control plane verde; F1-class-c-approval-v2 disabled com evidência issue #35).
- `python3 -m pytest -q tests/test_f5_hash_chain_m8b.py` => verde.
- Referência detalhada: `docs/RUNBOOK-F5-HASH-CHAIN-LOG-M8B.md`.
