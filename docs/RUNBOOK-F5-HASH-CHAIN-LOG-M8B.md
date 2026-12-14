# [REMOTO] Runbook F5 — Hash-chained gate-result log + Verify/Replay + M8-b (S16/V2-R6)

Status: draft (F5, Plano de Expansão v2) · Data: 2026-12-14 · Owner: code-implementer (F5)
Refs: `workspace/PLANO-EXPANSAO-GATES-V2.md` (M4, M8, S16, V2-R6, V2-R8, §3 linha F5), `contracts/gate-result-v1.json`, `contracts/control-plane-f3.json`, `workspace/baseline-f0.json`

## Propósito

Operar a trilha **hash-chained append-only** de resultados de gate (S16/M4) e o
cross-check executável de limiar F0 (M8-b), com replay determinístico e detecção
de adulteração:

- **Append** (`scripts/append-gate-result-log.py`): canonicaliza um gate-result,
  calcula `hash` SHA-256 do payload canônico (sem `hash`/`prev_hash`), encadeia
  `prev_hash` (GENESIS=`"0"*64` no primeiro registro) e acrescenta UMA linha
  JSONL canônica sob lock exclusivo + fsync. Duplicata de `event_id` => exit 2.
  Log existente malformado/cadeia/hash inválido => exit 3 (fail-closed, não
  encadeia em base podre).
- **Verify/Replay** (`scripts/verify-gate-result-log.py`): revalida contrato
  (perfil hashed), recalcula hash, verifica cadeia `prev_hash` e emite
  `replay_hash` determinístico = `sha256_hex("\n".join(hashes_em_ordem))`.
  Adulteração => exit 2; malformado/uso/log vazio => exit 3 (nunca PASS por
  omissão).
- **Cross-check M8-b** (`scripts/validate-baseline-f0-m8b.py`): compara
  `p95_atual <= p95_baseline * (1 + x_percent/100)` contra
  `workspace/baseline-f0.json`; regressão/missing => exit 2; malformado/uso =>
  exit 3. A ferramenta existe; o resultado depende de actuals do mesmo perfil
  (não presume PASS).

Exit codes (M4): **0** = pass; **2** = blocked/violação; **3** = malformado/uso/erro.
Exit 3 nunca significa PASS.

**[LACUNA] Gate Classe C (F1-class-c-approval-v2) permanece `disabled` por issue #35
aberta (critério de gate Classe C) — manter disabled até evidência completa + aprovação
Classe C (V2-R3). Nenhuma promoção realizada nesta fase.**

## Pré-req

- Repo clonado; Python 3.12+ (stdlib-only).
- Artefatos F5 presentes: `scripts/append-gate-result-log.py`,
  `scripts/verify-gate-result-log.py`, `scripts/validate-baseline-f0-m8b.py`,
  `tests/test_f5_hash_chain_m8b.py`.
- Fontes: `contracts/gate-result-v1.json`, `contracts/control-plane-f3.json`,
  `workspace/baseline-f0.json`.
- Contrato do evento de gate: perfil `hashed` (campos canônicos + `hash`; `prev_hash`
  sempre gravado no log). Serialização canônica: JSON UTF-8, chaves lexicográficas,
  `separators=(',',':')`.
- **Proibido tocar (M5/PR #23 congelado):** `scripts/enforce-external-send-gates.py`
  e `scripts/external_send_harness.py`.

## Comandos

```bash
# 1) Validar control plane F3 (M8) — deve permanecer verde
python3 scripts/validate-control-plane-f3.py

# 2) Preparar um gate-result de entrada (exemplo mínimo, ts fixo para replay)
cat > /tmp/opencode/f5-sim/gate-pass.json <<'JSON'
{"event_id":"evt-001","ts":"2026-01-01T00:00:00Z","run_id":"run-1","episode_id":"ep-1","scope_key":"scope.a","gate_name":"F1-gate-result-v1","mode":"report-only","decision":"pass","exit_code":0,"reason_code":"ok"}
JSON

# 3) Append (idempotência por event_id; --now fixa ts para replay determinístico)
python3 scripts/append-gate-result-log.py --input /tmp/opencode/f5-sim/gate-pass.json --log /tmp/opencode/f5-sim/gr.jsonl --now 2026-01-01T00:00:00Z

# 4) Verify + replay hash
python3 scripts/verify-gate-result-log.py --log /tmp/opencode/f5-sim/gr.jsonl

# 5) Demo replay determinístico (2 execuções => mesmo hash)
rm -f /tmp/opencode/f5-sim/a.jsonl /tmp/opencode/f5-sim/b.jsonl
python3 scripts/append-gate-result-log.py --input /tmp/opencode/f5-sim/gate-pass.json --log /tmp/opencode/f5-sim/a.jsonl --now 2026-01-01T00:00:00Z
python3 scripts/append-gate-result-log.py --input /tmp/opencode/f5-sim/gate-pass.json --log /tmp/opencode/f5-sim/b.jsonl --now 2026-01-01T00:00:00Z
python3 scripts/verify-gate-result-log.py --log /tmp/opencode/f5-sim/a.jsonl
python3 scripts/verify-gate-result-log.py --log /tmp/opencode/f5-sim/b.jsonl

# 6) Demo adulteração detectada (exit 2)
cp /tmp/opencode/f5-sim/a.jsonl /tmp/opencode/f5-sim/tampered.jsonl
python3 - <<'PY'
p='/tmp/opencode/f5-sim/tampered.jsonl'
obj=__import__('json').loads(open(p).readline())
obj['decision']='blocked'; obj['exit_code']=2  # adultera sem recalcular hash
open(p,'w').write(__import__('json').dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',',':'))+'\n')
print('tampered')
PY
python3 scripts/verify-gate-result-log.py --log /tmp/opencode/f5-sim/tampered.jsonl  # => exit 2

# 7) Cross-check M8-b (self-comparison documentada; não presume PASS em perfil diferente)
python3 - <<'PY'
import json
b=json.load(open('workspace/baseline-f0.json'))
# self-comparison (actual = baseline) — apenas demonstração da ferramenta; não é evidência de perfil de produção
a={'schema_version':'baseline-f0.v1','measurements':[{'name':m['name'],'latency_ms':{'p95':m['latency_ms']['p95']}} for m in b['measurements']]}
open('/tmp/opencode/f5-sim/actual-self.json','w').write(json.dumps(a))
print('ok')
PY
python3 scripts/validate-baseline-f0-m8b.py --baseline workspace/baseline-f0.json --actual /tmp/opencode/f5-sim/actual-self.json --profile-match skip

# 8) Testes F5
python3 -m pytest -q tests/test_f5_hash_chain_m8b.py

# 9) Diff vazio nos scripts congelados do PR #23 (M5)
git diff 4f3d3d8 -- scripts/enforce-external-send-gates.py scripts/external_send_harness.py
```

## Stop (2-3 condições)

1. **Stop imediato:** qualquer saída de append/verify/M8-b fora de `0/2/3`, ou
   `exit 0` em log adulterado/log vazio/malformado (PASS por omissão proibido).
2. **Stop de promoção Classe C:** qualquer tentativa de promover
   `F1-class-c-approval-v2` para `block` sem evidência completa + aprovador e sem
   resolução da issue #35 — manter `disabled` e registrar lacuna.
3. **Stop de escopo:** necessidade de alterar `scripts/enforce-external-send-gates.py`,
   `scripts/external_send_harness.py`, SoT do FSM, manifesto SoT ou o plano v2 —
   interromper e pedir decisão do mantenedor.

## Artefatos

| Artefato | Caminho | Papel |
|---|---|---|
| Append hash-chained | `scripts/append-gate-result-log.py` | append JSONL canônico com prev_hash/hash, lock, fail-closed |
| Verify/replay | `scripts/verify-gate-result-log.py` | valida cadeia/hash/contrato; replay hash determinístico |
| Cross-check M8-b | `scripts/validate-baseline-f0-m8b.py` | compara p95 actual vs baseline F0 (x_percent=20) |
| Control plane (M8) | `contracts/control-plane-f3.json` | evidência F1-class-c-approval-v2 menciona issue #35 (disabled); lacuna F0 atualizada com ferramenta M8-b |
| Baseline F0 | `workspace/baseline-f0.json` | fonte do limiar p95/tolerance (somente leitura) |
| Testes F5 | `tests/test_f5_hash_chain_m8b.py` | hash-chain, replay determinístico, adulteração negativa, M8-b, control plane |
| Este runbook | `docs/RUNBOOK-F5-HASH-CHAIN-LOG-M8B.md` | V2-R8 |

## Owner

- **Execução/operacional:** orchestrator-local (Classe B — executa com evidência).
- **Promoção M8 de gates críticos (Classe C):** Lucinei (mantenedor), com
  evidência preenchida + aprovador no control plane. `F1-class-c-approval-v2`
  permanece **disabled** enquanto issue #35 estiver aberta (sem promoção).
- **Gates congelados PR #23:** mantenedor (M5 — diff vazio).

## Rollback

1. Reverter o commit F5 na branch: `git revert <sha>` (não força-push; merge via PR).
2. Restaurar `contracts/control-plane-f3.json` para a última versão válida e
   rodar `python3 scripts/validate-control-plane-f3.py` (exit 0).
3. Remover `scripts/append-gate-result-log.py`, `scripts/verify-gate-result-log.py`,
   `scripts/validate-baseline-f0-m8b.py` e o runbook/teste F5 se necessário.
   Logs JSONL em `/tmp` são descartáveis; logs operacionais devem ser preservados
   para auditoria antes de remoção.

## Simulação

Evidência esperada (reproduzível localmente):

- `validate-control-plane-f3.py` => exit 0 (F1-class-c-approval-v2 disabled, evidência com issue #35).
- `append-gate-result-log.py` com mesmo input+`--now` fixo => mesmo `hash` em duas
  execuções independentes (logs diferentes); `verify-gate-result-log.py` => mesmo `replay_hash`.
- Adulteração de campo no JSONL (sem recalcular hash) => `verify-gate-result-log.py` exit 2
  (`hash_mismatch` ou `prev_hash_chain_mismatch`).
- `validate-baseline-f0-m8b.py` self-comparison (actual = baseline, `--profile-match skip`)
  => exit 0 (demonstração da ferramenta; **não** é evidência de PASS de perfil de produção).
- `pytest -q tests/test_f5_hash_chain_m8b.py` => verde, contagem reportada.

Protocolo [REMOTO]: títulos/comentários de commit/PR futuros desta entrega devem começar
com `[REMOTO]` (ex.: `[REMOTO] F5 hash-chain log + M8-b`).
