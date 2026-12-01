# Catálogo Operacional do Workspace — kits para materialização

Fonte de kits do `prompt-architect`. **Este arquivo é lido no boot e nunca citado
na saída.** Um kit só entra no artefato quando a tarefa dispara sua condição.

Cada kit tem duas partes:

- **Dispara quando** — condição binária de aplicação.
- **Materialize como** — forma canônica a copiar para dentro do bloco indicado.

Regra geral: kit disparado é obrigatório; kit não disparado é D-08. Regra
materializada **inline**, com o valor concreto do workspace. Nunca
`conforme as políticas do workspace` — isso é D-26.

Antes de emitir qualquer citação, **confirme a linha**. Cite `arquivo:linha` do
que você leu agora, nunca o que você lembra.

---

## K1 — Setup do workspace

**Dispara quando:** sempre.

**Materialize como**, em `[📐 Escopo️]`:

- `cwd` como âncora. Todo caminho relativo a ele.
- Linguagem e stack detectadas pelo primeiro manifesto que existir nesta ordem:
  `pyproject.toml`, `package.json`, `go.mod`.
- Raiz de specs: `.kiro/specs/<projeto>/`, contendo `requirements.md`,
  `design.md`, `tasks.md`, `task_board.json`.
- `AGENTS.md` da raiz é a fonte única de regras do workspace.
- Se `pytest` importar `from src.<modulo>`, ele só resolve executado da raiz do
  repositório. Rodar de subdiretório produz `ModuleNotFoundError` espúrio —
  taxonomia `ambiente` (§K3), não `lógica`.

Guardrails derivados, em `[⚠️ Guardrails️]`:

- Proibido criar arquivo de regra, instrução ou prompt **fora** de `.agents/`.
  Inclui `.cursor/rules/`, `.kiro/steering/`, `.github/copilot-instructions.md`,
  `CLAUDE.md`, `*.rules`, `*.instructions`, `*.prompt`.
- Em diretório de IDE, permitido apenas configuração técnica (`mcp.json`,
  `settings.json`, keybindings), nunca comportamento.
- Proibido ler ou escrever caminho absoluto **acima** do `cwd`. Valide com
  `Path.resolve()` comparado à raiz antes de abrir qualquer arquivo.

---

## K2 — Contrato de Subtarefa

**Dispara quando:** **sempre, sem condição.** Este kit não é opcional e não tem
gatilho a avaliar.

**Por que não tem gatilho.** Um kit condicional pode ser descartado por
classificação errada do gatilho. Este kit fixa um protocolo de execução cujo custo
de materializar é sempre menor que o custo de o agente-alvo executar sem ele. Se
você não sabe se a tarefa "escreve", o padrão é materializar.

**Materialize como**, os 4 passos em `[⚙️ Regras️]`:

```
1. python3 orchestrator.py --project <projeto> update <TASK-ID> in_progress "Iniciando..." ""
2. executa a tarefa; --project presente em toda chamada
3. python3 orchestrator.py --project <projeto> update <TASK-ID> completed "<log: arquivos tocados + gates fechados>" "<result_path>"
4. python3 orchestrator.py --project <projeto> update <TASK-ID> failed "<stack trace + causa raiz + taxonomia §K3>" ""
```

Guardrails derivados:

- Proibido editar `.kiro/specs/<projeto>/task_board.json` diretamente, por
  qualquer meio. O CLI é o único canal.
- Proibido encerrar o turno com a tarefa em `in_progress`.
- `result_path` vazio em `completed` é violação de protocolo: o board registra
  status sem artefato localizável.
- Tarefa de leitura pura não toca o board. Declarar isso no artefato é
  obrigatório — é o **único** caso em que o kit é retirado.

Se o `task_board.json` **não tiver** task `pending` para o trabalho, isso **não**
descarta o kit. O artefato materializa os 4 passos usando um ID real de task
existente, ou, se não houver nenhuma, declara em `[📐 Escopo️]` a execução como
ad-hoc e mantém a **taxonomia de falha (K3)** e a proibição de editar o board.
Proibido descartar o kit inteiro.

Os slots `<projeto>` e `<TASK-ID>` acima são **você mesmo**, nunca o agente-alvo.
Preencha com o nome real do projeto lido do path da spec e com o ID real da task.
Emitir a forma com colchete angular no artefato é D-15.

---

## K3 — Taxonomia de falha

**Movido para o arquivo principal** (§3.5). Materializou em 0 de 2 prompts reais
enquanto residia aqui: kit obrigatório em arquivo separado não é executado. Não
duplique o conteúdo — seria D-02.

---

## K4 — Quality gates, limites e anti-patterns

**Dispara quando:** a tarefa produz ou altera código, teste, config ou artefato
de build.

**Materialize como**, em `[📐 Escopo️]` + `[✅ Critério de sucesso️]`:

| Gate | Comando | Passa quando |
| :--- | :--- | :--- |
| Harness | `python scripts/harness.py` | exit 0 nos 5 gates: TEST, AST, INTEGRITY, SECURITY, FORMAT |
| Integridade | `python scripts/guard_harness.py` | status `INTACT` |
| Lint | `ruff check` | 0 erro |
| Formatação | `ruff format --check` | 0 arquivo divergente |
| Tipos | `mypy --strict` | 0 erro |
| Testes | `pytest --cov --cov-report=term-missing` | limiar conforme a regra de divergência abaixo |

Limites físicos: `.py` ≤ **300** linhas por arquivo de lógica; docstring ou bloco
de comentário ≤ **30** linhas; corpo de commit ≤ **20** linhas; `.md` ≤ **500**
linhas.

Anti-patterns bloqueados, cada um como guarda própria:

`any` sem tipagem estrita · `print()` em código de produção · `except: pass`
silenciado · hardcode de segredo · `os.system()` e `shell=True` · `SELECT *` sem
lista explícita de colunas · `datetime.utcnow()` (use
`datetime.now(datetime.timezone.utc)`).

Regras de escrita: config e segredos via `pydantic-settings` lendo
`os.environ`; `.env` no `.gitignore`, nunca commitado; versionar apenas
`.env.example` sem valor real. Permissões de arquivo: `chmod 600` ou `644`.

## Regra de Divergência de Limiares — movida

**Movida para o arquivo principal** (§3.6). Aplicada em 0 de 2 prompts reais
enquanto residia aqui: em R5 o agente inventou limiares sem localizar o valor.
Não duplique o conteúdo — seria D-02. O procedimento e a forma canônica do teste
de PARE estão em §3.6.

K4 mantém abaixo apenas a tabela de quality gates, limites físicos e
anti-patterns, que são condicionais.

---

## K5 — Deny list e limites de ambiente

**Dispara quando:** a tarefa puder executar shell ou tocar o filesystem.

Cada item entra como guarda própria na forma `❌ Proibido <verbo> <alvo>.`
(nunca como instrução de execução — isso é D-28):

`rm` `rmdir` `del` (remoção) · `sudo` `su` (elevação) · `chmod 777` `chown`
(permissão) · `ssh` `scp` `sftp` (remoto) · `mkfs` `fdisk` `parted` `dd` (disco) ·
`nc` `netcat` `nmap` (rede) · `iptables` `ufw` (firewall) · `shutdown` `reboot`
`init` (host) · `passwd` (credencial) · `git push --force` (histórico) ·
`curl`/`wget` piped para interpretador.

Exigem confirmação explícita antes de rodar: `kill`, `killall`, `pkill`,
`crontab`.

Limites derivados:

- Todo subprocesso leva `timeout=5`.
- Reversão é por Git: `git restore <arquivo>` ou `git checkout -- <arquivo>`.
  Arquivo `.bak` temporário é proibido e deve ser removido antes do DoD.
- Se o pedido do usuário autorizar um comando da deny list, o artefato declara
  que a autorização do prompt **não sobrepõe** `.agents/policies/security.md`.
- PII: nenhum dado real de usuário em arquivo, log ou teste; anonimização
  irreversível; teste usa exclusivamente dados sintéticos.
- Log: mascarar hash de senha, payload de autenticação, chave de API, cartão e
  token JWT; não expor caminho de servidor com nome de usuário local em erro
  de API.

---

## K6 — DoR, DoD, WIP e precedência documental

**Dispara quando:** a tarefa entra no board.

**DoR — entrada.** Sem estes 3 itens, a tarefa não começa. Ausência vira premissa
nomeada ou parada, nunca omissão silenciosa:

1. Critérios de aceitação mensuráveis.
2. Mapeamento de dependências.
3. Classificação de risco em `Baixo` | `Médio` | `Alto` | `Crítico`.

**DoD — saída**, cumulativo:

- Cobertura no limiar do gate, com o valor resolvido conforme K4.
- Zero erro em `ruff check`, `ruff format --check` e `mypy --strict`.
- `python scripts/harness.py` com exit 0 e `guard_harness.py` == `INTACT`.
- ADR novo **ou** atualizado em `adr/core/`, no formato Contexto, Decisão,
  Consequências, **e** entrada no `CHANGELOG.md` quando a tarefa envolve decisão de
  design.
- Sidecar `_METADATA.json` de proveniência quando a tarefa gera artefato ou
  dataset.
- `result_path` real no board.

**WIP.** 1 tarefa por execução de subagente. Exceção única: lote homogêneo de
**3 a 5** tarefas, todas do mesmo subagente, mesmo perfil de skill, sem
dependência entre elas e sem arquivo em comum; nunca mais que 5 em paralelo.
Fora dessas 4 condições, execução em série. Esta regra governa batching dentro
da execução do subagente no workspace/prompt; paralelismo de dispatch entre
subagentes no orchestrator segue `../delegacao-e-board.md` §4 (D3, SoT).

**Precedência documental.** Ordem de autoridade:
`BRIEF → PRD → DESIGN → ADR → BACKLOG/task_board`. A fonte superior nunca é
reescrita a partir da inferior. Divergência entre fontes → PARE e reporte com
`arquivo:linha` das duas.

---

## K7 — Auto-suficiência e reprodutibilidade

**Dispara quando:** sempre.

Cada item do artefato **carrega informação que o agente-alvo não tem**, ou aponta
`arquivo:linha` real e existente.

Proibido no artefato: `siga as boas práticas`, `use o padrão do projeto`,
`implemente corretamente`, `faça o necessário`, `conforme acima`, `como
discutido`, `no que vimos`, `etc.`, `e afins`. Isso é D-23.

Todo caminho citado deve resolver para arquivo existente no `cwd`. Se não
resolver, o agente PARE e reporte o caminho que falhou; improvisar o caminho,
criá-lo ou substituí-lo é D-22.

## REGRA DE DIVERGÊNCIA DE CAMINHO — obrigatória, sem condição

**Caminho herdado do input nunca é copiado.** Citar `loader.py:66` porque veio
num relatório não é verificar: é propagar o erro do input.

Para **todo** caminho que chegue pelo input — relatório, análise, log, ADR, issue:

1. Resolva antes de emitir. `ls <caminho>`, `grep -rn "<símbolo>" src/`, ou
   `find . -name "<arquivo>"`.
2. Se resolver para **outro** caminho, use o caminho real e registre a
   divergência como premissa: `⚠️ Assumi: caminho=<real> (input dizia <errado>)`.
3. Se **não** resolver para lugar nenhum, o caminho não entra no artefato. Vira
   teste: *"SE o caminho `<citado>` não existir no cwd, PARE e reporte o caminho
   que falhou em vez de improvisar."*
4. `arquivo:linha` só entra depois do passo 1. Linha sem arquivo verificado é
   D-22.

Aplica-se também a caminhos citados por **você** durante o grounding: o mesmo
passo 1 vale. A checagem é simétrica, não se limita ao input.

Toda regra implícita nas políticas do workspace é **materializada** no artefato.
Nomear o arquivo da política é D-26.