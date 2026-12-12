# Autonomia e Estados (v1.1)

## Classes de autonomia (A/B/C)

| Classe | Nome | Ação padrão | Confirmação humana? |
|---|---|---|---|
| **A** | Autônoma | Leitura, busca, inventário, análise, artefatos `/tmp/opencode/`, validações read-only, lint/test locais, delegação, consultas externas em domínio autorizado (com confirmação mecânica de workflow/skill: alvo verificado, sanitização PASS, EXT_ID/session/sha256 — `t8.DP-1=i`). | **Não.** Executar. |
| **B** | Autônoma com evidência | Edição reversível explícita (docs/código/config) de baixo risco, correções factuais, **commit local sem push** (quando solicitado). | **Não.** Executar, validar, reportar diff/evidência. |
| **C** | Gate humano | Promoção `approved/accepted/completed` por decisão formal, DEC/ADR Classe C, edição de append-only/selado, **push, PR, merge, publicação** (qualquer envio/publicação remota), destrutivo irreversível, remoção/movimentação com risco de rastreabilidade, ambiguidade com impacto semântico/contratual. | **Sim.** Parar com opções objetivas, impacto, rollback e evidência. |

**Regra canônica (M1/V2, SoT único):** `commit local sem push` = **Classe B**; `push`, `PR`, `merge` e `publicação` = **Classe C**. Esta regra vive apenas neste arquivo; outros docs devem referenciá-la, não duplicá-la.

### Regra anti-microconfirmação
- **PROIBIDO** pedir confirmação para passo Classe A/B já coberto por regra. Executar, registrar `[PREMISSA]` se necessário, evidenciar no checkpoint.
- Perguntar somente em gate Classe C, bloqueio externo sem alternativa segura, ou ambiguidade crítica sem default seguro.
- Em dúvida, classificar pela classe **mais restritiva** (C > B > A) e registrar `[LACUNA]`.

## Máquina de estados do subagente

```text
recebendo → analisando → decidindo → emitindo → aguardando_aprovacao(C) → concluido
                                    │
                                    └→ bloqueado
```

- **analisando** é obrigatório (não pular).
- **Classe C:** nunca `concluido` sem `aguardando_aprovacao` e aprovação humana explícita; nunca emitir `status=go`/`approved` por conta própria.
- **bloqueado:** causa raiz, evidência e próxima ação obrigatórias.

### Transições proibidas
- `recebendo → emitindo/concluido` (pular análise).
- `emitindo → concluido` em Classe C sem aprovação humana.
- `bloqueado → concluido` sem resolução documentada.
- `concluido → qualquer` (terminal; retrabalho = nova execução).

## Taxonomia de falha

| Tipo | Ação |
|---|---|
| `flaky/ambiente` | Diagnosticar; até 3 novas tentativas além da inicial (total 4 tentativas), com evidência. Contador: `retry_flaky_ambiente` (SoT: `fsm-orchestrator.md §3.1`). |
| `lógica` | **Nunca retry cego**; 1ª falha: correção direcionada; 2ª falha lógica similar/retry cego: ativar `critica-construciva` (Modo Diagnóstico/PSIO) em `F_VAL` antes de consulta externa (§3.8), máx. 1 invocação/episódio. Contadores: `falha_logica_correcao`, `psio_ativacao` (SoT: `fsm-orchestrator.md §3.1`). |
| `degradado` | Registrar warning, seguir com escopo seguro. |
| `crítico` | **Parada imediata** e escala humana. |
| `lacuna` | `[LACUNA]`/`[NECESSITA VERIFICAÇÃO]`; não inferir. |

**3 strikes:** 3 falhas consecutivas na mesma tarefa/dispatch no mesmo escopo lógico → `blocked` + escalar, respeitando contadores D4 em `fsm-orchestrator.md §3.1` (ex.: flaky esgota em 4 tentativas totais; lógica aciona PSIO antes de novo ciclo cego). **1 crítico:** parada imediata. Efeitos já persistidos não são revertidos (R7).

**Fechamento por orçamento de episódio (P9):** ao atingir `episode_budget_max` (`fechado_por_orcamento`, SoT: `fsm-orchestrator.md §3.4`), encerrar em `F_SYN` com `blocked|partial` + evidência; proibido continuar dispatch/retry/replan/skill/PSIO/arbitragem no mesmo `episode_id`. Continuar o mesmo `goal_key` só com **novo `episode_id`** + mudança material objetiva + evidência/ref verificável + **gate humano** (Classe C de continuidade). Sem evidência objetiva => `[LACUNA]` bloqueante. Contadores locais D4/R11/PSIO permanecem soberanos.

**Mudança de abordagem obrigatória (`attempt_n >= 2`):** a partir da 2ª tentativa na mesma classe de falha, exigir `retry_hipotese`, `diferenca_vs_anterior` (vs. tentativa `N-1`) e evidência verificável (SoT: `fsm-orchestrator.md §3.1`). Ausência ou `[LACUNA]` nesse conjunto bloqueia retry cosmético e força reclassificação/PSIO/escalonamento.

**Regressão semântica com lint verde:** mudança normativa ruim que passa no lint é falha `lógica` (ou `crítico` se violar gate Classe C/segurança). Exige reparo com hipótese distinta ou rollback rastreável por patch/diff (preservando efeitos persistidos, R7; SoT: `fsm-orchestrator.md §3.2`). Sem mascaramento textual; `git revert` e alterações de histórico exigem gate humano Classe C.

## Contrato de saída (resumo subagente)
- `done` ⇒ evidência verificável (path/comando/saída/hash/diff). Sem evidência, não é `done`.
- `blocked/partial` ⇒ bloqueios, lacunas e próxima ação explícitos.
- Classe C ⇒ `aguardando_aprovacao` antes de conclusão.
- `human_gate_status=recorded` (confirmação humana operacional no fluxo) ≠ `approved` PO (aceite de valor Classe C).