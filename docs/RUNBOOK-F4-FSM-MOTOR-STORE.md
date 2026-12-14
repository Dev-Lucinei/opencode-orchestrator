# Runbook F4 — Motor FSM: transition-gates + store de contadores + guardas checkable (M2/S14/S15/V2-R4/V2-R6)

Status: draft (F4, Plano de Expansão v2) · Data: 2026-12-13 · Owner: code-implementer (F4)
Refs: `workspace/PLANO-EXPANSAO-GATES-V2.md` (M2, S14, S15, V2-R4, V2-R6, V2-R8, §3 linha F4), `contracts/transition-gate-v1.json`, `contracts/fsm.v1.json`, `contracts/counter-store-v1.json`

## Propósito

Operar a **FSM mínima F4** no caminho canônico, com três artefatos novos:

- **Motor de transition-gate** (`scripts/fsm-gate-motor-f4.py`): avalia a
  `precondition_observable` do evento contra o envelope de observação, consumindo
  `contracts/transition-gate-v1.json` como fonte (13 eventos / 12 pares — M2/S15);
- **Store de contadores** (`scripts/counter-store-f4.py`): JSONL append-only
  canônico, replay com state hash e exaustão que aplica `declared_actions` (S14);
- **Guardas checkable**: execução apenas das `checkable:true`
  (G-H3, G-H4, G-H7, G-H8, G-H9, G-H10); G-H1, G-H2, G-H5, G-H6
  (`checkable:false`) são tratadas **por protocolo/registro**, nunca como gate
  executável — **[LACUNA guardas não-executáveis]**.

Exit codes (M4): **0** = pass; **2** = blocked/violação; **3** = malformado/erro.
Nunca misturar.

**[LACUNA runtime]** — o motor não é interceptação de tool-call: opera onde é
invocado no caminho canônico. Fora dele o bypass permanece possível (detectável
em M6, não impedido fisicamente). Nenhuma afirmação de determinismo total.

### Tabela evento → pré-condição publicada (V2-R4 — render de `contracts/transition-gate-v1.json`)

| # | Evento | De → Para | `precondition_observable` | exit_on_block |
|---|---|---|---|---|
| 1 | `classify` | F_IN → F_CTX | `envelope.classe_autonomia in ['A','B','C'] AND envelope.objetivo present AND gate_class_c_blocked == false` | 2 |
| 2 | `block_class_c` | F_IN → F_SYN | `envelope.classe_autonomia == 'C' AND human_gate_required == true AND approval_explicit == false` | 2 |
| 3 | `clarify` | F_IN → F_IN | `ambiguity_critical == true OR missing_required_input == true; socratic_rounds < 2` | 2 |
| 4 | `plan` | F_CTX → F_PLAN | `context_pack exists AND p0_p2_preserved == true AND blocking_lacuna == false` | 2 |
| 5 | `block_lacuna` | F_CTX → F_SYN | `blocking_lacuna == true OR evidence_critical_missing == true` | 2 |
| 6 | `route` | F_PLAN → F_ROUTE | `task_graph exists AND delegation_target_selected == true AND context_budget assigned` | 2 |
| 7 | `execute_local` | F_PLAN → F_EXEC | `execution_local_permitted == true AND gate_class_c_blocked == false AND delegation_not_required == true` | 2 |
| 8 | `dispatch` | F_ROUTE → F_EXEC | `dispatch_plan exists AND agent_selected == true AND expected_evidence declared` | 2 |
| 9 | `validate` | F_EXEC → F_VAL | `exec_result exists OR timeout == true` | 2 |
| 10 | `redelegate_r11` | F_VAL → F_ROUTE | `summary_invalid_r1_r10 == true AND redelegacao_resumo_invalido < 1 AND episode_budget_available == true` | 2 |
| 11 | `replan` | F_VAL → F_PLAN | `validation_decision.decisao == 'replanejar' AND replan_possible == true AND episode_budget_available == true` | 2 |
| 12 | `synthesize` | F_VAL → F_SYN | `validation_decision.decisao in ['aceitar','escalar','bloquear'] OR motivo_fechamento == 'fechado_por_orcamento'` | 2 |
| 13 | `accept` | F_VAL → F_SYN | `validation_decision.decisao == 'aceitar' AND evidence_sufficient == true AND human_gate_required == false` | 2 |

`synthesize` e `accept` compartilham o par F_VAL→F_SYN (2 eventos, 1 par) com
pré-condições distintas — distinção semântica coberta por testes negativos
cruzados (V2-R4).

**Semântica determinística do avaliador (publicada):** termos separados por `;`
são confluídos por AND; dentro do termo AND liga mais forte que OR; caminho de
campo resolve no raiz do input e, se ausente, dentro de `envelope`; **campo
ausente ⇒ condição falsa (fail-closed)**; `present|exists|assigned|declared`
exige valor ≠ `None/""/False/[]/{}`; `==`/`!=` exigem tipo idêntico ao literal;
`<`/`>` exigem numérico.

## Pré-req

- Repo clonado; Python 3.12+ (stdlib-only; nenhum pacote extra).
- Artefatos F4 presentes: `scripts/fsm-gate-motor-f4.py`,
  `scripts/counter-store-f4.py`, `tests/test_fsm_gate_motor_f4.py`,
  `tests/test_counter_store_f4.py`.
- Fontes F1 íntegras (não alteradas nesta fase):
  `contracts/transition-gate-v1.json`, `contracts/fsm.v1.json`,
  `contracts/counter-store-v1.json`, `scripts/validate-transition-set.py`,
  `scripts/validate-counter-store-v1.py`, `scripts/validate-fsm-guards.py`.
- Para a suíte: `/tmp/opencode/venv-pytest/bin/python -m pytest -q`
  (ambiente local; artefato de root conhecido em `test_archive_project_tasks`).
- **Proibido tocar (M5/PR #23 congelado):** `scripts/enforce-external-send-gates.py`
  e `scripts/external_send_harness.py` — diff vazio obrigatório em todo PR v2.

## Comandos

```bash
# 1. Gate de transição — pré-condição verdadeira => 0 / falsa => 2 / fora da matriz => 2
python3 scripts/fsm-gate-motor-f4.py --mode gate --input caso.json [--log reg.jsonl] [--now TS]

# 2. Guarda checkable:true => executa (0/2); checkable:false => protocolo/registro (2, sem gate)
python3 scripts/fsm-gate-motor-f4.py --mode guard --input guarda.json [--log reg.jsonl]

# 3. Publicar tabela evento -> pré-condição (V2-R4)
python3 scripts/fsm-gate-motor-f4.py --mode map

# 4. Store: registrar evento / replay com hash / exaustão
python3 scripts/counter-store-f4.py record --store s.jsonl --input evento.json
python3 scripts/counter-store-f4.py replay --store s.jsonl [--now TS] [--expected-hash SHA] [--print-state]
python3 scripts/counter-store-f4.py exhaustion --store s.jsonl

# 5. Prova de replay: o hash do motor deve casar com o validador F1 (exit 0)
H=$(python3 scripts/counter-store-f4.py replay --store s.jsonl | awk '/REPLAY_HASH/{print $2}')
python3 scripts/validate-counter-store-v1.py --store s.jsonl --expected-hash "$H"

# 6. Validadores F1 sem regressão
python3 scripts/validate-transition-set.py        # exit 0: events=13 pairs=12

# 7. Suíte completa
/tmp/opencode/venv-pytest/bin/python -m pytest -q

# 8. Diff vazio nos scripts congelados do PR #23 (M5)
git diff 4d0780c HEAD -- scripts/enforce-external-send-gates.py scripts/external_send_harness.py | wc -l
```

Formato do envelope do modo `gate`: `{"event": str, "state": str, ...campos da
pré-condição...}` (campos podem vir no raiz ou em `envelope`).
Formato do modo `guard`: `{"guard": "G-H*", ...}` — campos por guarda documentados
nos testes (`tests/test_fsm_gate_motor_f4.py`); G-H3/G-H4/G-H9/G-H10/G-H8 delegam
a semântica ao validador F1 `scripts/validate-fsm-guards.py` (reuso, sem alterá-lo);
G-H7 é nativa do motor.

## Inventário de fontes de verdade das guardas (P0-3)

> **Precedência (P0-3):** esta seção prevalece sobre qualquer menção anterior
> neste runbook que descreva G-H3, G-H4, G-H7, G-H9 ou G-H10 como
> "checkable executáveis". Inventário auditável das 10 guardas G-H*: fonte de
> verdade de cada entrada decisiva, `checkable` efetivo e o que o teste prova.

| Guarda | Fonte de verdade das entradas decisivas | `checkable` efetivo | `executed` | O que o teste prova |
|---|---|---|---|---|
| G-H1 | Registro/protocolo (SoT §4.3); nenhuma entrada executável | false (contrato: false) | false | `test_guarda_nao_checkable_eh_protocolo_nao_gate`: pedido de gate executável → exit 2, `handling=protocol_only`, sem decisão de gate |
| G-H2 | Registro/protocolo (SoT §4.3); nenhuma entrada executável | false (contrato: false) | false | idem (mesmo parametrizado: G-H1/G-H2/G-H5/G-H6) |
| G-H3 | Autorreportada no payload (`evidence_status`, `proposed_work_status`); sem fonte externa conferível ⇒ **rebaixada** | false (contrato: true) | false | `test_guardas_sem_fonte_externa_rebaixadas_protocol_only[G-H3]`: o antigo allow → exit 2 `protocol_only` + `[LACUNA fonte externa G-H3]` |
| G-H4 | Autorreportada (`conflicting_sources`, `proposed_work_status`, `silent_choice`, `conflict_owner`, `action_binary`); sem fonte externa ⇒ **rebaixada** | false (contrato: true) | false | `…[G-H4]`: allow antigo → exit 2 `protocol_only` + `[LACUNA fonte externa G-H4]` |
| G-H5 | Registro/protocolo (SoT §4.3); nenhuma entrada executável | false (contrato: false) | false | `test_guarda_nao_checkable_eh_protocolo_nao_gate` |
| G-H6 | Registro/protocolo (SoT §4.3); nenhuma entrada executável | false (contrato: false) | false | `test_guarda_nao_checkable_eh_protocolo_nao_gate` |
| G-H7 | **Nenhuma fonte de token fora do controle do chamador** (não há infra de segredos; `--token-file`, variável de ambiente do chamador e `expected_token` no payload são proibidos como fonte) ⇒ **rebaixada** | false (contrato: true) | false | `test_gh7_rebaixada_protocol_only_exit_2` (nunca allow) e `test_gh7_expected_token_nao_produz_allow_e_nao_vaza` (`expected_token` ignorado, registrado em `ignored_self_asserted_fields` e sem vazar o valor) |
| G-H8 | **Counter-store** (`--store`, caminho só CLI): `activation_count` somado dos incrementos gravados de `skill_ativacao` no `episode_id`; `same_episode` derivado da presença do episódio no store; `skill` do payload é **não-autoritativo** (o store não grava skill — [LACUNA skill não gravado no store]) | true | true | `test_gh8_*`: allow (contagem 0) / block (contagem 1) / divergência payload×store → exit 2 `store_divergence` / sem `--store` ou arquivo inexistente → exit 2 `store_unavailable` / episódio desconhecido → exit 2 `episode_unknown` / JSONL inválido → exit 3 / campo `store` no payload ignorado |
| G-H9 | Autorreportada (`summary_present`, `summary_valid`); `redelegacao_resumo_invalido` é derivável do store, mas não é decisiva sozinha ⇒ **rebaixada** | false (contrato: true) | false | `…[G-H9]`: allow antigo → exit 2 `protocol_only` + `[LACUNA fonte externa G-H9]` |
| G-H10 | Autorreportada (`classe_autonomia`, `irreversible_action`, `gate_confirmed`, `options`, `impact`, `rollback`, `evidence`); sem fonte externa ⇒ **rebaixada** | false (contrato: true) | false | `…[G-H10]`: allow antigo → exit 2 `protocol_only` + `[LACUNA fonte externa G-H10]` |

- **Guardas rebaixadas a `protocol_only`** (`checkable:false`, `executed:false`,
  exit 2): G-H3, G-H4, G-H7, G-H9, G-H10 — entrada decisiva autorreportada pelo
  chamador, sem fonte externa conferível (nenhuma derivação possível sem infra
  nova fora do escopo desta entrega). Sincronia com o contrato declarada em
  `test_guards_contrato_fsm_bate_com_o_motor` (contrato F1 inalterado).
- **Única guarda executável:** G-H8, exclusivamente derivada do counter-store.
  Fonte ausente/desconhecida/divergente ⇒ fail-closed (exit 2/3), nunca default
  permissivo e nunca valor autorreportado como substituto.
- **[LACUNA fonte externa G-H3/G-H4/G-H7/G-H9/G-H10]** — derivar exigiria
  fonte confiável nova (evidência verificável, infra de segredos, resumo
  validado externamente), fora da allowlist desta entrega; decisão do
  mantenedor para reavaliação em P1+.

## P1 — Durabilidade, erros e semântica (P1-1..P1-4, 2026-12-14)

> Seção operacional das correções P1. Prevalece sobre exemplos antigos desta
> página que ainda mostrem saída só-em-stderr (todos os erros esperados agora
> emitem **UMA linha JSON em stdout** + linha humana em stderr).

### Sequência real motor + store (caminho canônico)

```bash
# 1. registrar o evento contado (lock + append + fsync)
python3 scripts/counter-store-f4.py record --store s.jsonl --input evento.json   # 0 | 2 | 3
# 2. avaliar a transição no motor (matriz é fonte; valida estrutura na carga)
python3 scripts/fsm-gate-motor-f4.py --mode gate --input envelope.json [--log reg.jsonl]  # 0 | 2 | 3
# 3. derivar a guarda executável do store (G-H8; store é fonte, payload não)
python3 scripts/fsm-gate-motor-f4.py --mode guard --input guarda.json --store s.jsonl     # 0 | 2 | 3
# 4. replay determinístico + prova de paridade com o validador F1
H=$(python3 scripts/counter-store-f4.py replay --store s.jsonl | awk '/REPLAY_HASH/{print $2}')
python3 scripts/validate-counter-store-v1.py --store s.jsonl --expected-hash "$H"          # 0
# 5. exaustão (aplica declared_actions)
python3 scripts/counter-store-f4.py exhaustion --store s.jsonl                             # 0 | 2 | 3
```

Ordem importa: `record` antes de `gate`/`guard` — o motor lê o estado já
gravado; `record` falho (exit 2/3) **não grava nada** e a avaliação seguinte
vê o estado anterior (fail-closed, nunca estado parcial).

### Lock, fsync e cauda (P1-1)

- `record` serializa **ler–verificar–anexar** com `flock` exclusivo
  `LOCK_EX|LOCK_NB` no arquivo irmão `<store>.lock` (**artefato de runtime**,
  sempre fora do repo; ignorar em `.gitignore`/limpeza — não é dado).
- Lock não obtido (outro `record` em curso) ⇒ `reason_code=lock_indisponivel`,
  **exit 3, JSON em stdout, nada é gravado**; sem retry/timeout (contrato).
- `replay`/`exhaustion` são somente-leitura e **não lockam** (o lock é
  exclusivo de escrita); leitura durante append é tolerada porque cada linha é
  autossuficiente e o fsync garante linha completa.
- `fsync` após cada `append` (arquivo) + `fsync` do diretório na **criação**
  do store; falha de `mkdir`/`append`/`fsync` ⇒ `falha_escrita`, exit 3 JSON.
- **Decisão do mkdir (registrada):** o `record` **mantém** a criação
  silenciosa do diretório pai (`mkdir(parents=True, exist_ok=True)`) — criar um
  store novo é uso legítimo do CLI. Se a criação falhar (ex.: caminho sob
  `/proc`, permissão negada) ⇒ exit 3 JSON (`falha_escrita`), nunca traceback.
- **Cauda sem newline final** (linha parcial) é malformada: `record` não
  anexa; `replay`/`exhaustion` e o motor (G-H8) retornam exit 3 com
  `cauda corrompida: linha N`. **Nunca truncar/consertar o JSONL** — a
  recuperação é **decisão do operador** (ver Rollback).

### Semântica de duplicado e conflito

| Caso | Comportamento | Exit |
|---|---|---|
| `record` com `event_id` já gravado **idêntico** | idempotente: `duplicate: true`, sem append | 0 |
| `record` com `event_id` já gravado com **conteúdo diferente** | `conflito_idempotencia`, nada anexado | 3 |
| Matriz com **`event` duplicado** (mesmo evento a partir de estados distintos) | rejeitada como **matriz malformada** na carga (`gate` e `map`) — o motor casa por `event` e nunca resolve duplicata por ordem de leitura | 3 |
| Matriz sem campo, pré-condição não-string ou `exit_on_block != 2` | `matriz_malformada` com `issues[]` | 3 |
| Falha/timeout/crash do validador delegado (G-H8) | `delegate_failed`, `executed:false` — nunca allow, nunca `guard_block` fingido | 3 |

### Erros esperados: JSON em stdout, nunca traceback (P1-2)

Todo caminho esperado emite **UMA linha JSON** em stdout
(`decision:"error"`, `reason_code`, `exit_code`) + linha humana em stderr:

- store: `contrato_malformado`, `entrada_malformada`, `evento_malformado`,
  `violacao_s14`(2), `counter_nao_declarado`, `teto_indefinido`,
  `teto_excedido`(2), `conflito_idempotencia`, `store_inexistente`,
  `store_ilegivel`, `store_corrompido`, `falha_escrita`, `lock_indisponivel`,
  `hash_mismatch`(2), `exaustao_atingida`(2).
- motor: `entrada_malformada`, `matriz_malformada`, `precondition_malformada`,
  `contrato_malformado`, `log_write_failed` (falha de escrita do `--log` ⇒ a
  avaliação **não** é publicada como resultado de gate), `delegate_failed`,
  `store_unreadable` (existe mas ilegível, ex.: permissão), `store_malformed`
  (JSONL/cauda), `store_unavailable`/`episode_unknown`/`store_divergence`
  (fail-closed exit 2).
- Qualquer `exit 1` com traceback é **bug** ⇒ Stop (critério 1).

### Fail-closed e limites restantes

- Campo ausente/falso na pré-condição ⇒ condição falsa (blocked, exit 2);
  store sem caminho/inexistente/ilegível ⇒ nunca default permissivo.
- **Sem interceptação de tool-call:** o motor opera onde é invocado
  (**[LACUNA runtime]** — detectável em M6, não impedido fisicamente).
- **Guardas `protocol_only`:** G-H1/G-H2/G-H5/G-H6 (contrato `checkable:false`)
  e G-H3/G-H4/G-H7/G-H9/G-H10 (rebaixadas, sem fonte externa conferível) são
  registro/protocolo, nunca gate executável (**[LACUNA guardas não-executáveis]**).
- **Hash = determinismo, não integridade:** `REPLAY_HASH` prova apenas que
  motor e validador F1 reproduzem o mesmo estado dos mesmos inputs.
  **Hash-chain/cadeia de integridade do JSONL é escopo da F5**
  (**[LACUNA hash-chain até F5]**).
- **Simulação G-H3/G-H10 desatualizada:** exemplos antigos desta página com
  `guard_allow`/`guard_block` dessas guardas são de antes do rebaixamento — o
  comportamento corrente é `protocol_only` (exit 2).

## Stop (2-3 critérios)

1. **Stop imediato:** qualquer saída dos CLIs F4 diferente de `0/2/3`, ou
   `exit 0` em pré-condição falsa/fora da matriz/guarda bloqueada.
2. **Stop de escopo:** necessidade de alterar arquivo existente (validadores F1,
   contratos F1, SoT `references/`, manifesto, plano v2, harness PR #23) —
   interromper e pedir decisão do mantenedor (**[LACUNA]** + relatório).
3. **Stop de afirmação:** qualquer pedido para prometer enforcement runtime ou
   gate executável para G-H1/G-H2/G-H5/G-H6 — recusar e registrar
   **[LACUNA runtime]** / **[LACUNA guardas não-executáveis]**.

## Artefatos

| Artefato | Caminho | Papel |
|---|---|---|
| Motor FSM (gate/guard/map) | `scripts/fsm-gate-motor-f4.py` | consome matriz S15; exit 0/2/3; registro `--log` |
| Store de contadores | `scripts/counter-store-f4.py` | record/replay/exhaustion; serialização canônica S14 |
| Matriz de pré-condições (fonte) | `contracts/transition-gate-v1.json` | 13 eventos/12 pares (F1, não alterado) |
| Contrato FSM (fonte guarda) | `contracts/fsm.v1.json` | flags `checkable` (F1, não alterado) |
| Contrato store (fonte) | `contracts/counter-store-v1.json` | schema, semântica, `declared_actions` (F1, não alterado) |
| Testes do motor | `tests/test_fsm_gate_motor_f4.py` | 13 eventos + negativos cruzados + guardas + runbook |
| Testes do store | `tests/test_counter_store_f4.py` | replay hash, exaustão, exit 3 |
| Registro (runtime) | `--log` (ex.: `/tmp/opencode/f4-sim/trail.jsonl`) | avaliação append-only com ts/event/guard/exit_code |
| Este runbook | `docs/RUNBOOK-F4-FSM-MOTOR-STORE.md` | V2-R8 |

## Owner

- **Execução/operacional:** code-implementer (Classe B — executa com evidência).
- **Decisão normativa nova** (semântica de guarda, exit codes, contratos F1,
  estados): Lucinei (mantenedor) — o executor para e registra **[LACUNA]**.
- **Gates congelados PR #23:** mantenedor (M5 — diff vazio).

## Rollback

1. Reverter o commit F4 na branch: `git revert <sha>` (não força-push; merge via PR).
2. Os CLIs F4 são aditivos: nenhum gate F1/F2/F3 depende deles em modo
   bloqueante — remover `scripts/fsm-gate-motor-f4.py` e
   `scripts/counter-store-f4.py` não quebra a suíte (testes F4 são removidos no
   mesmo revert).
3. **Rollback de dados (não só código):**
   - Stores/registros em `/tmp` são descartáveis: `rm -f /tmp/opencode/f4-sim/*.jsonl`;
     em outra localização, o JSONL é fonte de dados do S14 — antes de descartar,
     exportar uma cópia (`cp s.jsonl /tmp/opencode/backup-$(date +%s).jsonl`).
   - **Nunca editar/reescrever linha** (append-only): para "desfazer" um evento,
     descartar o arquivo e regravar as linhas canônicas restantes (o replay
     reproduz o hash a partir das linhas).
   - Locks `<store>.lock` são **artefatos de runtime**: removíveis à mão
     (`rm -f s.jsonl.lock`) fora de um `record` em execução; não são dados.
   - Cauda corrompida (linha sem newline): **não truncar** — copiar o arquivo
     para forense, decidir o corte manualmente e regravar; a decisão é do
     operador, nunca do CLI.
4. Se apenas um store estiver inconsistente: não editar linha (append-only);
   descartar o arquivo e regravar os eventos (o replay reproduz o hash a partir
   das linhas canônicas).

## Simulação

Executada em 2026-12-13 na branch `feat/remoto-plano-v2-f4` (base `4d0780c`):

```text
$ python3 scripts/fsm-gate-motor-f4.py --mode gate --input ok.json --log trail.jsonl --now 2026-12-13T12:00:00+00:00
{"decision": "allowed", "event": "classify", "exit_code": 0, "exit_on_block": 2, "from": "F_IN", "precondition": "envelope.classe_autonomia in ['A','B','C'] AND envelope.objetivo present AND gate_class_c_blocked == false", "precondition_result": true, "reason_code": "precondition_true", "state": "F_IN", "to": "F_CTX"}
OK fsm-gate-motor gate precondition_true
exit=0

$ python3 scripts/fsm-gate-motor-f4.py --mode gate --input bad.json   # accept com decisao=escalar
{"decision": "blocked", "event": "accept", "exit_code": 2, "exit_on_block": 2, "from": "F_VAL", "precondition": "validation_decision.decisao == 'aceitar' AND evidence_sufficient == true AND human_gate_required == false", "precondition_result": false, "reason_code": "precondition_false", "state": "F_VAL", "to": null}
BLOCKED fsm-gate-motor gate precondition_false
exit=2

$ python3 scripts/fsm-gate-motor-f4.py --mode gate --input outside.json   # {"event":"fly_to_moon","state":"F_IN"}
{"decision": "blocked", "event": "fly_to_moon", "exit_code": 2, "reason_code": "outside_matrix", "state": "F_IN"}
BLOCKED fsm-gate-motor gate outside_matrix
exit=2

$ python3 scripts/fsm-gate-motor-f4.py --mode gate --input mal.json    # JSON inválido
{"decision": "error", "error": "falha ao ler envelope: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)", "exit_code": 3, "reason_code": "entrada_malformada", "tool": "fsm-gate-motor"}
ERROR fsm-gate-motor gate entrada_malformada   # (stderr; linha humana)
exit=3

$ echo '{"guard":"G-H3","evidence_status":"current","proposed_work_status":"done"}' | python3 scripts/fsm-gate-motor-f4.py --mode guard --input -
{"checkable": true, "decision": "allow", "executed": true, "exit_code": 0, "findings": [], "guard": "G-H3", "handling": "executable_gate", "reason_code": "guard_allow", "sot_ref": "§4.3", "via": "validate-fsm-guards.py"}
OK fsm-gate-motor guard guard_allow
exit=0

$ echo '{"guard":"G-H10","classe_autonomia":"C","irreversible_action":true,"gate_confirmed":false}' | python3 scripts/fsm-gate-motor-f4.py --mode guard --input -
{"checkable": true, "decision": "block_pending_gate", "executed": true, "exit_code": 2, "findings": [{"code": "G-H10-BLOCK", "message": "Classe C com ação irreversível requer parada/gate: faltam options, impact, rollback, evidence, gate_confirmed", "severity": "ERROR"}], "guard": "G-H10", "handling": "executable_gate", "reason_code": "guard_block", "sot_ref": "§4.3", "via": "validate-fsm-guards.py"}
BLOCKED fsm-gate-motor guard guard_block
exit=2

$ echo '{"guard":"G-H1","nota":"decisao registrada"}' | python3 scripts/fsm-gate-motor-f4.py --mode guard --input -
{"checkable": false, "decision": "protocol_only_not_executable", "executed": false, "exit_code": 2, "guard": "G-H1", "handling": "protocol_only", "reason_code": "guard_not_checkable_protocol_only", "registro": "G-H1 e demais checkable:false (G-H1, G-H2, G-H5, G-H6) são tratados por protocolo/registro, nunca como gate executável [LACUNA guardas não-executáveis]", "sot_ref": "§4.3"}
BLOCKED fsm-gate-motor guard protocol_only
exit=2

$ python3 scripts/fsm-gate-motor-f4.py --mode map | head -c 400
[{"event": "classify", "exit_on_block": 2, "from": "F_IN", "precondition_observable": "envelope.classe_autonomia in ['A','B','C'] AND envelope.objetivo present AND gate_class_c_blocked == false", "to": "F_CTX"}, {"event": "block_class_c", ... (13 eventos)
exit=0

$ python3 scripts/counter-store-f4.py record --store store.jsonl --input ev1.json
{"appended": true, "counter_name": "redelegacao_resumo_invalido", "episode_id": "ep-f4", "exit_code": 0, "op": "increment", "outcome": "success", "store": "/tmp/opencode/f4-sim/store.jsonl"}
OK counter-store-f4 record
exit=0

$ python3 scripts/counter-store-f4.py record --store store.jsonl --input ev3.json   # exit_code=3 + outcome=success
VIOLATION: exit 3 exige outcome=error (S14: nunca conta como sucesso)
exit=2

$ python3 scripts/counter-store-f4.py replay --store store.jsonl
REPLAY_HASH d4c6c9648f51202082802fa3560e18cd571828d1b3a68e4b0aa60129054c4511
OK counter-store-f4 replay events=2 keys=2
exit=0

$ python3 scripts/validate-counter-store-v1.py --store store.jsonl --expected-hash d4c6c9648f51202082802fa3560e18cd571828d1b3a68e4b0aa60129054c4511
REPLAY_HASH d4c6c9648f51202082802fa3560e18cd571828d1b3a68e4b0aa60129054c4511
OK counter-store-v1 events=2 keys=2
exit=0

$ python3 scripts/counter-store-f4.py replay --store store.jsonl --print-state
{"now":null,"schema_version":"counter-store.v1","state":[{"count":1,"counter_name":"redelegacao_resumo_invalido",...,"errors":0,...},{"count":0,"counter_name":"retry_flaky_ambiente",...,"errors":1,"last_event_id":"ev-002",...}]}
REPLAY_HASH d4c6c9648f51202082802fa3560e18cd571828d1b3a68e4b0aa60129054c4511
OK counter-store-f4 replay events=2 keys=2
exit=0
# ↑ exit 3 (ev-002) NÃO incrementou count (0) e NÃO resetou o count de ev-001 (1); errors=1

$ python3 scripts/counter-store-f4.py exhaustion --store store.jsonl
EXHAUSTED counter=redelegacao_resumo_invalido episode=ep-f4 scope=f4 dispatch= count=1 max=1 action=escalate_user_with_contract_evidence
BLOCKED counter-store-f4 exhausted=1
exit=2

$ python3 scripts/validate-transition-set.py
WARNING: SoT md não menciona nomes de evento synthesize/accept explicitamente (pares OK).
OK transition-set events=13 pairs=12
exit=0

$ /tmp/opencode/venv-pytest/bin/python -m pytest -q
1 failed, 615 passed, 6 skipped   # baseline 4d0780c (única falha: artefato de root pré-existente)
```

Artefatos gerados pela simulação: `trail.jsonl` (1 evento append-only),
`store.jsonl` (2 eventos canônicos) e envelopes `*.json`, em `/tmp/opencode/f4-sim/`.
