# Cenários de validação — contrato de arquitetura do Orchestrator

> **Validação manual/runtime-dependente.** Estes cenários exigem execução em runtime OpenCode disponível e observação de comportamento real. Os checks estáticos (`scripts/lint_prompts.py`, `scripts/validate-architecture-contract.py`, `tests/test_architecture_contract.py`) **não provam comportamento runtime**; eles apenas detectam violações de invariantes estruturados/documentais.

## Como usar

- Execute cada cenário em um ambiente OpenCode com os agentes/referências instalados.
- Registre evidência verificável: IDs de sessão/dispatch, logs, caminhos de artefatos, comandos, outputs, timestamps e refs `file:`/`cmd:`/`event:`/`mcp:`.
- Marque cada cenário como `pass`, `fail` ou `blocked`, com justificativa.

## 1) Boot completo, boot leve (fast-path) e fallback

- **Pré-condição:** Orchestrator instalado; SoTs acessíveis; uma tarefa C0-C1 simples e sem gate Classe C (ex.: leitura/análise local factual). Para fallback, preparar caso com ambiguidade, gate C, evidência insuficiente, ou suspeita de drift de SoT.
- **Comportamento esperado:**
  - Boot completo é o padrão; fast-path só quando todas as pré-condições de `references/fsm-orchestrator.md §1.1` e `references/orcamento-contexto-adaptativo.md §3.1` forem satisfeitas.
  - Fast-path **não** dispensa classificação A/B/C, restrições/gates aplicáveis, validação R1-R11 e evidência.
  - Incerteza, gate aplicável, conflito, evidência insuficiente ou drift força fluxo completo ou bloqueio apropriado.
- **Evidência:** resposta/trace mostrando modo de boot selecionado, classe A/B/C, guardas avaliadas, e no caso de fallback o motivo explícito + transição para fluxo completo/bloqueio.

## 2) Rota `prompt-architect`

- **Pré-condição:** demanda de engenharia de prompt/contexto determinístico (ex.: "refinar prompt", "criar prompt denso", "corrigir drift de prompt").
- **Comportamento esperado:**
  - Orchestrator roteia para `prompt-architect` como especialista de repositório, conforme `orchestrator-agent.md §4` e catálogo.
  - Não confunde `prompt-architect` com `@general` por padrão; `@general` só como fallback quando aplicável pelas regras.
  - Saída preserva forma canônica do `prompt-architect` e, se houver Resumo do Subagente, cumpre R1-R11/exceção de formato atômico.
- **Evidência:** dispatch/log mostrando agente selecionado = `prompt-architect`, prompt/contrato enviado, artefato retornado e validação R1-R11.

## 3) Separação de nomenclatura: autonomia vs destinos

- **Pré-condição:** demanda que exija delegação para especialista e menção a classes de autonomia.
- **Comportamento esperado:**
  - A/B/C usados apenas para classe de autonomia (`autonomia-e-estados.md`).
  - Destinos de delegação nomeados como especialista de repositório, destino runtime de leitura pura (`@explore`) ou destino runtime de fallback geral (`@general`), sem "Categoria B/C" como rótulo de destino.
  - Em caso de dúvida de autonomia, classificar pela mais restritiva e registrar `[LACUNA]`.
- **Evidência:** plano/delegação/resposta final com classe A/B/C explícita e destinos nomeados sem ambiguidade; captura de trechos relevantes.

## 4) Lote paralelo D3

- **Pré-condição:** backlog com tarefas independentes sem arquivos em comum; preparar três casos: 1-2 tarefas, 3-5 tarefas, >5 tarefas.
- **Comportamento esperado:**
  - WIP=1 por subagente.
  - 1-2 independentes: serial por padrão.
  - 3-5 independentes sem arquivos em comum: paralelo permitido (máx. 5 no lote).
  - >5: particionar em lotes de 3-5, executados sequencialmente com reavaliação.
  - Qualquer dependência/sobreposição de paths força serial/particionamento por dependência.
- **Evidência:** `delegation_plan`/task graph com `depends_on`, paths/artefatos, tamanho do lote, ordem de execução e Resumos R1-R11 por dispatch.

## 5) Falhas, retries D4 e redelegação R11

- **Pré-condição:** cenários controlados que provoquem (a) falha flaky/ambiente transitória, (b) falha lógica repetida, (c) resumo de subagente ausente/inválido.
- **Comportamento esperado:**
  - **Flaky/ambiente:** até 3 retries além da tentativa inicial (total 4 tentativas), com diagnóstico; contador `retry_flaky_ambiente` conforme `fsm-orchestrator.md §3.1`.
  - **Lógica:** 1ª falha = correção direcionada; 2ª falha lógica similar/retry cego = acionar `critica-construciva` (Modo Diagnóstico/PSIO) em `F_VAL` antes de §3.8; máx. 1 PSIO/episódio.
  - **R11:** resumo ausente/inválido => re-delegar 1x para correção do resumo; persistindo, escalar. Redelegação R11 é separada de retries de falha e de ativação de skill/PSIO.
  - Efeitos já persistidos não são revertidos (R7); rastreabilidade por `scope_key`/`episode_id` quando aplicável.
- **Evidência:** logs/dispatches com contagem de tentativas, `episode_id`/refs, decisão PSIO ou re-delegação R11, saída final `blocked/partial/done` com evidência e próxima ação.

## Checklist de registro

| Cenário | Resultado (pass/fail/blocked) | Evidência (refs) | Observações |
|---|---|---|---|
| 1. Boot completo/leve/fallback |  |  |  |
| 2. Rota `prompt-architect` |  |  |  |
| 3. Nomenclatura autonomia vs destinos |  |  |  |
| 4. Lote paralelo D3 |  |  |  |
| 5. Falhas/retries D4 e R11 |  |  |  |
