---
name: consultar-agente-externo
type: workflow
description: >
  Executa consulta a agente externo (Gemini/DeepSeek/outro) de forma determinística
  com transporte dual: OpenCode browse primário, kimi-webbridge fallback. Classifica
  ambiente uma vez, aplica gates de segurança, captura evidência rastreável, classifica
  achado localmente e atualiza registry EXT v1. Use quando precisar despachar pacote
  factual para agente web externo.
tools:
  - opencode-browse (tools.browse.* via execute, primário)
  - kimi-webbridge (http://127.0.0.1:10086/command, fallback)
  - filesystem (/tmp/opencode/, registry EXT v1 fora do repo)
---

# Consultar Agente Externo (determinístico, transporte dual)

## Objetivo
Obter resposta `captured` (ou estado honesto `partial/blocked/awaiting_human_gate`) com evidência auditável, classificação local do achado e registry atualizado, usando **browse primário / kimi-webbridge fallback**, sem retry cego.

## Pré-condições
- [ ] Pacote factual preparado (1 artefato + 1 pergunta), sem segredos/PII.
- [ ] Registry EXT v1 acessível (resolução: **1)** path configurado pelo projeto/ambiente; **2)** convenção `$AGENTS_HOME/docs/external-consultations/registry.jsonl` (fora do repo). Criar se ausente. Sem hardcode de path pessoal).
- [ ] Confirmação explícita do usuário será obtida antes de qualquer submit (preferir ferramenta `question` do OpenCode quando disponível; fallback textual controlado).

## Estado mínimo (local; não enviar ao agente externo)
```yaml
ext_id: null
session: ext-<ext_id>
agent: gemini|deepseek|other
transport: null            # transport_selected (browse|kimi-webbridge)
transport_attempted: []    # ex.: [browse, kimi-webbridge] (vocabulário definido em references/transport-selector-and-registry-schema.md)
transport_selected: null   # browse|kimi-webbridge
transport_handle: null     # tab:<id>|session:ext-<EXT_ID>
preflight_snapshot: null   # incluir evidência raw/path + attempted/selected + bound aplicado
ambiente_classe: null      # A_pronto|B_sem_aba|C_auth_ou_handoff|D_bloqueado
reclassificado: false
# Sanitização local (ergonomia; campos separados permitidos no estado local)
# Mapeamento obrigatório para o evento JSONL (shape do schema v1):
# sanitization: {status: <PASS|FAIL>, sha256: <hex64>, matches_count: <int>}
sanitization_status: null      # PASS|FAIL
sanitization_sha256: null
sanitization_matches_count: null
status: prepared
transport_state: null      # CAPTURED|TRUNCATED|PARTIAL|BLOCKED|AWAITING_HUMAN_GATE
truncation_signals: []
evidence_paths: []
# Contrato de continuação de fase (local; retomar sem re-descoberta completa)
expected_url: null
composer_fingerprint: null # len/head hash ou head+len do pacote no compositor
pkg_sha256: null           # sha256 do pacote sanitizado (reusar sanitization_sha256)
submit_externo_detectado: false # local; registrar em notes quando true
# Classificação local (NÃO é campo do ext-registry.v1; não enviar ao schema)
finding_classification: null   # informativo|hipotese|confirmado_localmente
local_reconciliation: null     # resumo curto; completo fica na resposta local
```

> **Nota:** em volta iterativa local, controle de volta/limite/ausência de evidência fica no estado local. O envio ao consultor externo é pacote factual read-only sanitizado + pergunta objetiva, sem YAML/formato interno do orquestrador.

## Passo 0 — Resolver ID/sessão/registry
- Resolver registry (ordem): **1)** path configurado pelo projeto/ambiente; **2)** convenção `$AGENTS_HOME/docs/external-consultations/registry.jsonl` (fora do repo). Criar se ausente. Sem hardcode de path pessoal.
- Localizar por `id/topic` no registry resolvido.
- Mesmo assunto => reutilizar `EXT_ID`; novo assunto => `EXT-<YYYYMMDD>-<agente>-<slug>-<seq4>`, `session=ext-<EXT_ID>`.
- **Ordem:** executar **Passo 1 (preflight + evidência raw)** antes de investir no pacote completo; só então montar/sanitizar o pacote completo.
- Executar sanitização mecânica mínima necessária antes do primeiro append (scan real; **não inventar** sha256/matches). Gerar evento `prepared` (schema v1) com `event_id`, `revision`, `target`, e `sanitization` como objeto válido `{status, sha256, matches_count}` (mapeado dos campos locais `sanitization_status/sha256/matches_count`). O estado local pode usar campos separados para ergonomia, mas o evento JSONL DEVE usar `sanitization` como objeto (shape do schema). Se houver FAIL, registrar bloqueio e não enviar.

## Passo 1 — Preflight de transporte (pré-requisito; ANTES do pacote completo)
**Pré-requisito obrigatório:** executar preflight e capturar evidência raw **antes** de investir no pacote completo. Se ambos os transportes estiverem indisponíveis, registrar lacuna mínima bloqueada (`EXT_ID` + preflight + `nextStep`) e parar (não montar/enviar pacote completo).

1. **Browse (primário):** `tools.browse.status()`/`browse status --json` (ou chamada equivalente). Registrar `transport_attempted=browse`.
   - Se a tool `browse` estiver ausente no runtime: tratar como indisponível e registrar evidência raw de ausência (erro/stack/indício de tool ausente).
   - Se `connected==true` => `transport_selected=browse`.
2. **Kimi fallback (2ª opção):** `GET /status` em `http://127.0.0.1:10086/status`. Registrar `transport_attempted=kimi-webbridge`.
   - Se `Connection refused` => `kimi-webbridge start` **1x**, aguardar e entrar no poll.
   - Se `running && extension_connected` => `transport_selected=kimi-webbridge`.
   - Se `running && !extension_connected` => poll read-only do `/status` a cada 2-3s por até 30s aguardando `extension_connected:true` (reconexão WebSocket async; amostra única é **indeterminada**, não bloqueio). Se conectar, `transport_selected=kimi-webbridge`; se o bound de 30s expirar, declarar bloqueio.
3. Se nenhum selecionado => `blocked` com `nextStep` acionável (ex.: ativar extensão/abrir perfil/compartilhar aba; verificar mismatch/versões); registrar lacuna mínima (`EXT_ID` + preflight + `nextStep`) e encerrar.

**Evidência raw (obrigatória):** salvar artefato raw de preflight em `/tmp/opencode/external-consult/<EXT_ID>-preflight.json` (ou preflight da sessão). Distinguir `transport_attempted` vs `transport_selected` no `preflight_snapshot`/`notes`. Registrar bound aplicado: `poll 2-3s/30s; start 1x; n/a` (conforme o caso).

**Fingerprint/target:** usar fingerprint real observado (ex.: URL/título/DOM alvo quando houver página). **Nunca** placeholder. Em preflight bloqueado sem página aberta => `fingerprint/lacuna: lacuna:no-target-page-opened-preflight-blocked` (explícito).

**Regra:** sem restart/stop/uninstall em loop; sem terceira variação. Amostra única `extension_connected:false` com daemon `running:true` não é `blocked`; usar bound de 30s de poll read-only antes de declarar bloqueio.

### Regra canônica de rerun (mesmo envio lógico)
- Reutilizar o mesmo `EXT_ID` + pacote + `sha256` do pacote sanitizado para o mesmo envio lógico.
- Novo estado de ciclo de vida = `revision + 1` + novo `event_id` (append real no registry; `revision==1 ↔ from_status:null`, `revision>1 ↔ from_status` conforme `TRANSITIONS`).
- Sequência canônica: `preflight` -> `gate/sanitização` -> `send` (com confirmação) -> `capture` -> `append real`.
- `dry-run` apenas para teste/validação; não substitui append real do evento de ciclo de vida.

## Passo 2 — Classificar ambiente (1 observação)
Obter evidência read-only (find_tab/tabs + URL/título/snapshot).
0. **Alvo conhecido:** ir direto a `find_tab {url: "<domínio/URL>", active: true}` (barato, determinístico). Se encontrada, anexar via `tab`/handle e **NUNCA** fechar aba `borrowed:true` na limpeza (confirmar `borrowed` via `list_tabs` apenas quando for fechar/limpar ou quando houver ambiguidade). `list_tabs` apenas para inventário/limpeza no encerramento ou quando alvo desconhecido/ambíguo.

| Sinal | Classe | Caminho |
|---|---|---|
| Aba/chat alvo pronto e autenticado | `A_pronto` | anexar/usar aba |
| Domínio conhecido, sem aba no contexto | `B_sem_aba` | abrir nova aba |
| Login/2FA/CAPTCHA/perfil isolado/ambiguidade | `C_auth_ou_handoff` | gate humano/handoff; não bypass |
| Daemon/extensão indisponível ou alvo inválido | `D_bloqueado` | blocked |

`reclassificado` máx. 1x. Falha após reclassificação => `blocked`.

## Passo 3 — Anexar/abrir e verificar alvo
- **Browse:** `navigate`/`tabs`; guardar `tab`.
- **Kimi (alvo conhecido):** `find_tab` por URL/chat salvo → anexar; fallback `navigate newTab` no contexto conectado só se ausente. `list_tabs` apenas para inventário/limpeza/ambiguidade (respeitar `borrowed:true`; nunca fechar aba borrowed). Guardar handle de aba/sessão.
- **OBRIGATÓRIO:** verificar `location.href`, título e presença de compositor antes de fill. Alvo incerto => parar.
- **Contrato de continuação (fase):** ao retomar, carregar `tab/transport_handle`, `expected_url`, `composer_fingerprint` (len/head hash ou head+len), `pkg_sha256`; verificar fingerprint (não re-descoberta completa), mas **sempre** re-snapshot antes de agir.

## Passo 4 — Sanitização mecânica
- Grep padrões sensíveis + SHA256 no pacote/prompt (scan real).
- Registrar localmente (ergonomia) `sanitization_status`, `sanitization_sha256`, `sanitization_matches_count`.
- **Mapeamento local->schema (inequívoco):** estado local pode usar campos separados, mas o evento JSONL DEVE usar `sanitization` como objeto `{status, sha256, matches_count}` (shape exigido pelo schema v1). **NÃO** emitir `sanitization_status/sha256/matches_count` como campos soltos no evento.
- `PASS` => seguir; `FAIL` => `BLOCKED_SECURITY:SANITIZATION_FAIL`, não enviar.

## Passo 5 — Evidência pré-fill + Gate Humano 1
- Capturar `snapshot` a11y (texto) como evidência **pré-fill** (barato; refs/estado do compositor).
- Capturar **um único screenshot pré-submit** como evidência de tela (antes do submit). Se vier do daemon kimi-webbridge, registrar o **path original do daemon** diretamente em `evidence_paths` (local/estável) — **não** copiar para `/tmp/opencode/` só por cópia. Para browse/outros, path local/estável.
- Consolidar evidências em JSONL append-only por sessão/fase (`/tmp/opencode/<session>-evidence.jsonl`, 1 linha por evento: `preflight,find_tab,snapshot,fill,presend_fingerprint,submit,wait,postcheck,read_page,screenshot,state`). Permitir arquivo separado apenas para payload grande (response `.md`, screenshot `.png`). Helper opcional: `python3 scripts/kimi_webbridge_helper.py append-evidence --file /tmp/opencode/<session>-evidence.jsonl --session <session> --ext-id <EXT_ID> --phase <fase> --status <ok|fail|blocked> --detail '<json>'`.
- Solicitar confirmação explícita (preferir ferramenta `question` do OpenCode quando disponível; fallback textual controlado): `CONFIRMAR ENVIO? EXT_ID=<...> TARGET=<url> SESSION=<...> PKG=<path> [sim/nao]`.
- Sem `sim` explícito: não enviar.

## Passo 5.1 — Submit idempotente (OBRIGATÓRIO em abas borrowed)
Antes de executar o submit aprovado no Gate Humano 1:
1. Snapshot interativo → verificar fingerprint de pré-estado: (a) URL/título inalterados desde o prefill; (b) compositor AINDA preenchido com o pacote (evaluate read-only: len > 0 e head confere); (c) nenhum user-turn novo após o prefill.
2. Se fingerprint confere → submit (send_keys Enter).
3. Se fingerprint diverge (estado já transitado) → NÃO submeter; registrar `submit_externo_detectado=true` (estado local/notes); seguir direto para verificação pós-envio/captura.
4. NUNCA executar send_keys/click como "cumprimento de contrato" sem a verificação do passo 1.

**Aplicação:** obrigatório especialmente em abas `borrowed:true`; recomendado em qualquer retomada de fase.

## Passo 6 — Envio robusto + verificação de estado
- **Pré-requisito:** executar Passo 5.1 (submit idempotente) antes de qualquer submit.
- **Browse:** `fill`/`type`/`press`/`click`; preferir seletor/ref estável do snapshot atual.
- **Kimi (receita verificada para Gemini/DeepSeek):**
  1. `snapshot {interactive: true}` → localizar textbox do compositor (guardar @ref).
  2. `fill {selector: "@ref", value: <pacote sanitizado>, snapshot: true}` — o compositor é contenteditable; fill dispara os eventos do framework; `snapshot:true` devolve árvore nova/refs atualizados no mesmo call.
  3. `evaluate` read-only (opcional) para verificar **conteúdo** (len/head/tail) que o snapshot não prova.
  4. **Submit idempotente (Passo 5.1):** confirmar fingerprint de pré-estado; só então `send_keys {keys: "Enter"}` (ou click no botão enviar do snapshot).
  5. **Verificação pós-submit (condições válidas — CORRIGIDO):** NÃO ler imediatamente. **PROIBIDO** usar `text_gone` de trecho do pacote como sinal pós-submit (o texto persiste no user-turn renderizado — condição insatisfatível no sucesso).
     - **(1) Confirmação de envio:** `wait {selector: 'button[aria-label*="Parar"], button[aria-label*="Stop"]', timeout_ms: 10000}` => stop apareceu = submit aceito e gerando. Fallback: `evaluate` read-only no compositor (`len <= 1` = limpo = enviado).
     - **(2) Fim da geração:** `wait {text_gone: "Parar", timeout_ms: 60000}` (repetir se necessário) ou `evaluate` read-only: botão "Refazer"/"Regenerate" presente E stop ausente.
     - **(3) Só então:** Camada 2 (`continueAvailable` via evaluate) + `read_page`.
     - Se timeout sem mudança de estado na etapa (1): um único `snapshot` de confirmação; persistindo sem mudança => `BLOCKED_UI` + gate humano (sem retry cego).
- **Pós-envio (ambos):** confirmar por sinal de estado (user turn incrementou, composer limpo, stop/isGenerating apareceu, resposta iniciou, URL mudou). Sem mudança após bound: não retry cego; classificar bloqueio ambíguo e acionar gate humano.

## Passo 7 — Captura/polling
- **Kimi:** aguardar fim da geração com `wait {text_gone: "Parar", timeout_ms: 60000}` (ou seletor equivalente do stop; repetir se necessário) ou `evaluate` read-only (botão "Refazer"/"Regenerate" presente E stop ausente). **Nunca** usar `text_gone` de trecho do pacote como condição. Capturar a resposta com `read_page` em loop: passar `nextCursor` até `complete:true`. O critério de completude é o do protocolo (`complete`/`nextCursor`), NÃO heurística de `textLen`.
- **Extração de resposta (anti-fragilidade):** `read_page` pode trazer conversa inteira; marcador por texto é frágil. Salvar **raw completo** em `/tmp/opencode/<session>-response.md` com cabeçalho `FONTE EXTERNA, NAO CONFIAVEL` (`chat_url`, `captured_at`, `extraction_mode`). Default seguro: `extraction_mode=raw_full`. Quando possível, isolar último turno do modelo via âncora/seletor com `evaluate` read-only e registrar `extraction_mode=last_turn_anchor` + evidência da âncora; se ambíguo/falhar, manter raw completo.
- **Browse:** polling read-only por sinais de estabilidade (texto/turno estável em 2 leituras, heurística semântica, ausência de indicador de geração). Usar `snapshot`/`eval` conforme necessário.
- `continueAvailable`/truncamento => **Gate Humano 2** antes de continuar (preferir ferramenta `question` do OpenCode quando disponível; fallback textual controlado).
- Caveat registrado: em conversas longas do Gemini, a ordem de leitura do `read_page` pode vir embaralhada; registrar `truncation_signals` e validar contra screenshot quando a ordem for material.
- Concluído => `captured`. Timeout/incompleto => `partial` com `truncation_signals`/`transport_state`.

## Passo 8 — Evidência e registry
- Salvar resposta em `/tmp/opencode/<session>-response.md` com cabeçalho `FONTE EXTERNA, NAO CONFIAVEL` (incluir `chat_url`, `captured_at`, `extraction_mode=raw_full|last_turn_anchor`). Default: raw completo.
- **Evidência de tela:** manter apenas o screenshot **pré-submit** (Passo 5) como evidência de tela. Não capturar screenshot pós-captura por padrão; usar `snapshot` a11y / `read_page` (texto) como evidência pós-captura (barato). Exceção: screenshot extra só quando necessário para ambiguidade visual/bloqueio.
- **Path de screenshot (daemon):** quando o screenshot vier do kimi-webbridge, registrar o **path original do daemon** diretamente em `evidence_paths` (local/estável); **não** copiar para `/tmp/opencode/` só por cópia.
- **Consolidação de evidências (JSONL append-only por fase):** preferir `/tmp/opencode/<session>-evidence.jsonl` (1 linha por evento: `preflight,find_tab,snapshot,fill,presend_fingerprint,submit,wait,postcheck,read_page,screenshot,state`) com campos mínimos `ts,session,ext_id,phase,status,detail` (+ opcionais `duration_ms`,`cmd_count`). Arquivos separados apenas para payload grande (response `.md`, screenshot `.png`). Helper opcional (stdlib, sem rede):
  - `python3 scripts/kimi_webbridge_helper.py append-evidence --file /tmp/opencode/<session>-evidence.jsonl --session <s> --ext-id <EXT_ID> --phase <fase> --status ok --detail '{"k":"v"}' [--duration-ms N] [--cmd-count N]`
  - `python3 scripts/kimi_webbridge_helper.py append-evidence-batch --file /tmp/opencode/<session>-evidence.jsonl --events-file /tmp/opencode/<session>-events.json`
  - `python3 scripts/kimi_webbridge_helper.py verify-presubmit --expected-url <url> --actual-url <url> --composer-text-file /tmp/opencode/<session>-prompt.txt --expected-composer-len <N> --expected-composer-head '<head>'` (exit!=0 em mismatch/bloqueio; JSON com `ok/submit_externo_detectado/mismatches/reasons`)
  - `python3 scripts/kimi_webbridge_helper.py save-response --file /tmp/opencode/<session>-response.md --session <s> --ext-id <EXT_ID> --chat-url <url> --extraction-mode raw_full --text-file /tmp/opencode/<session>-response-raw.txt`
  - `python3 scripts/kimi_webbridge_helper.py fill-cmd --session <s> --selector '@e1' --prompt-file /tmp/opencode/<session>-prompt.txt --out /tmp/opencode/<session>-cmd.json`
  - Template de mission contract (JSON, stdlib): `templates/mission_contract_template.json` — submit externo NÃO é pré-autorizado por padrão; gates obrigatórios incluem Gate Humano 1 (submit externo), Gate Humano 2 (continue truncado), upgrade/instalação, mudança de permissões browser e ações Classe C.
- Gerar evento `ext-registry.v1` válido (schema) e append via wrapper (validação strict + anti-duplicidade + schema + lock):
  - Comando canônico portátil: `python3 $OPENCODE_HOME/scripts/append-ext-registry-v1.py --event /tmp/opencode/<session>-event.json [--dry-run]`
  - No repo (quando aplicável): `python3 scripts/append-ext-registry-v1.py --event /tmp/opencode/<session>-event.json [--dry-run]`
- Campos mínimos do evento: `status`, `from_status/to_status/reason`, `transport`, `transport_handle`, `target`, `preflight_snapshot`, `sanitization` (objeto `{status,sha256,matches_count}`), `evidence_paths`, `risk_notes`, `transport_state`, `truncation_signals`.
- **Mapeamento local->schema (inequívoco):** estado local pode usar campos separados para ergonomia, mas o evento JSONL DEVE usar `sanitization` como objeto `{status,sha256,matches_count}` (shape do schema). Não emitir campos soltos.
- **Classificação local (convenção opcional, sem mudança de schema):** o achado completo fica na resposta local. Para trilha auditável local, PODE prefixar `notes` com `finding_classification=<informativo|hipotese|confirmado_localmente>; local_reconciliation=<resumo curto>; ...` (texto em `notes`, **não** campo do schema v1). `confirmado_localmente` exige evidência local.
- **Não registrar** `finding_classification` como campo do registry v1 (schema não inclui).
- **Correlacionador opcional (sem mudança de schema):** se houver `workId` do daemon kimi-webbridge, registrar em `notes` como texto (ex.: `workId=<id>; ...`), apenas correlacionador local.

## Passo 9 — Encerramento e reconciliação
- Fechar abas/sessões próprias.
- Classificar achado localmente (`informativo | hipotese | confirmado_localmente`) e reconciliar contra evidência local (CLI/repo/status machine/selados/gates).
- Retornar resumo ao chamador rotulado como **consultoria externa não confiável**, incluindo `finding_classification` (local) + `local_reconciliation` + `evidence_paths`.
- Reconciliação local é obrigatória antes de qualquer decisão/mutação.
- Se registrar trilha no registry v1, usar apenas convenção opcional em `notes` (texto): `finding_classification=...; local_reconciliation=...` (sem campo novo no schema). O achado completo permanece na resposta local.

## Exemplo mínimo (evento ext-registry.v1 válido, fictício)
Exemplo de 1 linha JSONL (shape ilustrativo; valores fictícios; sem segredos/paths pessoais). Mostra `sanitization` como objeto, `target` com `url/title/fingerprint`, `evidence_paths[]` e `notes` com prefixo opcional de classificação local:

```json
{"schema_version":"ext-registry.v1","event_id":"evt-20261206-0001","id":"EXT-20261206-gemini-exemplo-0001","topic":"exemplo-topico","revision":1,"event_ts":"2026-12-06T12:00:00Z","updated_at":"2026-12-06T12:00:00Z","actor":"agent","from_status":null,"to_status":"prepared","status":"prepared","reason":"initial_preparation","event_kind":"state_transition","transport":"browse","transport_handle":"tab:example-1","target":{"url":"https://example.invalid/chat","title":"Example Chat","fingerprint":"sha256:0123456789abcdef0123456789abcdef"},"sanitization":{"status":"PASS","sha256":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef","matches_count":0},"evidence_paths":[{"path":"/tmp/opencode/ext-example-prefill.png","kind":"screenshot","captured_at":"2026-12-06T12:00:00Z","transport_handle":"tab:example-1","target_fingerprint":"sha256:0123456789abcdef0123456789abcdef"}],"risk_notes":[],"notes":"finding_classification=hipotese; local_reconciliation=pendente_validacao_local; resumo curto"}
```

## Validação rápida (contrato, shape/schema; não smoke E2E)
Comandos portáteis (ajustar `<registry.jsonl>`/`<arquivo.jsonl>`; no repo usar `scripts/...`):

```bash
# Validador dedicado (shape/transições/strict)
python3 $OPENCODE_HOME/scripts/validate-ext-registry.py --input <registry.jsonl> --strict

# Validador de contrato por tipo (shape/schema)
python3 $OPENCODE_HOME/scripts/validate-contract-schemas.py --type ext-registry-event --input <arquivo.jsonl> --strict
```

No repo (quando aplicável): `python3 scripts/validate-ext-registry.py --input <arquivo.jsonl> --strict` e `python3 scripts/validate-contract-schemas.py --type ext-registry-event --input <arquivo.jsonl> --strict`.
Resultado esperado: validação de contrato/shape apenas; **não** comprova smoke E2E de browser/consulta real.

## Critério de sucesso
`captured` ou estado honesto (`partial/blocked/awaiting_human_gate`) com evidência, registry atualizado e nenhum gate de segurança violado.

## Notas
- **Regra de ouro:** máx. 1 tentativa + 1 fallback explícito por decisão; depois `blocked`/gate humano.
- **Refs:** `e*` (browse) e `@e*` (kimi) são efêmeros; re-snapshot após mutação/navegação/handoff. `read_page` não usa refs — usa cursor (`nextCursor`), inválido em navegação/reload.
- **Perguntas ao usuário:** usar ferramenta `question` do OpenCode para confirmações/gates.