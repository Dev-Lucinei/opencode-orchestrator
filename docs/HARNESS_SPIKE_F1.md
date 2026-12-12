# HARNESS SPIKE F1 — Registro (Fase -1 / F0 / F0.5 / F1)

## Escopo
Registro determinístico do spike/piloto da Solução B mínima (wrapper canônico de gates) para consulta/envio externo. Sem navegação automática, sem chamada de API externa, sem commit/push.

## F-1 — Spike (protocolo/canal)

- **Conclusão (viável, parcial):** B mínima viável como **wrapper canônico** que executa gates CLI com exit code determinístico (`0=pass/ok`, `2=blocked`, `3=uso/erro`) **antes** da ação de envio.
- **[LACUNA runtime]:** não há interceptação interna de tool-call do OpenCode neste runtime; o enforcement depende de disciplina operacional (usar o wrapper/gates antes do envio). O harness não prova nem executa o envio real.
- **Evidência:** scripts existentes executam e bloqueiam conforme esperado:
  - `scripts/enforce-external-send-gates.py` (gates RC-A..D)
  - `scripts/external_send_harness.py` (FSM + log hash-chained + orquestração)
  - Testes: `tests/test_enforce_external_send_gates.py`, `tests/test_external_send_harness.py` (validados via `make validate-harness` / pytest no repo).

## F0 — Baseline (exits reais)

Artefatos reais (bundle baseline): `/tmp/opencode/harness-baseline/` (`preflight.json`, `hash-mismatch.json`, `hash-match.json`, `exits.txt`).

Comandos (replay baseline, enforcer direto):

```bash
# preflight (RC-A)
python3 scripts/enforce-external-send-gates.py preflight \
  --artifact /tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/preflight-send.raw.json \
  --max-age-seconds 1800
# => exit 0

# hash mismatch (RC-B) — hash aprovado NÃO corresponde ao pacote
python3 scripts/enforce-external-send-gates.py hash \
  --package /tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/package.exact.md \
  --approved-sha256 d40821d70fd7e7ca0dd49f90cb99349bf5a2393884fc84f2609266196be96f6f
# => exit 2 (blocked, hash mismatch)

# hash match (RC-B) — hash aprovado corresponde ao pacote
python3 scripts/enforce-external-send-gates.py hash \
  --package /tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/package.exact.md \
  --approved-sha256 0c44b262913d5bb599d39162995c827bf0e981e0504aa29a0e7cf65980593a9e
# => exit 0 (pass)
```

Exits reais registrados (`/tmp/opencode/harness-baseline/exits.txt`):

```text
P_EXIT=0
M_EXIT=2
OK_EXIT=0
```

Resumo factual dos resultados (JSONs do bundle baseline):
- preflight: `ok=true status=pass` (exit 0).
- hash mismatch: `ok=false status=blocked` (exit 2), `approved_sha256=d40821...6f6f`, `computed_sha256=0c44b2...3a9e`.
- hash match: `ok=true status=pass` (exit 0), `approved_sha256=computed_sha256=0c44b2...3a9e`.

**Determinismo (rerun):** mesma entrada + mesmos artefatos => mesma decisão/exit code (rerun determinístico idêntico observado no baseline; sequência idêntica em dirs limpos produz mesmos estados/exits/seq/from-to/hashes conforme testes do harness).

## F0.5 — Reconciliação (estado local)

- Manifesto de estado: `/tmp/opencode/harness-reconcile/state-manifest.json` (`ts=2026-12-12T03:49:16Z`, `repo=/home/lucinei/projetos/opencode-orchestrator`, `branch=harness-b-minima`, `base=master`).
- Contagem: **15 arquivos, 0 unknown** (classes: `pre-existente-sessao-anterior=10`, `enforcement-harness-b-minima=5`).
- Divergência registrada: **sandbox vs local** (execução/evidência coletada em sandbox; reconciliação exigiu manifesto explícito de estado para evitar confundir artefatos locais pré-existentes com entregáveis do piloto). Classificação preservada no manifesto; nenhum item "unknown".

## F1 — Piloto (harness)

Objetivo: provar bloqueio/pass pelo wrapper canônico antes do envio (sem envio real).

- `check-pre-send` **bloqueia** quando hash diverge (exit 2, transição para `BLOCKED`, `gate_results` registrados) e **passa** quando hash corresponde + preflight/approval válidos (exit 0, transição para `READY_TO_SEND`).
- `verify-log` **ok** (cadeia de hash íntegra; `prev_hash`/`event_hash` verificáveis).

Comandos canônicos (piloto, determinísticos com `--now`):

```bash
# init
python3 scripts/external_send_harness.py init \
  --run-id run-f1 --ext-id EXT-F1 --target-url https://chat.deepseek.com/ \
  --out-dir /tmp/opencode/external-consult/EXT-F1 --now 2026-12-12T00:00:00Z

# transições de preparo (evidência humana/processo)
python3 scripts/external_send_harness.py transition --run-state /tmp/opencode/external-consult/EXT-F1/run_state.json --to PREFLIGHT_OK --now 2026-12-12T00:00:01Z
python3 scripts/external_send_harness.py transition --run-state /tmp/opencode/external-consult/EXT-F1/run_state.json --to APPROVED --note "Gate Humano 1 registrado" --now 2026-12-12T00:00:02Z

# gate pré-envio (wrapper canônico) — ESPERADO: bloqueio em mismatch
python3 scripts/external_send_harness.py check-pre-send \
  --run-state /tmp/opencode/external-consult/EXT-F1/run_state.json \
  --preflight /tmp/opencode/harness-baseline/preflight.json \
  --package /tmp/opencode/external-consult/EXT-20261211-deepseek-browser-automation-0001-rerun-local/package.exact.md \
  --approval-record <approval.json-com-hash-aprovado> \
  --expected-ext-id EXT-F1 --expected-target https://chat.deepseek.com/ \
  --max-age-seconds 1800 --now 2026-12-12T00:00:03Z
# exit 2 => BLOCKED (mismatch) | exit 0 => READY_TO_SEND (match)

# verificação de cadeia + status
python3 scripts/external_send_harness.py verify-log --log /tmp/opencode/external-consult/EXT-F1/events.jsonl
python3 scripts/external_send_harness.py status --run-state /tmp/opencode/external-consult/EXT-F1/run_state.json
```

Nota: `check-pre-send` usa o `approved_sha256` **do approval-record** (não de flag solta); mismatch/hash inválido => fail-closed (exit 2).

## Referências
- `docs/HARNESS_B_MINIMA.md` (contrato B mínima / FSM / formato de evento)
- `docs/EXTERNAL_SEND_GATES.md` (gates RC-A..D)
- `scripts/external_send_harness.py`, `scripts/enforce-external-send-gates.py`
- Evidência baseline: `/tmp/opencode/harness-baseline/exits.txt` (+ `preflight.json`, `hash-mismatch.json`, `hash-match.json`)
- Reconciliação: `/tmp/opencode/harness-reconcile/state-manifest.json`
