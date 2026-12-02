# Exemplo mínimo preenchido — loop de cobertura (referência)

Este exemplo ilustra o preenchimento do template em `loop-spec-template.md` (valores ilustrativos). Não execute comandos sem adaptar ao projeto.

## Trecho de frontmatter (exemplo)

```yaml
nome: "Cobertura de testes do módulo auth"
slug: "cobertura-auth"
categoria: "Cobertura"
gatilho: "manual"
versao: "0.1.0"
executor_preferido: "in_session_guided"
executor_futuro: "nao_planejado"
sem_progresso_n: 2
caminho_estado: "docs/loops/.state/cobertura-auth.state.md"
teto_voltas: 15
aprovacao_humana_antes:
  - "alteracoes em CI sem revisao"
```

## Verificação (exemplo)
- **Check:** `npm test -- --coverage --testPathPattern=auth`
- **Pronto =** saída indica 0 falhas e cobertura da pasta `src/auth` >= 90% (conforme relatório impresso no log).

## Evidência e registro (exemplo por volta)
- Volta 1: comando rodado, trecho do resumo de cobertura colado em `docs/loops/.state/cobertura-auth.state.md` (seção “volta 1”), decisão `manter` (cobertura 72% → 78%).
- Volta 2: comando rodado, resumo colado, decisão `reverter` (regressão em outro teste) — `sem_progresso_count` ajustado conforme regra do doc.

## Métrica de saúde (exemplo)
`mudancas_aceitas / voltas_executadas` (ex.: 3/10). Registrar também voltas revertidas e motivo de parada.
