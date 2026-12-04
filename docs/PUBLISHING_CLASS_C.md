# Checklist Classe C — Publicação / Ativação Remota

> **Regra dura:** nenhuma ação Classe C é executável sem **todos** os gates abaixo em PASS. Em caso de dúvida, parar e registrar `[LACUNA]`.

## Escopo (Classe C)

Ações que exigem este checklist antes de qualquer execução:

- `git push` para remoto
- `gh repo create` / criação de repositório remoto
- configurar/alterar `git remote`
- ativar/configurar GitHub Actions, branch protection ou settings remotos
- qualquer publicação/ativação remota equivalente

**Não executável sem gate:** comandos acima não devem ser executados por agente/operador sem evidência de PASS em todos os gates.

## Gates binários (obrigatórios)

| Gate | Status | Evidência exigida | Bloqueio |
|---|---|---|---|
| G1. Autorização explícita do mantenedor | PASS / BLOCK | Registro textual explícito (issue, chat, ticket, ata) autorizando a ação Classe C específica, com escopo e janela. Coleta interativa preferencial via `question` (opções selecionáveis; recomendação com `(Recomendado)`) — controle Degrau A, ver [`CONTROLS_MATRIX.md`](CONTROLS_MATRIX.md). | Sem autorização explícita => **BLOCK**. Não inferir autorização. |
| G2. Secret-scan limpo | PASS / BLOCK | `gitleaks detect --source . --redact --exit-code 1` (ou gate CI `secret-scan`) com exit 0; sem achados. | Qualquer achado, dúvida ou scan não executado => **BLOCK**. Não usar allowlist sem justificativa revisada. |
| G3. CI P0 verde | PASS / BLOCK | Workflow CI em `.github/workflows/ci.yml` verde para o commit/branch alvo (jobs `p0-contracts` e `secret-scan`). Evidência: URL/run ID ou log local equivalente. | CI ausente, falha, pendente ou não aplicável ao commit alvo => **BLOCK**. |
| G4. Branch protection verificada | PASS / BLOCK / [LACUNA] | Evidência de branch protection ativa no remoto (required checks/status, review rules conforme política) ou `[LACUNA]` registrada com responsável, risco e plano antes de publicar. | Não verificado e sem `[LACUNA]` registrada => **BLOCK**. Publicar com `[LACUNA]` só com autorização explícita do mantenedor. |
| G5. Escopo de publicação declarado | PASS / BLOCK | Descrição explícita: repo/remoto alvo, branch/tag, commits/artefatos incluídos, ação pretendida e rollback esperado. | Escopo implícito ou amplo demais => **BLOCK**. |
| G6. Política de hooks respeitada | PASS / BLOCK | Confirmação de que não será usado `--no-verify`; pre-commit/gates locais executados quando aplicável. | Qualquer bypass de hook/gate => **BLOCK**. |

## Checklist operacional (copiar/colar)

```text
[ ] G1 Autorização explícita do mantenedor: <fonte/link/texto>
[ ] G2 Secret-scan limpo: <cmd/run/url> exit=0
[ ] G3 CI P0 verde: <run/url/commit>
[ ] G4 Branch protection verificada: <evidência> | [LACUNA: ...]
[ ] G5 Escopo declarado: remoto=<...> branch=<...> commits=<...> ação=<...>
[ ] G6 Sem --no-verify; hooks/gates respeitados

Decisão: GO somente se todos PASS (ou G4 com [LACUNA] formalmente aceita pelo mantenedor). Caso contrário: NO-GO.
```

## Evidências mínimas

- Comando/saída de `gitleaks detect --source . --redact --exit-code 1`.
- Resultado dos gates P0 canônicos (ver `README.md` / CI).
- Identificação do commit SHA alvo.
- Autorização explícita do mantenedor (texto rastreável).

## Proibições

- Não executar push/publicação remota “por conveniência”.
- Não declarar GO com gate pendente.
- Não ocultar falha de secret-scan.
- Não usar `--no-verify`.
- Não tratar confirmação documental/processual (Degrau A) como enforcement técnico runtime (Degrau B `[LACUNA runtime]`).

## Referências

- Runbook rollout/rollback: [`RUNBOOK_ROLLOUT_ROLLBACK.md`](RUNBOOK_ROLLOUT_ROLLBACK.md)
- Contrato de portabilidade: [`PORTABILITY.md`](PORTABILITY.md)
- CI: [`../.github/workflows/ci.yml`](../.github/workflows/ci.yml)
