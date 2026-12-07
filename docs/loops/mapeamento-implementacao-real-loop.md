---
nome: "Mapeamento da implementação real da arquitetura"
slug: "mapeamento-implementacao-real"
categoria: "Multi-agente"
gatilho: "manual"
base_teorica: "Verificação de implementação vs documentação com revisão dupla (gerador != avaliador), check externo estrutural e loop guiado Estágio S/E1"
versao: "0.1.0"
executor_preferido: "in_session_guided"
executor_futuro: "ralph_shell_fase2"
sem_progresso_n: 2
caminho_estado: "docs/loops/.state/mapeamento-implementacao-real.state.json"
teto_voltas: 12
teto_custo_opcional: "até 12 voltas guiadas; sem custo financeiro externo previsto"
aprovacao_humana_antes:
  - "promoção de qualquer gate de report-only para bloqueante (CI/Makefile/pre-commit)"
  - "mudança de SoT que exija validate-sot-manifest.py --update (recalcular sha256/last_verified_at)"
  - "git commit, git push, publicação, criação de remote ou qualquer ação remota"
  - "ação destrutiva (apagar/sobrescrever arquivos, reescrever histórico, force)"
---

# Mapeamento da implementação real da arquitetura

## Descrição
Loop multiagente guiado que responde, com evidência de código, **o que está de fato implementado** na arquitetura do `opencode-orchestrator` — não apenas mencionado em documentação. Para cada item canônico, um classificador propõe o nível de implementação (código, call site, teste) e um verificador independente audita a alegação sem ver o raciocínio do classificador. Um check externo estrutural garante que nenhuma alegação `implementado_*` sobreviva sem paths reais e símbolo localizável.

Complementa (não substitui) o loop `mapeamento-funcionalidades`: aquele provou **existência/menção** (`docs/FUNCTIONAL_MAP.md`); este prova **implementação** (`docs/IMPLEMENTATION_MAP.md`).

## Use quando
- Houver suspeita de que um item está documentado/prometido mas não implementado (ou implementado sem teste/call site).
- For necessário distinguir código real, código não exercitado, implementação parcial e promessa documental.
- O mantenedor quiser um inventário de implementação confiável, conduzido em voltas pequenas, antes de decidir promoções de gate ou refatorações.

## Entradas
- Repositório `opencode-orchestrator` (leitura de `AGENTS.md`, `docs/`, `references/`, `scripts/`, `skills/`, `install/`, `.github/workflows/`, prompts `*.md` da raiz, `tests/`).
- `docs/FUNCTIONAL_MAP.md` + `scripts/functional-map-audit.py` (conjunto canônico de itens; reutilizado para impedir drift entre os dois mapas).
- Catálogo de tools/subagentes do runtime da sessão como referência **informativa** (não verificável no repo ⇒ `runtime_only`, `[LACUNA runtime]`).

## Meta
Estado final concreto e verificável: `python3 scripts/implementation-audit.py --json` retorna `exit 0` **e** `open_gaps == 0`, com `LoopGate v1: OK (G1–G4)` no state primário. `docs/IMPLEMENTATION_MAP.md` cobre 100% dos itens canônicos, cada um com nível de implementação, evidência de código validada e revisor independente registrado para todo `implementado_*`.

### Definição de `open_gaps` (fórmula declarada; implementada na volta 1)
```
open_gaps = itens_nao_classificados   # ausente do mapa ou status fora do enum
          + evidencias_invalidas      # path/linha inexistente, símbolo não encontrado, ausência não comprovada
          + conflitos_nao_resolvidos   # classificador != verificador sem decisão registrada
```
Cada parcela é contada por item. **`open_gaps == 0` é a única definição de sucesso.**

### Enum de status e rubrica congelada (v1)
| Status | Significado | Evidência mínima |
|---|---|---|
| `implementado_exercitado` | Código real, usado em produção e testado | `file:` (código) + `call:` (fora de tests) + `test:` |
| `implementado_nao_exercitado` | Código existe, mas falta call site e/ou teste | `file:` (+ ausência de `call:`/`test:` registrada) |
| `parcial` | Apenas parte do contrato (ex.: script existe, flag não) | `file:` + descrição da parte ausente |
| `documentado_sem_codigo` | Só docs/prompt/AGENTS.md, sem código | `ausencia:` (busca negativa registrada) |
| `runtime_only` | Fornecido pelo runtime OpenCode | `file:` do documento da fronteira |
| `nao_implementado` | Declarado como existente, mas ausente | `ausencia:` + `file:` da declaração contraditória |

`runtime_only` é aceito **somente** nas categorias `tools` e `subagentes` (destinos do runtime); nunca fecha artefato canônico do repo. `nao_classificado` conta gap.

Critério de canonicidade: o audit consome `python3 scripts/functional-map-audit.py --json` e exige cada item de `canonical_items` exatamente uma vez no mapa de implementação.

Contrato mínimo do audit (`--json`): `open_gaps` (int), `entries`, `by_status`, `missing_items`, `invalid_evidence`, `unresolved_conflicts`, `checked_at`, `resumo`. Códigos: `0` se `open_gaps == 0`; `2` se `open_gaps > 0`; outro não-0 em erro de execução. **Erro nunca é sucesso.**

### Bootstrap (volta 1)
`scripts/implementation-audit.py`, `docs/IMPLEMENTATION_MAP.md` e `tests/test_implementation_audit.py` ainda **não existem**. A volta 1 deve criá-los: audit read-only, somente stdlib, com `--json`/`--help`, implementando a fórmula e a validação de evidência acima; mapa inicial com todos os itens canônicos semeados como `nao_classificado`. **Enquanto o audit não existir, o estado é `bloqueado` (check ausente), nunca `sucesso`.**

## Verificação (o check que manda)
A cada volta, **rode o check externo** e registre a evidência conforme `references/loop-spec-conventions.md §5`. `evidencia_minima_ref: loop-spec-conventions.md#5@1.0`. Evidências e `LoopGate v1` ficam no **state primário**; relatórios/F_SYN referenciam via `file://`, sem duplicar o `LoopGate v1` como verdade.

- **Check:** `python3 scripts/implementation-audit.py --json` (raiz do repo). Enquanto ausente: `test -f scripts/implementation-audit.py` falha ⇒ `bloqueado`.
- **Pronto =** `exit 0` **e** `open_gaps == 0` no JSON.
- **Tipos de evidência aplicáveis:** A (script Python/teste), B (mapa/loop/report docs), C (Makefile/CI/pre-commit quando tocados).

### Avaliação não determinística (aplicável: classificação por LLM)
- **Rubrica congelada:** v1 acima, nesta spec. Mudá-la exige decisão registrada e aprovação.
- **Papéis separados:** classificador (`core-analyst`) ≠ verificador (`quality-analyst`); o verificador recebe **apenas** item, status alegado e paths — nunca o raciocínio do classificador (quebra de simetria de contexto).
- **Desempate:** `arch-analyst` para integração/FSM; `psio-diagnostico-iterativo` se o conflito repetir.
- **Evidência registrada:** paths/linhas/símbolos e trecho do grep, sem segredos.

## Passos da volta
1. Ler estado em `docs/loops/.state/mapeamento-implementacao-real.state.json` (criar na 1ª volta).
2. Fotografar baseline: saída JSON do audit (ou `check_ausente`).
3. Escolher **uma fatia** de maior impacto (pior primeiro: categoria com mais `nao_classificado`).
4. Executar o **protocolo de interação multiagente** (abaixo) sobre a fatia; cada delegação retorna Resumo do Subagente (R1-R11) e é validada antes de aceitar.
5. Atualizar `docs/IMPLEMENTATION_MAP.md` só com alegações que passaram pelo verificador independente.
6. Rodar o check externo e registrar evidência (comando, exit, trecho JSON).
7. Preencher/atualizar `LoopGate v1` antes de declarar sucesso.
8. Manter a mudança só se `open_gaps` não regrediu; senão reverter e registrar.
9. Atualizar estado: `iteracao_atual`, `open_gaps`, `ultimo_check_resumo`, `sem_progresso_count`, `decisoes_recentes`, `loopgate`.

## Protocolo de interação multiagente (por volta)
| Ordem | Agente/skill | Papel | Saída esperada |
|---|---|---|---|
| 1 | Orchestrator | seleciona a fatia, lê estado | prompt mínimo com escopo/budget |
| 2 | `explore` | localiza candidatos de código/doc (rápido) | lista de paths, sem classificar |
| 3 | `core-analyst` (gerador) | classifica cada item com evidência bruta | status + `file:`/`call:`/`test:`/`ausencia:` |
| 4 | `quality-analyst` (avaliador) | audita call sites e testes sem ver o raciocínio do gerador | confirma/contesta por item |
| 5 | `arch-analyst` (desempate) | decide integração/FSM quando 3 e 4 divergem | decisão com justificativa |
| 6 | `@general` + skill `psio-diagnostico-iterativo` | acionado após 2 conflitos/voltas sem progresso | hipótese de causa raiz + pivô |
| 7 | Orchestrator | reconcilia resumos, atualiza mapa/state, roda audit | estado + `LoopGate v1` |
| 8 | `@general` + skill `notas-revisao-tecnica` | apenas no encerramento | relatório legível final |

Regras de interação: WIP=1 por subagente; 1–2 itens independentes seriais por padrão; 3–5 em paralelo só sem arquivos em comum; todo subagente deve retornar R1-R11; resumo inválido ⇒ re-delegar **1×** e escalar. Skills acionáveis: `loop-spec` (esta spec), `clarify-requirements` (escopo ambíguo), `critica-construciva` (revisão de conflito), `psio-diagnostico-iterativo` (estagnação), `notas-revisao-tecnica` (relatório final).

## Estados de parada
- **sucesso:** `implementation-audit.py --json` retorna `exit 0` **e** `open_gaps == 0` **e** `LoopGate v1: OK (G1–G4)` no state com evidência verificável.
- **sem-progresso:** 2 voltas consecutivas sem **redução** de `open_gaps`. Ganho mensurável = queda do inteiro `open_gaps` em relação ao baseline da última melhoria.
- **bloqueado:** audit ausente/com erro; aprovação Classe C pendente; runtime indisponível; conflito sem desempate possível.
- **esgotado:** `iteracao_atual >= teto_voltas` (12) ou teto de custo. **Erro, timeout ou teto estourado NUNCA é sucesso.**

## Guardrails
- Teto de voltas: 12.
- Aprovação humana antes de: promover gate; mudar SoT com `--update`; commit/push/publicação; ação destrutiva.
- Uma fatia por volta; nunca declarar sucesso sem check e sem `LoopGate v1: OK`.
- Audit read-only e **não editável após a primeira execução** (anti-reward-hacking): mudar fórmula/critério exige decisão em `decisoes_recentes` e aprovação quando alterar a definição de sucesso.
- `runtime_only` restrito a `tools`/`subagentes`; `documentado_sem_codigo` e `nao_implementado` exigem busca negativa registrada.
- Verificador independente não vê o raciocínio do gerador; nenhum `implementado_*` sem revisor registrado.
- Não registrar segredos/tokens no state ou no log; timeouts 10s/60s/300s; orçamento de contexto C3 (teto conservador 8192, leitura por janelas).
- Não commitar/pushar durante o loop sem autorização explícita.

## Memória / estado
- Caminho: `docs/loops/.state/mapeamento-implementacao-real.state.json` (state primário).
- Log legível: `docs/loops/mapeamento-implementacao-real-evidence.md`.
- Campos mínimos: `iteracao_atual`, `baseline`, `open_gaps`, `ultimo_check_resumo`, `sem_progresso_count`, `decisoes_recentes`, `loopgate`.
- `loopgate` no formato canônico de §5.2: `LoopGate v1: <OK|FAIL> (G1–G4) — evidencia_minima_ref: loop-spec-conventions.md#5@1.0 — evidencia: <refs> — acao: <n/a ou ação>`.

## Por que funciona
- **Check estrutural externo** valida paths, linhas e símbolos: impede fechar item com citação inventada.
- **Gerador ≠ avaliador** com contexto assimétrico reduz autoengano e confirmação mútua.
- **`open_gaps` inteiro** torna o progresso medível e detecta estagnação.
- **`runtime_only` restrito** impede rotular artefato do repo como “runtime”.
- **Estado bloqueado até o audit existir** evita sucesso por ausência de evidência.
- **Reuso do conjunto canônico** do `functional-map-audit` impede drift entre existência e implementação.

## Como acionar
### Voltas guiadas (Orchestrator, OpenCode)
O Orchestrator conduz voltas sequenciais seguindo “Passos da volta” + “Protocolo de interação multiagente”, registrando evidência a cada volta e parando apenas nos estados acima. Não há comando `/goal` obrigatório; o controle é este documento.

Prompt modelo por volta (adaptar):
> “Volta do loop `mapeamento-implementacao-real`. Leia o estado em `docs/loops/.state/mapeamento-implementacao-real.state.json`. Se `scripts/implementation-audit.py` não existir, crie-o na volta 1 com `docs/IMPLEMENTATION_MAP.md` e testes. Selecione a fatia com mais `nao_classificado`. Rode o protocolo multiagente (explore → core-analyst → quality-analyst → desempate se preciso). Atualize o mapa só com alegações verificadas. Rode `python3 scripts/implementation-audit.py --json`. Registre evidência e `LoopGate v1` no state. Se `open_gaps == 0`, declare sucesso; se `sem_progresso_count >= 2`, sem-progresso. Respeite o teto de 12 voltas.”

### Ralph (fase 2)
Não disponível nesta fase. Requer `scripts/ralph-loop/` portável e `references/ralph-executor-policy.md`; até lá, apenas voltas guiadas ou execução manual documentada. (Decisão de adiar Ralph registrada na rodada de esclarecimento de 2026-12-05.)

## Evidência e registro
- Por volta, no **state primário**: comando, resumo do JSON (`open_gaps`, `invalid_evidence`, `unresolved_conflicts`), decisão (manter/reverter), timestamp e `LoopGate v1`.
- No log legível: uma entrada por volta com `cmd`, `exit`, `open_gaps` antes/depois, itens reclassificados e subagentes usados.
- No relatório final: via `file://`; não duplicar o `LoopGate v1` como verdade fora do state.

## Métrica de saúde
- Fórmula: `itens_classificados_validados / voltas_executadas` (quanto maior, melhor; alvo: `open_gaps == 0` dentro de 12 voltas).
- Registrar também: distribuição por status, conflitos resolvidos, voltas com reversão e `sem_progresso_count` máximo.
- `[PREMISSA]` Defaults da Fase 1 (entrevista): `question` foi resolvido nas decisões recentes do mantenedor (teto 8192, Ralph adiado); `teto_voltas: 12` é estimativa inicial ajustável; check = `implementation-audit.py`; memória em disco; acionamento `in_session_guided`.
