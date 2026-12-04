# Event Log Geral — Spec v1 (S5, repo-local)

Status: **implementação mínima repo-local (S5)**. Este documento descreve o schema/spec e o comportamento mínimo implementado no repositório. Não é SoT canônico do Orchestrator; não promove gates a bloqueante. Domínio **separado** do EXT registry (`ext-registry.v1`).

## 1. Objetivo e fronteira

- **Objetivo:** trilha append-only para auditoria e retomada repo-local de eventos do ecossistema (sessões, tarefas, gates, artefatos, diagnósticos), com validação determinística e replay.
- **Fronteira repo-local vs serviço externo:**
  - **Repo-local (esta S5):** schema versionado, arquivo JSONL append-only, lock `fcntl`, idempotência por `event_id`, validação/replay por script, testes determinísticos.
  - **Serviço externo / [LACUNA]:** ingestão centralizada, indexação/busca, replicação, retenção automática por job, enforcement de acesso multi-tenant, assinatura criptográfica, WORM storage, observabilidade de produção. Requer decisão de owner/runtime/plataforma antes de implementação.
- **Separação do EXT registry:** EXT registry (`schemas/ext-registry-event.v1.schema.json`, `scripts/validate-ext-registry.py`, `scripts/append-ext-registry-v1.py`) cobre consultas externas com transições de estado, revisão monotônica e evidências de transporte. O event log geral **não reutiliza** esses campos, scripts ou semântica; usa `schema_version: "event-log.v1"` e domínio próprio.

## 2. Artefatos

| Artefato | Caminho | Papel |
|---|---|---|
| Schema JSON | `schemas/event-log-event.v1.schema.json` | Contrato declarativo v1 |
| Validador/replay | `scripts/validate-event-log.py` | Valida JSONL, detecta corrupção/duplicatas |
| Append seguro | `scripts/append-event-log.py` | Valida, lock, idempotência, append atômico |
| Testes | `tests/test_event_log_s5.py` | Concorrência/corrupção/replay/idempotência |
| Spec | `docs/event-log-spec.md` | Este documento |

## 3. Formato

- Arquivo: **JSONL** (um objeto JSON por linha), UTF-8, append-only.
- `schema_version`: constante `"event-log.v1"`.
- `event_id`: string única (8-128, `[A-Za-z0-9._:-]`), **chave de idempotência**. Duplicata é rejeitada.

### 3.1 Campos obrigatórios

| Campo | Tipo | Observação |
|---|---|---|
| `schema_version` | const `"event-log.v1"` | Versão do contrato |
| `event_id` | string | Idempotência; único no log |
| `ts` | string date-time | ISO-8601 |
| `actor` | object `{kind,id}` | `kind`: `agent|human|system|script` |
| `event_type` | string | Estável, ex.: `session.started`, `task.updated`, `gate.decision` |
| `entity` | object `{kind,id}` | Entidade alvo do evento |
| `payload` | object | Dados do evento; sujeito a redação |
| `redaction` | object `{status,...}` | `none|redacted|partial`; `redacted|partial` exige `redacted_fields` |

### 3.2 Campos opcionais

`severity` (`debug|info|warn|error|audit`), `retention` (`{class,until?,policy_ref?}`), `correlation_id`, `causation_id`, `refs[]` (`{kind,value}`), `notes`.

## 4. Garantias de escrita

- **Validação pré-lock:** evento candidato é validado antes de adquirir lock de append.
- **Lock exclusivo:** `fcntl.flock(LOCK_EX)` no arquivo de log durante leitura/verificação/escrita.
- **Idempotência:** se `event_id` já existe, append retorna erro `duplicate_event_id` sem escrever.
- **Corrupção:** linhas malformadas/não-objeto no log existente fazem o append falhar com `malformed_existing_log` (fail-closed).
- **Atomicidade prática:** append escreve uma linha JSON + `\n`, `flush()` e `os.fsync()`. Em crash após escrita parcial, o validador/replay detecta corrupção JSON; recuperação exige intervenção manual/owner ([LACUNA] procedimento de repair automatizado).

## 5. Leitura / replay

- `validate-event-log.py --input <log.jsonl> [--strict]` lê o arquivo completo, valida cada evento, detecta JSON inválido, campos obrigatórios, tipos, duplicata de `event_id` e (em `--strict`) campos adicionais.
- Exit codes: `0` ok, `1` erros de validação, `2` uso/arquivo/parse.
- Replay básico = validação completa do log; consumidores devem tratar log inválido como sinal de bloqueio para retomada automática e escalar conforme política do projeto.

## 6. Privacidade, redação e retenção

### 6.1 Redação

- **Regra:** não gravar segredos, credenciais, tokens, PII sensível ou conteúdo confidencial em claro no `payload`/`notes`.
- `redaction.status`:
  - `none`: produtor declara que não houve redação necessária.
  - `redacted`: campos sensíveis removidos/mascarados; `redacted_fields` obrigatório.
  - `partial`: parte redatada; `redacted_fields` obrigatório.
- O validador verifica a **estrutura** da redação, não prova ausência de segredos. [LACUNA] scanner DLP/segredos integrado ao pipeline de append.

### 6.2 Retenção

- `retention.class`: `ephemeral|short|standard|long|permanent` (metadado declarativo).
- `retention.until`: opcional, ISO-8601.
- [LACUNA] política de retenção/purga automática, backup, criptografia em repouso e direito ao esquecimento; requer decisão de owner/compliance.

## 7. Uso

### Validar/replay

```bash
python3 scripts/validate-event-log.py --input /caminho/event-log.v1.jsonl --strict
```

### Append seguro

```bash
cat > /tmp/event.json <<'JSON'
{
  "schema_version": "event-log.v1",
  "event_id": "evt-20261204-0001",
  "ts": "2026-12-04T12:00:00Z",
  "actor": {"kind":"agent","id":"code-implementer"},
  "event_type": "task.updated",
  "entity": {"kind":"task","id":"S5"},
  "severity": "info",
  "payload": {"status":"done"},
  "redaction": {"status":"none"}
}
JSON
python3 scripts/append-event-log.py --event /tmp/event.json --log .opencode-local/event-log.v1.jsonl --strict
```

Default de `--log`: `~/.opencode/logs/event-log.v1.jsonl` (pode ser sobrescrito; para uso repo-local/testes, prefira caminho explícito no workspace temporário).

## 8. Limitações e [LACUNA]

- [LACUNA] serviço externo/indexação/consulta avançada/replicação.
- [LACUNA] política de retenção automática e purga segura.
- [LACUNA] scanner DLP/segredos no payload antes do append.
- [LACUNA] assinatura/verificação criptográfica de eventos.
- [LACUNA] compactação/snapshot para logs grandes (replay lê arquivo completo).
- [LACUNA] procedimento automatizado de repair para linha parcialmente escrita após crash.
- [LACUNA] integração com FSM/DP-4 como emissão obrigatória em runtime (requer decisão de SoT/owner; fora do escopo S5).

## 9. Não objetivos

- Não substitui EXT registry.
- Não é enforcement runtime.
- Não altera SoTs canônicos (`fsm-orchestrator.md`, `contrato-resumo-subagentes.md`, etc.).
- Não promove gate a bloqueante sem evidência/decisão registrada.
