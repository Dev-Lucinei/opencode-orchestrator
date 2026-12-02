# Handoff entre Gestores (v1.0)

Contratos de passagem de bastão entre gerente-projeto (PM), gerente-produto (PO) e tech-lead (TL). Todo handoff é uma entrega de informação verificável — não uma conversa.

## Payloads obrigatórios por direção

### gerente-projeto → gerente-produto
- Impacto de prazo/custo sobre escopo (triângulo-de-ferro) e data-alvo revisada.
- Trade-off explícito assumido e o que foi descartado.
- Registro de change request (id, escopo afetado, motivo).
- Riscos com probabilidade × impacto e mitigação.

### gerente-produto → gerente-projeto
- Backlog priorizado (WSJF ou MoSCoW) com critério declarado.
- Escopo Must/Should/Could/Won't explícito (ou exceção justificada).
- Critérios de aceite (Given/When/Then) dos itens liberados.
- Decisão de valor: aceite, rejeição ou pendência com rationale.

### gerente-produto → tech-lead
- Prioridade e valor de negócio do item liberado.
- Critério de aceite mensurável (INVEST / Given/When/Then).
- Critério de priorização usado (WSJF/MoSCoW).
- Restrições de prazo declaradas pelo gerente-projeto, se houver.

### tech-lead → gerente-produto
- Viabilidade técnica e riscos de qualidade/arquitetura.
- Dívida técnica gerada ou paga (com dados medidos, se houver).
- Trade-off técnico assumido e alternativas descartadas.
- Estimativa PERT com buffer explícito; `[PREMISSA]` se ausente.

### tech-lead → gerente-projeto
- Estimativa de esforço (PERT com buffer) e dependências do caminho crítico.
- Capacidade/capacity técnica e restrições de CI/CD.
- Riscos técnicos com mitigação e dono sugerido.
- Dívida técnica que bloqueia prazo, se houver.

### gerente-projeto → tech-lead
- Cronograma-alvo e marcos; dependências resolvidas ou não.
- Escopo contratado (Must do MoSCoW) e trade-offs aprovados.
- Stakeholders e janela de entrega.
- Mudanças de escopo aprovadas via change control.

## Regra de ouro

Handoff incompleto (qualquer campo obrigatório da direção ausente ou não verificável) ⇒ o destinatário emite `status=blocked` com `[LACUNA]` nomeando o campo faltante e a próxima ação recomendada ("completar handoff X → Y com o campo Z"). NUNCA prosseguir com pressuposto silencioso.

## Protocolo de divergência

1. **Registro**: o emissor registra a posição com `decision_id` + evidência (caminho de arquivo, comando e saída, ou medição).
2. **Contestação**: o destinatário contesta com o mesmo `decision_id` + contra-evidência. Discordar sem evidência não suspende a decisão.
3. **Reconciliação pelo orchestrator**: o orchestrator lê o log de decisões e os documentos vigentes do projeto-alvo, e reconcilia as posições. O orchestrator pode despachar `arbiter` para produzir placar/recomendação rastreável; a decisão humana final permanece explícita e registrada. A reconciliação é registrada com o `decision_id` original.
4. **Escala ao humano**: se a divergência persistir após 1 ciclo de reconciliação, escalar ao humano. A decisão humana prevalece e é registrada com novo `decision_id` referenciando o anterior.

## Interação com os outros contratos

- Todo handoff carrega o Resumo do Subagente (`$OPENCODE_HOME/references/contrato-resumo-subagentes.md`).
- Quem emite o handoff declara sua classe de autonomia (`$OPENCODE_HOME/references/autonomia-e-estados.md`); handoff que envolve aceite (`approved`) ou mudança de arquitetura aprovada é Classe C e aguarda aprovação humana.
