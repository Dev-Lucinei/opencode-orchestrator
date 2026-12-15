---
name: Bug
about: Comportamento incorreto reproduzível
title: "[CODINOME] fix(escopo): resumo do bug"
labels: "tipo:fix"
assignees: ""
---

<!-- Não colar segredos, tokens, credenciais ou logs sensíveis. -->

## Comportamento observado

<!-- O que acontece, com saída/erro exato (sem segredos). -->

## Comportamento esperado

<!-- O que deveria acontecer, e por quê (contrato/spec/teste que define). -->

## Reprodução

```
$ <comando mínimo que reproduz>
<saída / exit code>
```

- Branch/head onde reproduz:
- Frequência: sempre / intermitente (condições):

## Impacto

<!-- Quem/o que é afetado; é fail-open, fail-closed, perda de dado, só ruído? -->

## Critério de correção

- [ ] Teste de regressão que falha antes e passa depois, nomeado na entrega
- [ ] Suíte afetada verde, com contagens e nomes de falhos/skipped
