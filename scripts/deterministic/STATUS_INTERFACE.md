# Interface de terminal — concluída em 2026-12-11

> Status histórico (fase concluída). Estado atual consolidado: ver README.md e STATUS_DOCS.md.

A pedido de Lucinei ("preciso de uma interface para interagir com o
sistema", com a opção escolhida: terminal que roda o executor real).

## Arquivos
- `scripts/deterministic/interface_terminal.py` — menu interativo
  (stdlib, pt-BR), sem duplicar lógica: importa `orchestrator_fsm`,
  `summary_validator`, `context_budget`, `mission_contract`,
  `repo_validators` e `event_log`.
- `scripts/deterministic/tests/test_interface_terminal.py` (14 testes)
- `scripts/deterministic/README.md` — seção nova.

## Uso
```bash
cd workspace/opencode-orchestrator
python3 scripts/deterministic/interface_terminal.py [--log <caminho.jsonl>]
# ou instalado: python3 $OPENCODE_HOME/scripts/deterministic/interface_terminal.py
```
Menu: 1 FSM (evento + preset de contexto + guardas), 2 decisão
F_VAL (P0..P5), 3 validar resumo R1-R11 (local vs repo), 4 orçamento
C0-C6 + fast-path, 5 mission_contract, 6 log da sessão/event-log,
7 rodar testes, 8 fixtures reais, 9 status, 0 sair. Ctrl-C/D sai.
Log padrão `/tmp/opencode/event-log.v1.jsonl` (fail-open).

## Arquivos — ler, editar, instalar (acrescentado em 2026-12-11)
A pedido de Lucinei ("interface de terminal funcional, para ler,
editar... instalar"): opções 10, 11 e 12.
- 10 Navegar e ler: árvore dos dois repos, entrar em diretório,
  ver arquivo paginado (50 linhas), buscar texto no repo.
- 11 Editar: editor de linhas (`s <n> <texto>`, `i <n> <texto>`,
  `d <n>`, `a <texto>`); nada é gravado até digitar `w`; `q` sai
  sem salvar; criar arquivo novo é oferecido quando não existe.
- 12 Instalar/desinstalar: 1) temporário (padrão, Fase 8 —
  `/tmp/opencode-interface-install`, HOME falso), 2) desinstalar
  do temporário, 3) HOME real — exige digitar `INSTALAR-REAL`.
- Segurança: só dentro das raízes do projeto; `safe_path()` rejeita
  `..` para fora e caminho absoluto fora da raiz. O `install.sh`
  tenta definir `core.hooksPath` no clone, mas o runtime do sandbox
  sanitiza a config do git (observado: `config` movido para
  `config.untrusted.*`, `core.hooksPath` continua `/dev/null`).
- Testes: `Ran 96 tests, OK` (88 + 8 novos: safe_path, listagem,
  busca, editor de linhas, install/uninstall temporário, drive de
  navegar, editar arquivo novo e instalar temporário).

## Testes
```bash
make deterministic  # Ran 88 tests, OK, exit 0 (74 + 14 novos)
```
Sessões dirigidas por stdin (testadas antes de concluir):
- `9, 0` → status + sair, exit 0.
- `1, classify, preset evidência ok` → `F_IN --classify--> F_CTX`,
  evento persistido no event-log.
- Resumo bom → local OK, repo OK, concordância sim; orçamento C2
  8000 chars → tokens_est 2000, dentro; mission_contract válido → OK;
  decisão F_VAL Classe C irreversível sem gate → `P1_parar_gate_classe_c`;
  opção 7 → `Ran 88 tests, OK`; opção 8 → 15/15 fixtures concordam.

## Bugs achados ao testar (corrigidos, não mascarados)
1. `compare_with_repo()` não tem chave `repo_ok` — a interface e o
   relatório de fixtures usavam `comp["repo_ok"]` e quebravam com
   `KeyError` (a sessão continuava, por causa do try/except do menu,
   mas a opção falhava silenciosamente). Corrigido: `repo_ok` é
   derivado de `repo_errors` quando o repo está disponível.
2. O relatório de fixtures marcava a fixture inválida de guardas
   como FALHOU porque usava `res["ok"]` do repo como "ok" — para
   fixture inválida, o comportamento esperado é bloquear. Corrigido:
   compara com o veredito esperado (válida permite, inválida bloqueia).

## O que NÃO é
Não é o espaço web `opencode-orchestrator` (simulador TypeScript v2)
— essa interface roda o executor Python real do repo integrado.
Não altera FSM, validadores, contrato, Makefile, CI ou install.
Nenhum commit, branch ou push (estado na data da fase; ver HEAD/working tree atual).
