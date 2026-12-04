# ADR-001 — Modo de instalação estável/snapshot (GAP-06)

- **Status:** Proposta (sem aprovação humana inferida)
- **Data:** 2026-12-04
- **Decisores:** mantenedor (pendente)
- **Escopo:** design/decisão de arquitetura; **sem implementação de código neste ADR**

## Contexto

O instalador atual (`install/install.sh`) opera em modo **dev/symlink-based**: cria symlinks para `references/` e `scripts/`, mantém `$OPENCODE_HOME/agent/` como diretório real com symlinks individuais para agentes `*.md` do topo do repo, e mantém `$AGENTS_SKILLS_HOME/` como diretório real com symlinks individuais para skills empacotadas, preservando entradas locais. O fluxo suporta `--force` com backup em `/tmp/opencode/install-backup-<ts>/` e `--install-template` opcional; `install/uninstall.sh` remove apenas artefatos gerenciados que apontam para o repo. O contrato atual está documentado em [`../PORTABILITY.md`](../PORTABILITY.md) e [`../RUNBOOK_ROLLOUT_ROLLBACK.md`](../RUNBOOK_ROLLOUT_ROLLBACK.md).

Limitações do modo atual para uso mais previsível/portável: alterações no repo de origem refletem imediatamente no runtime (útil em dev, menos previsível em uso estável); não há conceito explícito de versão/snapshot ativo, diagnóstico de drift/modo, nem rollback para um estado release conhecido. O backlog W5-min registra GAP-06 como item adiado: “modo install estável/snapshot/`--status` (W6a; exige ADR antes de código)”.

## Decisão proposta

### 1) Modos de instalação

- **`dev` (default, comportamento atual preservado)** `[PREMISSA]`: mantém layout symlink-based atual, sem mudança de default.
- **`stable` (snapshot/release)** `[PREMISSA]`: instala uma cópia/snapshot versionado e imutável para uso previsível; runtime aponta para snapshot ativo.

O instalador deve aceitar seleção explícita de modo (ex.: `--mode dev|stable` ou flag equivalente) `[PREMISSA]`; sem flag, assume `dev`.

### 2) Origem do snapshot

**[LACUNA]** Origem canônica não decidida. Candidatos: tag git assinada, tarball de release GitHub, artefato local gerado por script, ou pacote com manifesto. Antes de implementar, definir:

- Contrato de origem aceito pelo instalador (ex.: `--source <tag|tarball|dir>` ou resolução por release).
- Verificação de integridade/autenticidade (hash SHA-256 obrigatório `[PREMISSA]`; assinatura/verificação criptográfica `[LACUNA]`).
- Política de compatibilidade de versão e suporte a offline/local.

### 3) Contrato de manifesto do snapshot

O modo `stable` deve exigir manifesto rastreável `[PREMISSA]`, com campos mínimos propostos:

| Campo | Obrigatório | Observação |
|---|---:|---|
| `schema_version` | sim | versão do contrato do manifesto |
| `snapshot_id` | sim | identificador único (ex.: tag/semver+hash) |
| `source_type` | sim | `git-tag`, `tarball`, `local-dir` etc. `[LACUNA]` enum final |
| `source_ref` | sim | tag/URL/path conforme origem |
| `created_at` | sim | timestamp ISO-8601 |
| `sha256` / checksums | sim | integridade dos artefatos copiados |
| `files` ou `content_hash` | sim | cobertura do snapshot instalado |
| `install_mode` | sim | `stable` |

Formato (JSON/YAML) e localização canônica `[LACUNA]`.

### 4) Layout `stable`

- **[PREMISSA]** Armazenar snapshots em diretório versionado sob `$OPENCODE_HOME/.snapshots/<snapshot_id>/` (ou equivalente documentado), com metadados/manifesto do snapshot.
- **[PREMISSA]** Manter ponteiros/symlinks de runtime (`$OPENCODE_HOME/references`, `$OPENCODE_HOME/scripts`, `$OPENCODE_HOME/agent/*`, `$AGENTS_SKILLS_HOME/<skills empacotadas>`) apontando para o **snapshot ativo**, não para o repo de trabalho.
- Preservar entradas locais em `$OPENCODE_HOME/agent/` e `$AGENTS_SKILLS_HOME/` conforme contrato atual.
- Registrar estado ativo em arquivo de estado de instalação (ex.: `$OPENCODE_HOME/.install-state.json`) `[PREMISSA]` para suportar `--status` e rollback.

### 5) `--status` (read-only)

Propor comando/flag `--status` (ou subcomando equivalente) `[PREMISSA]` com comportamento read-only:

- Reportar: modo (`dev|stable|unknown`), origem/repo/snapshot ativo, versão/snapshot_id, paths resolvidos, estado de symlinks/targets, drift detectável (target fora do esperado), backup mais recente conhecido (se rastreável), `core.hooksPath` relevante quando aplicável.
- Saída legível por humano e, opcionalmente, formato machine-readable (`--json`) `[LACUNA]`.
- Exit code determinístico: `0` ok, `!=0` para erro/drift crítico conforme contrato a definir `[LACUNA]`.
- Não modifica estado, não cria backups, não reescreve symlinks.

### 6) Rollback e compatibilidade

- Rollback `stable -> stable` anterior: reinstalar/reativar snapshot anterior usando install-state/manifesto `[PREMISSA]`.
- Rollback `stable -> dev`: permitido com reinstalação em modo `dev` apontando para repo, preservando guardas atuais `[PREMISSA]`.
- `--force` e backups em `/tmp/opencode/install-backup-<ts>/` permanecem compatíveis; não destruir conteúdo real silenciosamente.
- `uninstall.sh` deve permanecer compatível com layouts legados e novos, removendo apenas artefatos gerenciados; comportamento para snapshots versionados (preservar ou remover sob flag explícita) `[LACUNA]`.
- Migração dev<->stable deve ser idempotente e coberta por smoke em sandbox `/tmp`.

## Consequências

### Positivas

- Maior previsibilidade/reprodutibilidade para usuários que não querem runtime acoplado ao working tree.
- Base para diagnóstico operacional (`--status`) e rollback controlado.
- Separa claramente uso de desenvolvimento (symlink vivo) de uso estável (snapshot).

### Negativas / custos

- Aumenta complexidade do instalador/desinstalador e da matriz de testes.
- Exige definição de origem/release e política de integridade.
- Pode introduzir drift de documentação se matriz de modos não for mantida como fonte canônica.

## Riscos e mitigações

| Risco | Impacto | Mitigação proposta |
|---|---|---|
| Origem de snapshot ambígua/insegura | Instalação não confiável | [LACUNA] decidir origem canônica; exigir SHA-256 no manifesto; avaliar assinatura |
| Rollback incompleto | Runtime inconsistente | install-state transacional/atômico por etapas `[PREMISSA]`; smoke de rollback |
| Conflito com entradas locais | Perda de customização do usuário | preservar entradas locais; nunca remover dir real compartilhado; backups com `--force` |
| `--status` vira “meio instalador” | Mudança de estado acidental | contrato read-only explícito; testes de não-mutação |
| Custo de manutenção de dois modos | Drift entre dev/stable | matriz de compatibilidade em docs + smoke cobrindo ambos + gate em CI quando implementado |

## Lacunas / decisões pendentes

- **[LACUNA]** Origem canônica do snapshot/release: tag git, tarball GitHub Release, artefato assinado, ou outro.
- **[LACUNA]** Formato/localização do manifesto e do install-state; enum `source_type`.
- **[LACUNA]** Política de verificação criptográfica/assinatura e confiança de chave.
- **[LACUNA]** Política de atualização automática (provavelmente fora de escopo inicial).
- **[LACUNA]** Contrato de exit codes e saída `--json` do `--status`.
- **[LACUNA]** Comportamento de `uninstall` sobre snapshots armazenados (preservar por padrão vs. `--purge-snapshots`).
- **[LACUNA]** Branch protection/Classe C para publicação de release artefatos/remotos (ver governança de publicação).

## Plano de implementação futuro (fora deste ADR)

- **W6a — Design detalhado:** fechar lacunas acima; especificar CLI, manifesto, install-state, matriz de migração e casos de teste.
- **W6b — Implementar `--status`:** modo read-only, diagnóstico determinístico, sem mutação; testes/smoke.
- **W6c — Implementar `stable` + rollback + smoke:** snapshot/versionamento, ativação, rollback dev<->stable, atualização de `install.sh`/`uninstall.sh`/docs/smoke.

Nenhum item acima é implementado por este ADR.

## Referências

- [Instalador atual](../../install/install.sh)
- [Desinstalador atual](../../install/uninstall.sh)
- [Contrato de portabilidade](../PORTABILITY.md)
- [Runbook de rollout/rollback/smoke](../RUNBOOK_ROLLOUT_ROLLBACK.md)
- [Backlog W5-min anti-drift (GAP-06)](../BACKLOG_W5_MIN_ANTI_DRIFT.md)
- [AGENTS.md do repo](../../AGENTS.md)
- [Arquitetura do ecossistema](../ARCHITECTURE.md)
