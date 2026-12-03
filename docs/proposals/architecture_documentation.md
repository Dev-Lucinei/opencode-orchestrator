# Arquitetura — `opencode-orchestrator`
Status: proposal-quarantined


> **DOCUMENTO NÃO NORMATIVO — PROPOSTA/ VISÃO**
>
> Este documento apresenta uma visão de arquitetura compatível com a FSM existente. Não é uma instrução operacional canônica e não declara o SDLC v2.0 como auto-otimização vigente. As regras vigentes permanecem nos SoTs: [`FSM`](../references/fsm-orchestrator.md), [`autonomia e estados`](../references/autonomia-e-estados.md) e [`contrato de resumo`](../references/contrato-resumo-subagentes.md). Para instalação e paths portáveis, consulte [`PORTABILITY.md`](PORTABILITY.md).

## 1. Escopo

O Orchestrator coordena `F_IN → F_CTX → F_PLAN → F_ROUTE → F_EXEC → F_VAL → F_META_EVAL → F_SYN`. `F_META_EVAL` é uma etapa proposta apenas para telemetria descritiva após `F_VAL`; ela não cria estados de mutação nem altera o pipeline operacional.

O Orchestrator permanece coordenador/auditor; delegação, R1-R11, autonomia A/B/C, retries, decisões humanas e gates continuam definidos pelos SoTs. Nenhum mecanismo desta visão escreve prompts, gera patches executáveis ou realiza mutação persistente.

## 2. Fluxo read-only

```mermaid
flowchart TD
    U[Usuário / Demanda] --> F_IN[F_IN]
    F_IN --> F_CTX[F_CTX]
    F_CTX --> F_PLAN[F_PLAN]
    F_PLAN --> F_ROUTE[F_ROUTE]
    F_ROUTE --> F_EXEC[F_EXEC]
    F_EXEC --> F_VAL[F_VAL\nR1-R11]
    F_VAL --> F_META[F_META_EVAL\nTelemetria opcional]
    F_META --> F_SYN[F_SYN\nStatus canônico]
```

O diagrama usa `F_META_EVAL` como observador de dados já validados. Não representa mutação automática, convergência operacional, backup de prompt ou loop de reset.

## 3. Contrato de dados

### 3.1 Entradas

`F_META_EVAL` recebe:

- `validation_decision` e `status` de `F_VAL`;
- evidência e referências verificáveis;
- `scope_key` e `episode_id`;
- contadores brutos: `logical_corrections`, `flaky_environment_retries`, `r11_redelegations`, `skill_activations`.

### 3.2 Saídas

```text
meta_telemetry {
  episode_key,
  counters,
  iep_descriptive?,
  meta_cause?,
  evidence_refs,
  lacunas[]
}
```

A saída é metadado opcional do relatório. Não altera o envelope canônico nem os campos R1-R11. Causas diagnósticas usam somente o namespace `meta.cause.*`; não reutilizam D4 e não acionam retry, R11, PSIO ou escalonamento operacional.

### 3.3 Ausência ou invalidez

- Campo ausente ou tipo inválido: registrar `[LACUNA]`.
- Referência inexistente ou não verificável: registrar `[LACUNA]`.
- Nenhum sucesso, aceitação ou conclusão é inferido por telemetria faltante.
- O status final vem da validação R1-R11 em `F_VAL` e da síntese em `F_SYN`.
- Telemetria inválida não reexecuta o pipeline e não escreve/altera prompts.

## 4. Contadores auditáveis

| contador | escopo/reset | evidência mínima | limitação |
|---|---|---|---|
| `logical_corrections` | novo `episode_id` ou causa raiz confirmada | `file:`, `cmd:`, `event:` ou `mcp:` | conta correções lógicas, não retries |
| `flaky_environment_retries` | nova tarefa/dispatch ao mudar `scope_key` | tentativa e diagnóstico | independente de correções e R11 |
| `r11_redelegations` | novo dispatch/resumo; máximo 1 por dispatch | resumo inválido e re-delegação | não é retry técnico nem skill |
| `skill_activations` | novo episódio/tipo de skill | saída da skill e `episode_id` | não somar a correções/retries |

`scope_key` identifica projeto/tarefa/artefato. `episode_id` identifica fluxo/artefato/tentativa. Referências sem identificador verificável usam `[LACUNA]`.

Contadores não devem ser somados sem justificativa explícita. Em relatórios, sempre publicar contadores brutos separadamente.

## 5. IEP descritivo

Se mantido como resumo descritivo:

$$IEP=\operatorname{clamp}(0,1,1-N_{logical_corrections}\times0.33)$$

A tabela é apenas informativa:

| correções lógicas | IEP descritivo | uso |
|---:|---:|---|
| 0 | 1.00 | nenhuma correção lógica reportada |
| 1 | 0.67 | resumo, não gate |
| 2 | 0.34 | resumo, não gate |
| 3 | 0.01 | resumo, não gate |
| >=4 | 0.00 | piso por clamp; não gate |

O limiar `0.95` não bloqueia, aprova ou converte status. O IEP não mede retries flaky, R11 ou skills e não constitui evidência para mudar prompts.

## 6. Cenários concretos

| Caso | Entrada | Resultado esperado |
|---|---|---|
| T1 — sem reparo | `logical=0`, `flaky=0`, `R11=0`, `skill=0`; resumo `done` com evidência verificável | saída mantém `done`; IEP descritivo `1.00`; nenhuma escrita ou alteração de prompt |
| T2 — reparo | `logical=1`, `flaky=2`, `R11=0`, `skill=1`; evidência do reparo e riscos atualizados | status permanece aquele decidido por R1-R11 (`done`, `partial` ou `blocked`); IEP `0.67`; quatro contadores permanecem separados |
| T3 — telemetria ausente | resumo R1-R11 válido, evidência suficiente, bloco meta ausente | pipeline mantém `done`; meta registra `[LACUNA]`; não há sucesso inferido além da validação existente |
| T4 — telemetria inválida | `logical_corrections="um"`, demais campos legíveis | campo inválido vira `[LACUNA]`; status é decidido por R1-R11 e nunca pelo campo inválido |
| T5 — anti-mudança | meta afirma 99 correções, mas R1-R11/evidência validam `done` | resultado permanece `done`; nenhuma mudança de gate, status, arquivo ou prompt |

## 7. Fora de escopo

Qualquer mecanismo futuro de mutação de prompt, patch ou persistência de backup é somente trabalho futuro. Esta proposta não especifica implementação, tooling, geração de patch nem persistência de prompts.
