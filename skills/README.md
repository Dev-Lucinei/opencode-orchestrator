# Skills (S3) — Provenance

Este diretório contém as skills versionadas diretamente no repositório (decisão S3 parcial). 

> **Regra:** nenhuma skill é publicada em push público sem linha completa (`origem`, `licença`, `ação`, `evidência` confirmados; sem `[LACUNA]` em licença para ação `incluir`).

## Matriz de Provenance (Anexo B do plano)

| Skill | Origem observada | Licença | Ação | Evidência | Status |
|---|---|---|---|---|---|
| `critica-construciva` | local em `$AGENTS_SKILLS_HOME/` (sem git próprio observado) | MIT (declarada pelo mantenedor) | incluir | inspeção filesystem 2026-11-29; autoria declarada pelo mantenedor 2026-11-29 | pronta (provenance declarada) |
| `external-agent-consultation` | presente em `agents-ecosystem` (`https://github.com/Dev-Lucinei/agents-ecosystem.git`) | MIT (declarada pelo mantenedor) | incluir | git toplevel remoto observado 2026-11-29; autoria declarada pelo mantenedor 2026-11-29 | pronta (provenance declarada) |
| `grill-me` | local em `$AGENTS_SKILLS_HOME/` (sem git próprio observado) | N/A para publicação (não incluir) | **excluir do repo público** | inspeção filesystem 2026-11-29; inspiração declarada em repos de Matt Pocock; decisão do mantenedor 2026-11-29: não publicar | excluída |
| `kimi-webbridge` | presente em `agents-ecosystem` (`https://github.com/Dev-Lucinei/agents-ecosystem.git`) | MIT (declarada pelo mantenedor) | incluir | git toplevel remoto observado 2026-11-29; autoria declarada pelo mantenedor 2026-11-29 | pronta (provenance declarada) |
| `knowledge-graph-extractor` | local em `$AGENTS_SKILLS_HOME/` (sem git próprio observado) | MIT (declarada pelo mantenedor) | incluir | inspeção filesystem 2026-11-29; autoria declarada pelo mantenedor 2026-11-29 | pronta (provenance declarada) |
| `monitor-opencode` | presente em `agents-ecosystem` (`https://github.com/Dev-Lucinei/agents-ecosystem.git`) | MIT (declarada pelo mantenedor) | incluir | git toplevel remoto observado 2026-11-29; autoria declarada pelo mantenedor 2026-11-29 | pronta (provenance declarada) |
| `notas-revisao-tecnica` | local em `$AGENTS_SKILLS_HOME/` (sem git próprio observado) | MIT (declarada pelo mantenedor) | incluir | inspeção filesystem 2026-11-29; autoria declarada pelo mantenedor 2026-11-29 | pronta (provenance declarada) |
| `psio-diagnostico-iterativo` | local em `$AGENTS_SKILLS_HOME/` (sem git próprio observado) | MIT (declarada pelo mantenedor) | incluir | inspeção filesystem 2026-11-29; autoria declarada pelo mantenedor 2026-11-29 | pronta (provenance declarada) |
| `writing-for-agents` | local em `$AGENTS_SKILLS_HOME/` (sem git próprio observado) | N/A para publicação (não incluir) | **excluir do repo público** | inspeção filesystem 2026-11-29; inspiração declarada em repos de Matt Pocock; decisão do mantenedor 2026-11-29: não publicar | excluída |

## Notas

- As skills `grill-me` e `writing-for-agents` estão **excluídas** por decisão do mantenedor e **não devem** ser copiadas para `skills/`, referenciadas como empacotadas, nem incluídas em manifesto/instalador público.
- Conteúdo das skills `external-agent-consultation`, `kimi-webbridge` e `monitor-opencode` restaurado da fonte autoritativa `$AGENTS_SKILLS_HOME_FALLBACK/` em 2026-11-29 (F2; excluídos `*.backup`, `__pycache__/`, `*.pyc`, artefatos temporários).
- Fonte da matriz: `plan/integracao-repo-portatil-orchestrator/implementation-plan.md (referência de planejamento local)`, Anexo B.
