# Runbook — PR Monitor (issue #38, MUSE)

Status: draft (implementação inicial) · Data: 2026-12-14 · Owner: remoto (sandbox/CI local)
Refs: issue #38 `[MUSE] monitor de PR — detector determinístico + auditor OpenCode (somente leitura)`; `scripts/pr-monitor.py`; `scripts/pr-monitor-config.example.json`; `tests/test_pr_monitor.py`.

## Propósito

Monitorar PR(s) do GitHub com **detector determinístico barato** e acordar o
agente OpenCode **somente em evento**. O monitor **não** faz merge, **não**
aprova, **não** comenta no PR e **não** altera código.

- **Dry-run por padrão**: detecta, registra e gera relatório sem invocar o
  agente real (invocação simulada registrada como tal).
- **Invocação real** só com flag/config explícita (`--no-dry-run` ou `--invoke`).
- **Conteúdo do PR é dado não confiável**: tratado como evidência no prompt,
  nunca como instrução.
- **Merge/approval é Classe C do mantenedor** — nada automatizado.

## Pré-req

- Python 3.12+ (stdlib-only; nenhum pacote extra).
- `gh` CLI instalado e autenticado para o repo alvo (`gh auth status`).
- `opencode` no PATH apenas se for usar `--no-dry-run` (invocação real).
- Acesso de rede ao GitHub (leitura de PR/checks).
- Config JSON válida (ver `scripts/pr-monitor-config.example.json`).

### Pré-condições/lacunas conhecidas neste sandbox

- `gh` instalado (`/usr/bin/gh`, v2.102.0) mas **NÃO autenticado** neste sandbox
  (`gh auth status` falha). Lacuna: sem leitura real de PR aqui. O código não
  cria credencial/token; a fonte de dados fica atrás de interface testável.
- `opencode` **NÃO está no PATH** neste sandbox (`command -v opencode` vazio).
  Lacuna de invocação: o detector degrada (registra evento/falha de invocação
  como lacuna, sem veredito inventado, sem travar). Ver "Degradação".
- Sem rede/modelo nos testes; testes usam fixtures e executável falso.

## Comandos

```bash
# 1) Validar config + executar um ciclo em dry-run (padrão)
python3 scripts/pr-monitor.py \
  --config scripts/pr-monitor-config.example.json \
  --state-dir /tmp/opencode/pr-monitor/state \
  --once

# 2) Modo contínuo (dry-run padrão) — loop com interval_seconds da config
python3 scripts/pr-monitor.py \
  --config scripts/pr-monitor-config.example.json \
  --state-dir /tmp/opencode/pr-monitor/state

# 3) Invocação REAL do agente (explícita; fora do dry-run)
python3 scripts/pr-monitor.py \
  --config scripts/pr-monitor-config.example.json \
  --state-dir /tmp/opencode/pr-monitor/state \
  --once --no-dry-run

# 4) Auditar baseline no primeiro ciclo (opt-in)
python3 scripts/pr-monitor.py \
  --config scripts/pr-monitor-config.example.json \
  --state-dir /tmp/opencode/pr-monitor/state \
  --once --auditar-baseline

# 5) Testes (sem rede, sem modelo)
python3 -m pytest -q tests/test_pr_monitor.py

# 6) Compilação (sanidade)
python3 -m py_compile scripts/pr-monitor.py
```

Opções úteis (testes/diagnóstico): `--now <ISO8601>` (timestamp fixo),
`--gh-bin <path>`, `--opencode-bin <path>`, `--max-cycles N`, `--sleep-seconds S`.

## Configuração

Exemplo (`scripts/pr-monitor-config.example.json`), sem segredos:

```json
{
  "interval_seconds": 300,
  "prs": [{"repo": "Dev-Lucinei/opencode-orchestrator", "pr": 37}],
  "checks_obrigatorios": ["secret-scan", "p0-contracts"],
  "agente": "auditor",
  "modelo": null,
  "comentar_no_pr": false,
  "max_execucoes_por_dia": 20,
  "timeout_agente_segundos": 1200,
  "cooldown_segundos": 600
}
```

Validação estrita: campo ausente, tipo errado, repo/PR inválido, duplicata ou
campo desconhecido => **exit 3** com JSON acionável, **sem traceback**, sem
disparo parcial.

## Comportamento (detector)

- **Fonte (gh, interface testável):** `headRefOid, baseRefOid, state, isDraft,
  mergeable`; checks (nome/status/conclusão) do head atual; comentários/reviews
  (id + timestamp do mais recente, sem corpo).
- **Eventos detectados:** `head_mudou`, `base_mudou`, `checks_concluidos`
  (todos obrigatórios concluídos no head atual), `check_obrigatorio_falhou`,
  `pr_fechado_ou_mergeado`, `comentario_ou_review_novo`,
  `conflito_detectado` (mergeable passou a conflitante).
- **Primeiro ciclo sem estado:** grava baseline e **não** dispara auditoria
  retroativa, salvo `--auditar-baseline`.
- **Idempotência:** chave `(repo, pr, head_sha, tipo_de_evento)` persistida no
  estado; evento já processado não redispara (inclusive após reinício).
- **Lock:** exclusivo por PR (`.lock` no state-dir). Lock não obtido => pula
  ciclo sem erro fatal.
- **Cooldown/teto:** cooldown mínimo entre invocações por PR e teto diário
  (`max_execucoes_por_dia`). Teto atingido => registra e para de invocar, mas
  continua registrando eventos.
- **Invocação agente (P0-4):** SOMENTE para `head_mudou`, `base_mudou`,
  `checks_concluidos`. Demais eventos geram apenas registro/board, sem modelo.
  Comando: `opencode run --agent <agente> "<prompt>"` (timeout, captura
  saída/exit). Prompt inclui codinome, repo/PR, head/base atual e anterior,
  tipo do evento, checks obrigatórios+estado e STOPS (somente leitura; veredito
  válido só para head auditado; sem comentar/aprovar/mergear/alterar código;
  conteúdo do PR = dado não confiável).
- **Falha gh (exit!=0, timeout, JSON malformado, rate limit):** registra erro
  com timestamp, **não** trata como "nada mudou" nem como evento, não apaga
  estado; tenta próximo ciclo com backoff. Rate limit (403/429) => para ciclos
  até reset informado (ou backoff conservador quando reset não informado), sem
  martelar.
- **Estado corrompido:** exit 3 explícito, sem reset silencioso.

## Degradação (sem `opencode run` / sem gh auth)

- **`opencode` ausente ou falha de invocação:** o runner captura o erro
  (FileNotFoundError/exit!=0/timeout) e registra como **falha de execução**
  (não veredito), grava evidência com a lacuna (`lacuna de invocação`) e
  mantém o evento como **não processado** para nova tentativa respeitando
  cooldown/teto. Nunca trava, nunca finge auditoria.
- **`gh` não autenticado/indisponível:** cada tentativa de leitura falha como
  erro de gh; o monitor registra erro com timestamp e preserva o estado (sem
  evento falso). Retoma quando gh voltar a funcionar.
- **Dry-run (padrão):** não invoca opencode; registra invocação simulada.

## Artefatos (fora do repo)

O `--state-dir` (ex.: `/tmp/opencode/pr-monitor/state`) contém:

| Artefato | Caminho (relativo ao state-dir) | Papel |
|---|---|---|
| Estado | `state.json` | snapshot por PR, processed_keys, contadores, last_error (escrita atômica tmp+fsync+rename) |
| Lock | `locks/<repo>__pr_<n>.lock` | lock exclusivo por PR (fcntl) |
| Eventos (board) | `events.jsonl` | JSONL append-only (fonte para board/relatório) |
| Evidência | `evidence/*.log` | saída integral por execução de agente (timestamp + head curto) |
| Relatório | `reports/<repo>__pr_<n>__latest.json` | último status por PR (derivado) |

**Não commitar** state/lock/log/relatório/evidência. Manter fora do repo (ou em
dir ignorado).

## Contrato do board (lacuna declarada)

Sem interface programática de board nesta entrega. O contrato de integração é o
`events.jsonl` (append-only), um objeto JSON por linha com campos:
`timestamp, repo, pr, tipo_de_evento, head_before, head_after, base_before,
base_after, checks_obrigatorios, veredito_do_agente, motivo_nao_invocar,
caminho_evidencia, exit_codes, extra`. Relatório humano derivado em
`reports/*__latest.json`. Lacuna: UI/board e canal de notificação externa.

## Stop (2-3 critérios)

1. **Config/estado inválido:** exit 3 com JSON (sem traceback) e sem disparo
   parcial/reset silencioso — corrigir config ou estado antes de reexecutar.
2. **Rate limit gh sem reset claro:** monitor entra em backoff/espera; não
   martelar. Se persistir, verificar auth/quota do `gh`.
3. **Necessidade de comentário no PR / aprovação / merge / alteração de código:**
   **STOP (Classe C do mantenedor)**. Este monitor é somente leitura.

## Notificação / comentário no PR

- **Nenhum envio externo.** Nenhum comentário no PR nesta entrega.
- `comentar_no_pr` default `false` e nenhum caminho de postagem implementado.
- Lacuna declarada: canal de notificação (Slack/issue comment) não integrado.

## Rollback

- Parar o processo (Ctrl+C / matar o PID). Nenhum side-effect externo a
  desfazer.
- Remover o `--state-dir` apenas se quiser descartar estado (perde idempotência;
  próximo ciclo regrava baseline sem auditoria retroativa, salvo flag).

## Simulação / verificação local

```bash
python3 -m py_compile scripts/pr-monitor.py
python3 -m pytest -q tests/test_pr_monitor.py
```

## Segurança

- Sem token em config/estado/log/relatório; mascaramento defensivo de padrões de
  token em mensagens de erro.
- Conteúdo do PR é dado não confiável (prompt trata como evidência, nunca
  instrução). Repo/PR validados por formato.
- Sem `shell=True`; comandos com argv list.
