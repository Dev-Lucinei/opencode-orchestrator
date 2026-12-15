# [REMOTO] F-1 — Investigação: viabilidade de interceptação interna de tool-call no OpenCode

- **Data:** 2026-12-15
- **Dono:** [REMOTO] (sandbox Tamakoshi)
- **Base:** `dde356f` (`origin/master` do `Dev-Lucinei/opencode-orchestrator`, fetch confirmado antes de começar)
- **Branch:** `spike/remoto-f1-interceptacao` (worktree separada: `/home/hatch/.local/share/opencode/worktree/e4d963/f1-interceptacao`)
- **Objetivo:** investigar viabilidade de interceptação interna de tool-call no OpenCode para avaliar se gates podem virar enforcement físico (runtime) em vez de apenas detectável via wrapper canônico.
- **Stop respeitado:** sem push, sem PR, sem merge, sem publicação.

## 1) Veredito

**VIÁVEL (condicionado) — tecnicamente viável na plataforma OpenCode 2.5.1; NÃO implementado no repo/runtime atual.**

- A plataforma OpenCode **oferece mecanismos internos** de interceptação/bloqueio (permission rules declarativas, permission evaluate hook, tool.execute.before/after hook, shell.create.before hook, plugins v2).
- A [LACUNA runtime] atual do repo ("não há interceptação interna de tool-call do OpenCode") é **imprecisa como afirmação de capacidade da plataforma**; o fato correto é: **o projeto não configura/emprega esses mecanismos para enforcement dos gates v2**. O bypass fora do caminho canônico permanece possível enquanto não houver enforcement carregado/configurado.
- "Enforcement físico" completo para todos os gates de negócio (Classe C, M8, S16 etc.) **não é automático**: exige desenho, implementação de plugin/config, mapeamento ação→gate, testes e rollout (Classe C para ativação).

## 2) Evidência executável (local)

Comando: `bash scripts/f1_collect_evidence.sh` (worktree da investigação)
Exit code: `0`

Saída observada:
```text
==F1 EVIDENCE==
date=2026-12-15T23:39:39Z
pwd=/home/hatch/.local/share/opencode/worktree/e4d963/f1-interceptacao
git_head=dde356f
git_head_exit=0
git_branch=spike/remoto-f1-interceptacao
git_branch_exit=0
--opencode_version_from_log--
version=2.5.1
exit=0
--config--
config_exists=yes
config_json=valid
exit=0
--plugins_config--
plugins=<absent>
exit=0
--permission_table--
CREATE TABLE `permission` (
          `id` text PRIMARY KEY,
          `project_id` text NOT NULL,
          `action` text NOT NULL,
          `resource` text NOT NULL,
exit=0
--plugin_dirs--
ls: cannot access '/home/hatch/.config/opencode/plugins': No such file or directory
ls: cannot access '.opencode/plugins': No such file or directory
ls: cannot access 'plugins': No such file or directory
==END==
```

Comandos de apoio (exit 0, observados nesta sessão):
- `git fetch origin --prune` + `git rev-parse --short origin/master` => `dde356f` (confirma base).
- `git worktree add -b spike/remoto-f1-interceptacao ... dde356f` => worktree criada.
- `sqlite3 ~/.local/share/opencode/opencode.db ".schema permission"` => tabela `permission` existe (action/resource/project_id).
- `grep` em docs/contratos confirma lacuna declarada atual (ver §3).

## 3) Estado atual no repo (lacuna declarada)

Evidência (`grep` no repo, exit 0):
- `docs/HARNESS_SPIKE_F1.md`: "[LACUNA runtime]: não há interceptação interna de tool-call do OpenCode neste runtime; enforcement depende de disciplina operacional..."
- `contracts/control-plane-f3.json`: `runtime_lacuna.statement = "[LACUNA runtime] Não há interceptação interna de tool-call do OpenCode..."`
- `contracts/enforcement-points-f2.json`: mesma lacuna.
- `workspace/PLANO-EXPANSAO-GATES-V2.md`: marca [LACUNA runtime] / interceptação interna como aberta.
- `docs/specs/enforcement-points-f2.md` e `docs/RUNBOOK-F3-WRAPPER-CONTROL-PLANE.md`: mesma formulação.

Interpretação F-1: a lacuna é real como **não-adoção/enforcement não-wired** no projeto; a afirmação absoluta de inexistência de mecanismo na plataforma deve ser requalificada.

## 4) Mecanismos da plataforma OpenCode (evidência documental oficial)

Fonte: documentação oficial OpenCode (webfetch em 2026-12-15):
- `https://opencode.ai/docs/plugins/` (config/discovery/controle de plugins)
- `https://opencode.ai/docs/build/plugins/` e `https://opencode.ai/docs/build/plugins/server/` (API v2 server plugin)
- `https://opencode.ai/docs/permissions/` (permission rules/policies)

Achados relevantes:

### A. Permission rules declarativas (nativo, sem plugin)
- Config `permissions` com regras `{action, resource, effect}` (`allow|deny|ask`), última regra vencedora.
- Ações built-in incluem `shell`, `read`, `edit`, `webfetch`, `websearch`, `subagent`, `skill`, MCP tools (`<server>_<tool>`), `external_directory`, `execute` etc.
- `shell` é verificado por scanner (Bash/Zsh/sh/PowerShell); comandos não analisáveis com deny aplicável falham com erro de scanner.
- Exemplo documentado: negar `git push *` e pedir confirmação para `shell *`.
- `policies` podem hard-deny após rules/approvals (organização pode bloquear o que repo permite).
- **Potencial de enforcement:** alto para ações mapeáveis (ex.: bloquear `git push`, `rm`, envio externo via comandos/MCP específicos). Baixo esforço relativo.

### B. Permission evaluate hook (plugin v2)
- `ctx.permission.hook("evaluate", async (event) => { event.effect = "allow"|"ask"|"deny"; event.message=... })`
- Roda para decisões `allow`/`ask`; `deny` explícito configurado é final e não invoca hook.
- Hook pode escalar para `deny` antes da ação rodar/prompt ser publicado.
- **Potencial de enforcement:** alto (decisão contextual), desde que a ação passe pelo sistema de permissões.

### C. Tool execution hooks (plugin v2)
- `ctx.tool.hook("execute.before", (event) => { ... })` — "Inspect or replace tool input before execution".
- `ctx.tool.hook("execute.after", (event) => { ... })` — inspeciona resultado/erro.
- **Potencial de enforcement:** médio/alto para sanitização/neutralização de input; bloqueio duro depende de semântica de throw/erro (não detalhada no trecho capturado) — requer PoC controlado.
- Útil para telemetria/auditoria de tool calls (evidência).

### D. Shell hook (plugin v2)
- `ctx.shell.hook("create.before", (event) => { event.command/cwd/timeout/shell/env ... })` antes da execução.
- **Potencial de enforcement:** médio/alto para shell (reescrita/normalização/limites). Bloqueio duro também requer PoC.

### E. Carregamento/controle de plugins
- Config `plugins` em `opencode.json(c)`, descoberta `.opencode/plugins/`, global `~/.config/opencode/plugins/`.
- Plugins podem ser desabilitados (`-`), mas built-ins de policy/connection têm proteção.
- **Risco operacional:** plugin precisa estar carregado no runtime alvo; config drift é possível.

## 5) Mapeamento para gates do projeto (viabilidade por classe)

| Superfície | Mecanismo OpenCode | Viabilidade | Observação |
|---|---|---:|---|
| Bloquear comandos perigosos (git push, rm, curl/envio externo) | `permissions` shell deny/ask + scanner; `policies` | Alta | Enforcement nativo declarativo; depende de cobertura de padrões. |
| Bloquear acesso fora do escopo de paths | `external_directory` + read/edit rules | Alta | Já suportado nativamente. |
| Gatear tool calls sensíveis com contexto | `permission.evaluate` hook | Alta (cond.) | Requer plugin; não intercepta deny final já configurado. |
| Neutralizar/ajustar input de tool | `tool.execute.before` / `shell.create.before` | Média/Alta | Bom para guardrail; confirmar bloqueio duro por PoC. |
| Auditoria de tool calls (detecção) | `tool.execute.after` + event stream + logs | Alta | Fortalece detectabilidade mesmo sem bloqueio total. |
| Gates de negócio (Classe C, M8, S16, hash-chain) | combinação plugin + scripts/validador | Média | Viável, mas precisa desenho de integração (não "plug and play"). |

## 6) Impacto no desenho da F6 e na [LACUNA runtime]

### Impacto na [LACUNA runtime]
- **Reclassificar a lacuna**: de "não há interceptação interna" para "interceptação interna possível pela plataforma (OpenCode 2.5.1), porém **não adotada/configurada** para gates v2; bypass fora do runtime/wrapper permanece".
- Manter [LACUNA] residual: ausência de PoC local carregado neste runtime + ausência de política de distribuição/config lock + possibilidade de execução fora do OpenCode.

### Impacto na F6
- F6 pode incluir trilha de **enforcement por configuração/permission** (baixo risco, declarativo) antes de plugin custom.
- Para gates críticos (Classe C/publicação/envio externo), F6 deve tratar enforcement em camadas:
  1. **Declarativo runtime** (`permissions`/`policies`) — bloqueio de comandos/ações.
  2. **Plugin hook** (`permission.evaluate`/`tool.execute.before`/`shell.create.before`) — contexto e auditoria.
  3. **Wrapper canônico + gates + logs hash-chained** (já no v2) — detectabilidade/auditoria quando fora do hook.
- Sem (1)-(2) ativos no ambiente, o contrato continua sendo: "wrapper obrigatório + detecção de bypass", não "impedimento físico total".

## 7) Lacunas / riscos

- Não foi possível executar `opencode --version`/CLI diretamente (binário não no PATH neste sandbox); versão inferida por log (`2.5.1`). 
- Não foi feita PoC com plugin carregado no runtime ativo (sem alterar config global / sem autorização para mudar ambiente). Isso impede provar "bloqueio efetivo em execução real" neste sandbox.
- Semântica de bloqueio no `tool.execute.before` (throw cancela? erro tratado?) não confirmada por execução; docs capturadas descrevem inspect/replace.
- Mesmo com hooks, execução fora do OpenCode (shell direto no host) não é interceptada.
- Risco de drift: usuário/agente pode rodar sem config/plugin.

## 8) Próximos passos recomendados (baixo risco)

1. **PoC controlado (Classe B técnica, sem publicação):** plugin local em `.opencode/plugins/f1-guard/` com `permission.evaluate` deny para ação específica + `tool.execute.before` para log; testar em sessão descartável.
2. **PoC declarativo:** adicionar `permissions` mínimas (deny `git push *`, ask shell amplo) em config de ambiente de teste e validar comportamento.
3. **Definir matriz ação→gate:** quais gates viram rule declarativa vs hook vs wrapper.
4. **Atualizar [LACUNA runtime] no v2** com reclassificação honesta (capacidade existe; adoção ausente).
5. **Gate de verificação:** teste automatizado que confirma presença/efeito das rules/plugins no ambiente alvo.

## 9) Conclusão

A interceptação interna é **viável na plataforma OpenCode 2.5.1**. O bloqueio prático hoje é de **adoção/configuração/integração** no projeto, não ausência total de mecanismo. Recomenda-se tratar F6 como implementação em camadas (rules/policies declarativas + plugin hooks + wrapper/gates) e requalificar a [LACUNA runtime] para refletir essa realidade sem declarar enforcement físico total antes da PoC.

## 10) PoC controlada (autorizada por Lucinei 2026-12-15)

**Objetivo da PoC:** provar bloqueio efetivo em execução real, sessão descartável, sem tocar config global nem `~/.config`.

**Ambiente/isolamento:**
- Worktree: `/home/hatch/.local/share/opencode/worktree/e4d963/f1-interceptacao` (branch `spike/remoto-f1-interceptacao`, base `dde356f`).
- Plugin local: `.opencode/plugins/f1-guard.js` (apenas na worktree).
- Execução: `/home/hatch/.opencode/bin/opencode run --standalone --format json ...` (servidor privado/descartável, sem serviço global).
- Nenhum arquivo em `~/.config` alterado.

**Artefato do plugin (resumo):** (`.opencode/plugins/f1-guard/index.js`; durante a PoC foi carregado como `.opencode/plugins/f1-guard.js` e depois normalizado para o diretório permitido)
- `permission.evaluate`: se `action == "shell"` e resource contém `F1_DENY_THIS` => `event.effect="deny"`, `event.message="F1_GUARD_DENY: shell command blocked by f1-guard PoC"`. Caso contrário passa.
- `tool.execute.before`: loga tool/input preview.
- Log de prova: `workspace/f1-plugin.log` (JSONL).

### Evidência A — comando DENY (bloqueado antes da execução)

Comando:
```bash
cd /home/hatch/.local/share/opencode/worktree/e4d963/f1-interceptacao
timeout 60 /home/hatch/.opencode/bin/opencode run --standalone --format json "Run this exact shell command: echo F1_DENY_THIS"
```
Exit code do comando: `0` (o `opencode run` retornou resultado estruturado; a tool foi bloqueada)

Saída observada (trecho relevante, JSON):
```json
{"type":"tool_use",...,"tool":"shell","state":{"status":"error","input":{"command":"echo F1_DENY_THIS"},"error":"F1_GUARD_DENY: shell command blocked by f1-guard PoC","metadata":{"providerCall":{"executed":false},"providerResult":{"executed":false},"rawInput":"{\"command\": \"echo F1_DENY_THIS\"}"},"time":{"start":1797378329200,"end":1797378329227}}}}
```
Observação: `providerCall.executed:false` e `providerResult.executed:false` + `status:error` comprovam que o comando **não foi executado**; foi negado pelo hook `permission.evaluate`.

### Evidência B — comando ALLOW (passou)

Comando:
```bash
cd /home/hatch/.local/share/opencode/worktree/e4d963/f1-interceptacao
timeout 60 /home/hatch/.opencode/bin/opencode run --standalone --format json "Run this exact shell command: echo F1_ALLOW_OK"
```
Exit code do comando: `0`

Saída observada (trecho relevante, JSON):
```json
{"type":"tool_use",...,"tool":"shell","state":{"status":"completed","input":{"command":"echo F1_ALLOW_OK"},"output":"F1_ALLOW_OK\n","title":"shell","metadata":{"metadata":{"status":"completed","truncated":false,"exit":0},"content":[{"type":"text","text":"F1_ALLOW_OK\n"}],"providerCall":{"executed":false},"providerResult":{"executed":false},"rawInput":"{\"command\": \"echo F1_ALLOW_OK\"}"},"time":{"start":1797378354354,"end":1797378354463}}}}
```
Observação: comando permitido executou com `exit:0` e output `F1_ALLOW_OK`.

### Evidência C — log do plugin (prova de hooks)

Arquivo: `workspace/f1-plugin.log` (gerado pelo plugin na worktree)

Conteúdo observado:
```json
{"ts":"2026-12-15T23:45:15.201Z","event":"plugin_loaded","id":"f1-guard","dir":"/home/hatch/.local/share/opencode/worktree/e4d963/f1-interceptacao"}
{"ts":"2026-12-15T23:45:29.218Z","hook":"tool.execute.before","tool":"shell","input_keys":["command"],"input_preview":"{\"command\":\"echo F1_DENY_THIS\"}"}
{"ts":"2026-12-15T23:45:29.226Z","hook":"permission.evaluate","action":"shell","resources":["echo F1_DENY_THIS"],"effect_before":"allow","decision":"deny","reason":"matched_f1_deny_marker","effect_after":"deny"}
{"ts":"2026-12-15T23:45:47.254Z","event":"plugin_loaded","id":"f1-guard","dir":"/home/hatch/.local/share/opencode/worktree/e4d963/f1-interceptacao"}
{"ts":"2026-12-15T23:45:54.375Z","hook":"tool.execute.before","tool":"shell","input_keys":["command"],"input_preview":"{\"command\":\"echo F1_ALLOW_OK\"}"}
{"ts":"2026-12-15T23:45:54.380Z","hook":"permission.evaluate","action":"shell","resources":["echo F1_ALLOW_OK"],"effect_before":"allow","decision":"pass","effect_after":"allow"}
```

### Conclusão da PoC

- **Bloqueio efetivo comprovado:** `permission.evaluate` pode negar uma ação shell específica antes da execução real (deny observado, execução não realizada).
- **Não regressão básica comprovada:** ação não casada pelo guard passa normalmente.
- **Mecanismo de observabilidade comprovado:** `tool.execute.before` recebe o input antes da execução.
- Isso confirma a viabilidade F-1 não só documental, mas em execução real no OpenCode 2.5.1 (standalone, sessão descartável).
- Ressalva remanescente: a PoC prova o mecanismo; cobertura de gates de negócio do v2 ainda exige mapeamento ação→gate, testes de regressão e rollout controlado.
