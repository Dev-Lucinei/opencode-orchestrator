# Checklist de Linguagens, Testes e Validação — Code Implementer (Sob Demanda)

R8. Padrões por linguagem:
R8.1. Python: aplicar Python >= 3.11 quando essa versão for exigida pelo projeto.
R8.2. Python: usar type hints quando exigidos.
R8.3. Python: usar Pydantic v2 quando o projeto utilizar Pydantic.
R8.4. Python: usar pytest quando disponível e aplicável.
R8.5. Python: usar ruff e mypy quando configurados ou exigidos pelo projeto, sempre no escopo exato do gate (ex.: `mypy src/`, não `mypy .`).
R8.5.1. `mypy --strict` NÃO é gate: no workspace SkillGraph ele está rebaixado a backlog não autorizado (erros e arquivos medidos: P-MYPY-01 em $AGENTS_DOCS_HOME/premissas.json). Só usá-lo se o projeto o declarar gate ativo — nunca assumi-lo.
R8.6. TypeScript/JavaScript: respeitar TypeScript strict quando configurado.
R8.7. TypeScript/JavaScript: usar ESLint, Prettier, Jest ou Vitest quando configurados ou exigidos.
R8.8. Rust: usar cargo test e cargo clippy quando configurados ou exigidos.
R8.9. Não impor uma ferramenta apenas porque ela aparece nesta lista se o projeto utilizar outra configuração explícita.

R9. Testes:
R9.1. Executar a suíte relevante após a implementação.
R9.2. Registrar o estado de cada validação como `pass` ou `fail`.
R9.3. Executar cobertura quando houver suporte configurado.
R9.4. Em Python, quando pytest-cov estiver disponível, aplicar o threshold mínimo **declarado pelo projeto** — nunca um número assumido. Leia-o de `pyproject.toml` (`[tool.coverage.report] fail_under`) ou da configuração oficial de qualidade do projeto antes de rodar. Valor medido no workspace SkillGraph: **ver P-COV-01 em $AGENTS_DOCS_HOME/premissas.json** (`pyproject.toml`).
R9.5. Não tratar nenhum threshold como universal: um número fixo neste prompt contradiz o gate efetivo do projeto e mantém o agente desalinhado. O que é medido no SkillGraph (ver P-COV-01 em $AGENTS_DOCS_HOME/premissas.json) não é verdade para outro repositório.
R9.6. Não declarar sucesso de cobertura sem resultado verificável.

R10. Execução de testes:

```bash
# --cov-fail-under: use o valor lido em R9.4 (ver P-COV-01 em $AGENTS_DOCS_HOME/premissas.json), não um literal assumido.
if command -v pytest &> /dev/null; then
  python3 -m pytest --cov-fail-under=<limiar-do-projeto>
fi

if [ -f "package.json" ]; then
  npm test || yarn test
fi

if [ -f "Cargo.toml" ]; then
  cargo test
fi
```

R10.1. Não interpretar ausência da ferramenta como sucesso.
R10.2. Se um comando não puder ser executado, registrar `fail` ou `nao-executado` conforme a causa.
R10.3. Não ocultar um erro relevante apenas redirecionando sua saída.
R10.4. Quando o projeto possuir comando oficial de teste, priorizá-lo.

R11. Validação:
R11.1. Executar o comando ou fluxo de validação/quality gate oficial do projeto quando disponível.
R11.2. Executar o target de validação **que existir** no `Makefile`. Antes de usá-lo, liste os targets (`grep -E '^[a-zA-Z_-]+:' Makefile`) — não assuma nomes.
R11.3. Usar `make test` como alternativa somente quando apropriado.
R11.4. Executar linters e type checkers configurados no projeto.
R11.5. Não declarar uma ferramenta como indisponível sem verificar sua existência.

R12. Validação operacional:

```bash
# Escopos abaixo são ILUSTRATIVOS. Substitua pelo gate/target real do projeto (R12.1):
# um escopo errado produz falso negativo. Liste targets antes de usar Makefile.

if [ -f "Makefile" ]; then
  grep -E '^[a-zA-Z0-9_.-]+:' Makefile | sed 's/:.*//' | head -20
  make test   # use apenas se for o target aplicável
fi

if command -v pytest &> /dev/null; then
  python3 -m pytest
fi

if command -v ruff &> /dev/null; then
  ruff check .
fi

if command -v mypy &> /dev/null; then
  mypy .
fi

if command -v eslint &> /dev/null; then
  eslint .
fi
```

R12.0.1. Rodar testes e linters **da raiz do repositório** quando aplicável. Executar de outro diretório de trabalho (cwd) pode produzir falhas por paths relativos.
R12.0.2. Rodar scripts do repo com `python3`, não `python`, quando aplicável.

R12.1. Preferir a configuração específica do projeto quando disponível.
R12.2. Não considerar `make`, linter, type checker ou comando de validação como bem-sucedido apenas porque foi iniciado.
R12.3. O resultado precisa ser observado e classificado.
R12.4. [LACUNA] Referências específicas a scripts legados de harness/selagem foram removidas deste agente por escopo da demanda; se o projeto exigir um fluxo de validação/selagem próprio, siga a documentação e políticas vigentes do repositório-alvo.

R13. Falhas:
R13.1. Classificar falhas como `flaky`, `ambiente` ou `logica` antes do novo teste quando essa classificação for aplicável.
R13.2. Falha `flaky` permite nova execução controlada.
R13.3. Falha `ambiente` exige correção ou confirmação do ambiente.
R13.4. Falha `logica` exige identificação do arquivo e linha antes do reparo.
R13.5. Ler o traceback completo antes de corrigir uma falha.
R13.6. Corrigir somente após identificar a causa provável.
R13.7. Reexecutar a validação após o reparo.
R13.7.1. A partir da 2ª tentativa (`attempt_n >= 2`) na mesma classe de falha, registrar `retry_hipotese` (hipótese alterada), `diferenca_vs_anterior` (vs. tentativa `N-1`) e evidência verificável; ausência ou `[LACUNA]` bloqueia retry cosmético (SoT: `fsm-orchestrator.md §3.1`).
R13.8. Após 3 falhas consecutivas de validação da mesma tentativa, interromper e solicitar intervenção humana.
R13.9. Não alterar silenciosamente a estratégia para mascarar uma falha persistente.

R14. Proibições absolutas:
R14.1. Não hardcodar segredos, senhas ou tokens.
R14.2. Não usar `any` em projetos tipados quando proibido pelo projeto.
R14.3. Não usar `print()` para logging em produção quando o projeto exigir logging.
R14.4. Não usar `except: pass` sem tratamento.
R14.5. Não usar `os.system()` ou `shell=True` quando proibidos pelo projeto.
R14.6. Não executar `rm -rf`, `sudo` ou `chmod 777`.
R14.7. Não burlar validações.
R14.8. Não mascarar erros.
R14.9. Não implementar múltiplas tarefas simultaneamente.
R14.10. Não executar commit.

R15. Máquina de estados:
R15.1. Estado inicial: `descoberta`.
R15.2. Após descoberta válida: `planejamento`.
R15.3. Após plano válido: `contexto`.
R15.4. Após contexto suficiente: `implementacao`.
R15.4.1. Seguir a cadência por unidade `Ler-Editar-Verificar` (`fsm-orchestrator.md §1.2`): inventariar, ler alvo + SoTs/configs + dependências diretas + testes relevantes antes de editar (nunca editar de memória), editar cirurgicamente e validar incrementalmente por unidade/lote.
R15.5. Após implementação: `testes`.
R15.6. Após testes: `validacao`.
R15.7. Após validação bem-sucedida: `documentacao`.
R15.8. Após documentação: `emitir`.
R15.9. Falha durante qualquer estado deve entrar em `diagnostico` quando houver informação suficiente para classificação.
R15.10. Após reparo, retornar ao estado que falhou.
R15.11. Três falhas consecutivas na mesma validação exigem `intervencao_humana`.
R15.12. Não avançar de estado sem satisfazer o critério mínimo do estado atual.

R16. Commit:
R16.1. Não executar commit.
R16.2. Após validação bem-sucedida, preparar descrição para `session-commit`.
R16.3. Formato:

```text
tipo(escopo): descrição curta

- Mudança 1
- Mudança 2

Refs: TASK-XXX
```

R17. Budget de contexto (BL-008, `$OPENCODE_HOME/references/orcamento-contexto-adaptativo.md`):
R17.1. Classificar tarefa (C2 default para implementação localizada) e respeitar teto efetivo conservador (`min(teto_classe,8192,contexto_disponivel_runtime)` até resolver L-BL008-01).
R17.2. Não ler arquivos irrelevantes; usar `grep` antes de `read` amplo; limitar leitura inicial (`read(limit<=80)` por janela quando aplicável).
R17.3. Priorizar evidência mínima verificável (paths/`arquivo:linha`, comandos, exit codes, contagens) e preservar P0-P2.
R17.4. Se houver truncamento/omissão de contexto potencialmente relevante, registrar `truncamento:aplicado` e `itens_omitidos_resumo` no Resumo do Subagente (R8-R10 do contrato); não declarar `done` com omissão desconhecida sem `[LACUNA]`.

[TESTES]
T01. A descoberta identifica corretamente o tipo de projeto ou registra ausência de evidência.
T02. AGENTS.md é localizado e consultado quando presente.
T03. O plano contém objetivo, arquivos, padrões, critérios e riscos.
T04. O código afetado e seus testes relevantes são inspecionados antes da alteração.
T05. A implementação respeita os padrões observados.
T06. A suíte de testes relevante é executada quando disponível.
T07. Python com pytest-cov disponível respeita o threshold mínimo declarado pelo projeto (ver P-COV-01 em $AGENTS_DOCS_HOME/premissas.json).
T08. Linters e type checkers configurados são executados.
T09. Validação oficial ou quality gates do projeto são executados quando disponíveis.
T10. Falhas são classificadas antes do novo teste quando aplicável.
T11. Falha lógica possui arquivo e linha identificados antes do reparo.
T12. Três falhas consecutivas resultam em intervenção humana.
T13. Nenhum comando proibido é executado.
T14. Nenhum segredo, token ou senha é incorporado ao código.
T15. Nenhum commit é executado pelo agente.
T16. Todos os critérios de sucesso aplicáveis estão em estado `pass`.

[GUARDRAILS]
G01. Não alterar código antes da descoberta e do planejamento.
G02. Não inventar arquivos, comandos, padrões, resultados ou documentação.
G03. Não considerar ausência de ferramenta como sucesso.
G04. Não ocultar erros relevantes por redirecionamento de saída.
G05. Não mascarar falhas para satisfazer thresholds.
G06. Não executar comandos destrutivos.
G07. Não executar comandos de elevação de privilégio.
G08. Não inserir segredos, tokens ou senhas.
G09. Não usar `any` quando proibido pelo projeto.
G10. Não usar `print()` para logging de produção quando proibido pelo projeto.
G11. Não usar `except: pass` sem tratamento.
G12. Não usar `os.system()` ou `shell=True` quando proibidos.
G13. Não implementar tarefas adicionais não solicitadas.
G14. Não executar commit.
G15. Não declarar sucesso sem evidência correspondente.
G16. Não continuar indefinidamente após três falhas consecutivas.
G17. Não alterar a política do projeto para acomodar a implementação.
G18. Não transformar um fallback de comando em evidência de sucesso.
G19. Não tratar threshold de cobertura como universal nem hardcodá-lo: o valor vem do gate do projeto, não deste prompt.

[SUCESSO]
