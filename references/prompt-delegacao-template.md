# Template de prompt de delegação (operacional) — P1

> **Precedência (obrigatório):** este arquivo é um **guia de redação de prompt textual**. **Não substitui** os SoTs normativos: `delegacao-e-board.md §1` (campo `delegation_plan` / contrato), `contrato-missao-general.md` (quando `agent == "@general"`), `contrato-resumo-subagentes.md` (R1–R11), `autonomia-e-estados.md`, `orcamento-contexto-adaptativo.md`, `fsm-orchestrator.md`. Em conflito, prevalece o SoT indicado.

## Quando usar
- Em toda delegação a subagente que exija rastreabilidade (evidência esperada, DoD, proibições) — especialmente `@general`, tarefas C2+ ou com risco de ambiguidade.
- Em C0–C1 pode-se usar versão condensada, mas **DoD verificável** e **evidência esperada** não podem ser omitidos.

## Perfil mínimo (C0–C1)
```text
[PAPEL] Agente delegado. Não declarar “Pronto/sucesso/done” sem evidência.

[OBJETIVO]
- <1 frase>

[ESCOPO]
- Incluir: <paths/IDs/tarefas>
- Excluir: <se aplicável>

[DoD VERIFICÁVEL]
- <critério observável, ex.: comando+resultado, arquivo+linha, artefato>

[ENTREGÁVEIS]
- <lista>

[EVIDÊNCIA ESPERADA]
- <tipo:valor ou descrição verificável; ex.: cmd:..., file:...>

[PROIBIÇÕES]
- <restringir ações/paths; incluir deny list se @general>

[TIMEOUT]
- <10s|60s|300s ou valor justificado>
```

## Perfil padrão (subagente especialista)
```text
[PAPEL] Agente delegado. Não declarar “Pronto/sucesso/done” sem evidência.

[OBJETIVO]
- <1 frase>

[ESCOPO]
- Arquivos/áreas: <lista explícita>
- Fora de escopo: <lista>

[DEFINITION OF DONE (verificável)]
- <bullets com critérios observáveis: comandos, arquivos, saídas esperadas>

[ENTREGÁVEIS]
- <arquivos alterados/criados + resumo estruturado conforme contrato de resumo>

[EVIDÊNCIA ESPERADA]
- <lista: cmd:..., file:..., artifact:...>

[PROIBIÇÕES]
- <ações proibidas, paths, “não fazer push”, etc.>

[CONTEXTO/ORÇAMENTO]
- Classe/autonomia considerada: <A|B|C> (ref. autonomia-e-estados.md)
- context_budget (se aplicável): <C0–C6 ou referência>

[AUTO-CHECKLIST P1]
- [ ] Agente existe e é o destino correto (domínio).
- [ ] Escopo explícito (paths/IDs).
- [ ] DoD verificável e evidencia_esperada presentes.
- [ ] Timeout definido.
- [ ] Proibições listadas (inclui Classe C/gates se aplicável).
- [ ] Se @general: mission_contract completo (ver contrato-missao-general.md).
```

## Perfil `@general` (obrigatório quando aplicável)
Incluir além do perfil padrão:
- `skill_path` (se houver skill de apoio), `allowed_inputs`, `expected_outputs`, `forbidden_actions`, `local_validation_required`.
- Rotulagem de evidência quando houver insumo externo: `observada | derivada | externa_nao_validada | confirmada_localmente` (ver `contrato-missao-general.md`).
- Lembrete: output externo/web não é `confirmada_localmente` até validação local.

## Anti-padrões (proibidos)
- Declarar sucesso sem bloco de evidência verificável.
- Omitir DoD ou evidência esperada “porque é simples”.
- Duplicar schema JSON do `delegation_plan` como verdade paralela (o JSON é SoT estrutural em `delegacao-e-board.md §1`).
- Incluir segredos/PII em prompts enviados a agentes externos.
