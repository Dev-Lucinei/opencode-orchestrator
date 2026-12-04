# Work Item Trace v1 (Template S6 — extensão compatível DP-4)

> Template piloto. Não altera SoTs canônicos. Use refs tipadas (`tipo:valor`) conforme `references/evidencia-tipificada.md`.

## Como usar

1. Copie este template para um arquivo JSON `*.work-item-trace.v1.json` (recomendado para validação) ou preencha como doc piloto.
2. Preencha campos com evidência verificável; use `[LACUNA]` quando incerto.
3. Valide (quando aplicável): `python3 scripts/validate-contract-schemas.py --type work-item-trace --input <arquivo.json>`.
4. Não promova a gate bloqueante sem evidência de baixo ruído e decisão explícita.

## Template JSON (copiar/ajustar)

```json
{
  "schema_version": "work-item-trace.v1",
  "trace_id": "trace-<slug>-v1",
  "work_item": {
    "id": "S<n>-<slug>",
    "title": "<título>",
    "type": "slice",
    "source_refs": [
      { "kind": "doc", "value": "docs/proposals/...", "label": "proposta" }
    ]
  },
  "flow": {
    "name": "<nome do fluxo>",
    "entrypoint": "<pedido/gatilho>",
    "objective": "<objetivo verificável>"
  },
  "classification": {
    "normative": "Normativo|[LACUNA] (descreva base SoT)",
    "verifiable": "Verificável|[LACUNA] (script/teste/comando)",
    "runtime_enforced": "[LACUNA runtime]|Runtime-enforced (evidência)"
  },
  "steps": [
    {
      "id": "S1",
      "name": "<passo>",
      "status": "done",
      "actor": "<agente/script>",
      "inputs": [{ "kind": "doc", "value": "..." }],
      "outputs": [{ "kind": "file", "value": "..." }],
      "evidence_refs": [{ "kind": "cmd", "value": "python3 -m pytest -q", "verified": "local" }],
      "notes": "[LACUNA] se necessário"
    }
  ],
  "summary": {
    "status": "done",
    "outcome": "<resultado objetivo>",
    "evidence_refs": [{ "kind": "file", "value": "..." }],
    "dp4_summary_ref": { "kind": "artifact", "value": "<path ou [LACUNA]>" },
    "limitations": ["[LACUNA processual] ..."]
  },
  "refs": {
    "typed_evidence_spec": { "kind": "file", "value": "references/evidencia-tipificada.md" },
    "dp4_contract": { "kind": "file", "value": "references/contrato-resumo-subagentes.md" },
    "related": []
  }
}
```

## Checklist mínimo

- [ ] `schema_version` = `work-item-trace.v1`
- [ ] Pelo menos 1 step com `evidence_refs`
- [ ] `summary.evidence_refs` não vazio
- [ ] Classificação Normativo/Verificável/Runtime-enforced preenchida (ou `[LACUNA]`)
- [ ] Refs tipadas no formato `tipo:valor`
- [ ] Sem segredos/PII/payload sensível
- [ ] DP-4 referenciado; trace não altera DP-4