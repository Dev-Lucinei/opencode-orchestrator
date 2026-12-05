Status: proposal-quarantined

# ADR — Emissão fail-open do event log pelo FSM em `F_SYN`

Decisão registrada: **aceita** pelo mantenedor em 2026-12-05 (Classe C — loop `enforcement-observability`, volta 5). Este ADR é registro de decisão (não normativo por si); a regra normativa vive no SoT `references/fsm-orchestrator.md`.
Escopo: repo-local (`event-log.v1`, S5). Não promove gate a bloqueante nem cria serviço externo.

## 1. Contexto

O event log geral repo-local (`docs/event-log-spec.md`, schema `event-log-event.v1`) já possui
schema versionado, validador/replay (`scripts/validate-event-log.py`) e append seguro com lock,
idempotência e atomicidade (`scripts/append-event-log.py`). Faltava, porém, **emissão operacional
real pelo FSM**: o `F_SYN` (síntese/resposta final) não deixava trilha auditável, então o gap
`event_log_operacional` permanecia aberto no audit do loop `enforcement-observability`
(`scripts/debt-audit.py`).

A spec do event log explicitamente registrava `[LACUNA]` "integração com FSM/DP-4 como emissão
obrigatória em runtime (requer decisão de SoT/owner)". Esta ADR fecha essa decisão para o caso
mínimo repo-local.

## 2. Decisão

Em `F_SYN`, o Orchestrator emite **um** evento mínimo via wrapper dedicado:

```bash
python3 scripts/emit-fsyn-event.py --event-type fsyn --status <status> --scope-key <scope_key>
```

O wrapper monta o evento e delega a escrita ao `append-event-log.py` (mesmo contrato de validação,
lock, idempotência e atomicidade). A regra normativa vive em `references/fsm-orchestrator.md`
(SoT) e é resumida em `orchestrator-agent.md §3.9`.

### 2.1 Política fail-open

A emissão é **observabilidade**, não controle de correção. Portanto:

- **Falha de append nunca bloqueia a resposta.** Se a escrita falhar (log corrompido, path sem
  permissão, validador indisponível etc.), o wrapper imprime um aviso em stderr
  (`[AVISO] event log: <motivo>`) e retorna **exit 0**.
- O `F_SYN` prossegue normalmente; o aviso pode ser citado em `riscos`/`pendencias`, mas não
  altera `status` nem impede a resposta.
- Isso é coerente com a postura da spec (§4: o append é *fail-closed* para **corrupção do log**;
  o wrapper é *fail-open* para **a resposta do agente**). O log nunca é corrompido por escrita
  parcial porque a atomicidade continua no `append-event-log.py`.

## 3. Formato mínimo do evento

Conforme `docs/event-log-spec.md` §3 e `schemas/event-log-event.v1.schema.json`:

| Campo | Valor |
|---|---|
| `schema_version` | `"event-log.v1"` |
| `event_id` | `fsyn-<uuid4hex>` (único; chave de idempotência) |
| `ts` | ISO-8601 UTC |
| `actor` | `{"kind":"script","id":"emit-fsyn-event"}` |
| `event_type` | valor de `--event-type` (default `fsyn`; pattern `[a-z0-9][a-z0-9._:-]*`) |
| `entity` | `{"kind":"fsm","id":<scope_key truncado>}` |
| `severity` | `info` |
| `payload` | `{"status":<status>,"scope_key":<scope_key>,"evidence":<evidence?>}` |
| `redaction` | `{"status":"none"}` |

Campos de texto livre são truncados (≤256 chars) para manter o evento dentro dos limites do
schema e evitar inflar o log.

## 4. Onde o log vive

O wrapper não fixa caminho: usa o default do `append-event-log.py`
(`~/.opencode/logs/event-log.v1.jsonl`) ou o caminho passado por `--log`. Log de runtime
**não é versionado**. Para testes/uso repo-local, usar caminho explícito em diretório temporário.

## 5. Privacidade e redação

- Nunca gravar segredos, credenciais, tokens ou PII sensível em `payload`/`notes`
  (`docs/event-log-spec.md` §6).
- O wrapper recebe apenas `status`, `scope_key` e `evidence` (texto curto e truncado). Não lê
  ambiente nem conteúdo de arquivos.
- `redaction.status = "none"` declara que o produtor não enviou material sensível; a
  responsabilidade de não passar segredo nos flags é do chamador (regra também no SoT).
- `[LACUNA]` scanner DLP/segredos no pipeline de append permanece em aberto (spec §8).

## 6. Idempotência

`event_id` é único por emissão (`fsyn-` + `uuid4().hex`), então reexecuções não colidem. O
`append-event-log.py` rejeita `event_id` duplicado (`duplicate_event_id`) sem escrever; como a
geração é aleatória, colisão é desprezível. Replay/validação detecta duplicatas no log.

## 7. Rollback

Reverter é local e não-destrutivo:

1. Remover as 1-2 linhas de emissão do `orchestrator-agent.md §3.9` e do
   `references/fsm-orchestrator.md`.
2. Rodar `python3 scripts/validate-sot-manifest.py --manifest references/sot-manifest.json --update`
   para recalcular o `sha256` do SoT alterado.
3. Opcionalmente remover `scripts/emit-fsyn-event.py`, os testes e esta ADR; o event log de
   runtime não exige limpeza (fica fora do repo).

Nenhum dado versionado depende do log; reverter não corrompe estado.

## 8. Consequências e limites

- **Consequências positivas:** `F_SYN` deixa trilha auditável; o gap `event_log_operacional` é
  fechado no audit; sem impacto no caminho crítico da resposta (fail-open).
- **Limites / `[LACUNA]`:**
  - Emissão é *best-effort*: um log indisponível simplesmente não registra (aviso em stderr).
    Não há retry nem buffer em disco.
  - Sem serviço externo/indexação/replicação/consulta avançada (spec §8).
  - Sem política automática de retenção/purga, backup ou criptografia em repouso.
  - Sem assinatura/verificação criptográfica de eventos.
  - Sem scanner DLP/segredos integrado ao append.
  - Não é enforcement runtime: o evento registra, não bloqueia.
