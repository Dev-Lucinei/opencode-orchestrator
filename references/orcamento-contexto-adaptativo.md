# Orçamento de Contexto Adaptativo por Classe de Tarefa (BL-008)

> **Estado:** política operacional documental (v0, 2026-11-27). **Sem enforcement runtime/telemetria automática** — ver L-BL008-02/03. Não promove status de artefatos.

## 1. Definição operacional

**Orçamento de contexto adaptativo** = política explícita para: (a) classificar a tarefa; (b) definir teto de contexto e estratégia de seleção por classe; (c) preservar evidência crítica; (d) registrar truncamento/omissão quando aplicado; (e) orientar delegação com `context_budget`; (f) verificar por amostragem/proxy reproduzível.

**Não é:** enforcement automático pelo runtime OpenCode, nem medição precisa de `prompt_tokens` por chamada sem instrumentação.

## 2. Limite efetivo e conflito 8192/16384 [LACUNA L-BL008-01]

| Fonte | Valor | Papel |
|---|---:|---|
| `~/.config/opencode/AGENTS.md` | 8192 tokens | Limite operacional conservador (hardware 16GB RAM) |
| `~/.config/opencode/opencode.json` | `context_length=16384` | Janela configurada do modelo local |

**Regra conservadora:** até confirmação do mantenedor, adotar **8192 tokens** como teto operacional efetivo para planejamento/seleção de contexto. `budget_classe = min(teto_classe, 8192, contexto_disponivel_runtime)`. Não alterar `opencode.json` sem decisão explícita. `[LACUNA] L-BL008-01`: confirmar limite canônico do perfil ativo.

## 3. Classes de tarefa e budgets (proposta inicial) [LACUNA L-BL008-05]

> Budgets são **tokens estimados** (heurística `~4 chars/token`, `[PREMISSA]`) para orientar seleção. Não são garantia de enforcement runtime.

| Classe | Descrição / exemplos | Budget input alvo | Budget output alvo | Estratégia de seleção | Evidência crítica a preservar | Truncamento padrão |
|---|---|---:|---:|---|---|---|
| **C0 Trivial/Coordenação** | pergunta simples, status, roteamento, confirmação A/B | <= 1.500 | <= 400 | mensagem atual + estado mínimo necessário | pedido/decisão do usuário, status factual | descartar histórico irrelevante |
| **C1 Leitura focal** | ler 1-3 arquivos, dúvida localizada | <= 3.000 | <= 800 | `grep` -> `read(limit<=80)` em trechos relevantes; sem arquivos inteiros grandes | `path:linha`, trecho exato, comando/saída | truncar por janela; resumir restante |
| **C2 Implementação localizada** | bugfix/refactor pequeno, 1-5 arquivos | <= 6.000 | <= 1.200 | arquivos-alvo + testes relacionados + `AGENTS.md`/config do projeto; evitar docs longos | diff/paths, erros/lint/teste, critérios de aceite | omitir histórico; resumir testes longos |
| **C3 Análise/auditoria** | arch/core/quality/governance/data analysis | <= 8.000 | <= 1.500 | amostragem representativa: entrypoints, configs, schemas, hotspots; grep/find antes de leitura ampla | `arquivo:linha`, contagens, comandos, achados críticos | amostrar e declarar cobertura; nunca inventar |
| **C4 Planejamento/design** | brief/req/design/backlog, PSD | <= 8.000 | <= 1.500 no chat; artefato completo em arquivo | carregar apenas artefatos canônicos necessários; resumo executivo no chat | decisões, IDs de rastreabilidade, critérios, lacunas | mover detalhe para arquivo; não despejar artefato inteiro no chat |
| **C5 Delegação/subagente** | orchestrator despacha tarefa | <= 2.500 por pacote | <= 600 (resumo) | prompt mínimo: objetivo, escopo, arquivos/IDs, critérios, `context_budget`, evidência esperada | objetivo, escopo, constraints, evidência esperada | não colar SKILL.md inteiro quando desnecessário; passar path |
| **C6 Externa/Classe C sensível** | consulta externa, gate humano, decisão formal | <= 3.000 (sanitizado) | <= 800 | pacote sanitizado mínimo; mesma entrada externa; sem segredos/payload sensível | evidências, decisão pendente, risco, campos de gate | redigir/sanitizar antes de enviar; truncar payload não essencial |

### Calibração

- **Teto efetivo:** `min(teto_classe, teto_perfil_modelo, contexto_disponivel_runtime)`. Desconhecido => perfil conservador 8192. `[LACUNA] L-BL008-01`.
- **Adaptação:** escalar classe com justificativa registrada; simplificar quando possível. Nunca "carregar tudo".
- **Subagentes:** orçamento por subtarefa; C5 default de delegação; não herdar contexto cego do pai.
- **Artefatos grandes:** ler/escrever por seções; priorizar índice, seções relevantes e evidências.

## 3.1 Fast-path (baixo overhead, sem enfraquecer governança)

> **Canonicidade:** matriz operacional de boot completo vs leve em [`fsm-orchestrator.md`](fsm-orchestrator.md) §1.1. Esta seção é SoT para elegibilidade de **contexto/classe** no fast-path; não duplica a matriz de boot.

Aplicável apenas quando **todos** os critérios forem verdadeiros:
- Classe C0-C2;
- Sem gate Classe C, sem ambiguidade semântica crítica, sem conflito `G-H4`;
- Sem envio externo/web bridge;
- Sem alteração de estado formal (`approved/accepted/completed`) nem decisão DEC/ADR;
- Evidência verificável disponível ou obtível localmente.

| Classe | Permissão de contexto/fluxo | Limites mínimos (não dispensáveis) |
|---|---|---|
| C0-C1 | Boot leve + resumo `F_SYN` compacto | Manter classificação A/B/C, restrições/gates aplicáveis, R1-R11, evidência; sem `delegation_plan` completo |
| C2 | Fluxo reduzido | Sem pular `F_VAL`; sem aceitar `done` sem evidência; WIP/timeout aplicáveis; A/B/C e gates aplicáveis preservados |
| C3+ | Fluxo completo | Sem fast-path |

**Fallback obrigatório:** qualquer dúvida, gate aplicável, conflito, falha de evidência, resumo inválido ou sinal de Classe C => voltar ao fluxo completo ou bloqueio apropriado. Fast-path reduz overhead, mas **não** dispensa classificação de autonomia, restrições aplicáveis, gates e evidência.

## 4. Prioridade de contexto (P0-P5)

| Prio | Categoria | Preservar? | Exemplos |
|---:|---|---|---|
| P0 | Sistema/runtime, políticas obrigatórias, segurança, gate Classe C | **Sempre** | AGENTS.md, regras de segurança, "não aprovar por inferência" |
| P1 | Pedido atual e critérios de aceite | **Sempre** | tarefa, restrições, formato esperado |
| P2 | Evidência crítica verificável | **Sempre** | `arquivo:linha`, erro/log, diff, saída de comando, ID de decisão |
| P3 | Contexto técnico mínimo para agir | **Alta** | arquivos-alvo, testes relacionados, schema/config relevante |
| P4 | Contexto de suporte | **Média** | docs adjacentes, histórico recente, exemplos |
| P5 | Redundante/derivável | **Baixa/descartar** | arquivos inteiros não relacionados, logs verbosos, boilerplate repetido |

## 5. Regras de truncamento

1. **Truncar antes de falhar silenciosamente.** Omitir P5→P4 primeiro; **nunca P0-P2**. Omissão/flag de truncamento de P0-P2 invalida o resumo (A-014, gate checkável/heurístico; `[LACUNA processual]` para semântica fina).
2. **Janela.** Arquivos grandes: `grep` + leitura por trecho (`offset/limit`), não completo. Registrar path, intervalo e motivo.
3. **Sumarização.** Resumir logs/saídas longas preservando exit code, contagens, erros-chave e paths. Não perder verificabilidade.
4. **Histórico.** Manter objetivo atual, decisões, evidências, bloqueios, próxima ação; descartar redundância.
5. **Sem truncamento cego de segurança.** Nunca truncar avisos de gate humano, `[LACUNA]`, `[NECESSITA VERIFICAÇÃO]`, ou restrições de sensibilidade.
6. **Registro obrigatório.** Toda omissão relevante: `truncamento:aplicado` com o que foi omitido, motivo, impacto esperado, como recuperar (comando/path).

### Formato mínimo de registro

```markdown
- contexto_classe: C0|C1|C2|C3|C4|C5|C6
- budget_estimado: input<=N, output<=N
- truncamento: none | aplicado | [LACUNA]
- evidencia_critica_preservada: sim | nao | [N/A]
- itens_omitidos_resumo: [lista curta: paths/seções omitidos + motivo + como recuperar]
```

Quando `truncamento:aplicado`, `itens_omitidos_resumo` não pode ser vazio; se desconhecido, usar `[LACUNA]` e `status` não pode ser `done` sem justificativa.

## 6. Preservação de evidência crítica

- **Sempre preservar:** paths/URIs, `arquivo:linha`, comandos executados, exit codes, contagens (pass/fail/cobertura), IDs (BL/REQ/DEC/GATE), mensagens de erro relevantes, diffs/nomes de arquivos alterados.
- **Nunca substituir evidência por paráfrase vaga.** "Testes passaram" sem comando/contagem é insuficiente.
- **Evidência grande:** armazenar em arquivo/log e referenciar por path + hash/ref quando possível.

## 7. Verificação (proxy, sem telemetria automática) [LACUNA L-BL008-02/04]

| V | Método | Evidência | Limite |
|---|---|---|---|
| V1 | Inspeção de arquivos A1-A10 | diff/paths/seções/tabela/regras | existência, não eficácia runtime |
| V2 | Revisão contratos resumo/delegação | campos budget/truncamento presentes | contrato documental |
| V3 | Amostragem C1/C2/C3 antes/depois | tabela: classe, arquivos lidos, chars/est. tokens (`chars/4`), omitidos, evidência preservada, resultado | **Proxy** `[PREMISSA]`; não prompt_tokens runtime exato |
| V4 | Caso com contexto > budget | Resumo com `truncamento:aplicado` e itens não vazios | depende de execução real |
| V5 | Auditoria de amostras V3/V4 | `arquivo:linha`/comando/resultado preservados | qualitativo + checklist |
| V6 | Conflito 8192/16384 resolvido ou lacuna registrada | decisão documentada, regra conservadora | pode permanecer `[LACUNA]` |
| V7 | Não regressão de governança | gates Classe C intactos; sem promoção por inferência | inspeção documental |

**Proxy:** `tokens_est = ceil(chars_total_contexto_enviado / 4)` (`[PREMISSA]`, grosseiro). Registrar método, escopo, exclusões, data, executor. BL-001 tokens de sessão não são baseline por chamada/classe; V3 requer mini-baseline local declarada. `[LACUNA] L-BL008-04`.

## 8. Lacunas e riscos

- `L-BL008-01`: limite efetivo canônico 8192 vs 16384 não confirmado.
- `L-BL008-02`: sem telemetria automática de `prompt_tokens` por chamada/classe.
- `L-BL008-03`: sem enforcement runtime de truncamento/budget por classe.
- `L-BL008-04`: baseline comparável por classe ausente.
- `L-BL008-05`: taxonomia C0-C6 não validada com mantenedor.
- `R-BL008-02`: truncamento agressivo pode omitir evidência crítica (mitigar: P0-P2 intocáveis, V5).
- `R-BL008-03`: política documental sem enforcement pode ter baixa eficácia (mitigar: V3/V4, revisão periódica).