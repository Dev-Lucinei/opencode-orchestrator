<!-- Título do PR: [CODINOME] tipo(escopo): resumo — ex.: [REMOTO] fix(f4): correções P0/P1 -->
<!-- Abra como DRAFT. Só tire do draft com CI verde, threads resolvidas e veredito válido para o head atual. Merge é Classe C do mantenedor. -->

## Issue / contrato

Closes #
Contrato F_SYN: <!-- link ou "na issue" -->

## Resumo

<!-- O que muda e por quê, em poucas linhas. -->

## Escopo

- Arquivos alterados (conferir contra a allowlist do contrato): <!-- lista -->
- Fora de escopo (não feito de propósito):

## Evidência

<!-- Comandos executados, exit codes, contagens E nomes de falhos/skipped. "Testes passam" sem número não é evidência. Não colar segredos/tokens/logs sensíveis. -->

```
$ <comando de teste>
<resultado: N passed, M failed (nomes), K skipped (nomes), exit code>
```

- Checks obrigatórios no head atual: `secret-scan` ☐ verde · `p0-contracts` ☐ verde
- Head auditado: `<sha curto>` · Base: `master @ <sha curto>`

## Critérios de aceite

<!-- Copiar os critérios numerados do contrato e marcar um a um, com a evidência de cada. -->

- [ ] 1.
- [ ] 2.

## Lacunas e ressalvas

<!-- O que não foi provado, não foi feito ou ficou para depois. Declarar é obrigatório; esconder é defeito. -->

## Stop de publicação

- [ ] Sem push/PR/comentário além do autorizado no contrato
- [ ] Nenhum segredo/token/log sensível em código, fixture, log ou comentário
- [ ] Proibido `--no-verify`; gates/hooks respeitados
- [ ] Quem executou não é quem audita; merge aguarda decisão Classe C do mantenedor
