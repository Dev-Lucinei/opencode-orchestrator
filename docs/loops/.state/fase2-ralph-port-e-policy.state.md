# Estado: fase2-ralph-port-e-policy (voltas guiadas)

- iteracao_atual: 4
- baseline_resumo: |
  - Repo: /home/lucinei/projetos/opencode-orchestrator
  - Origem: /home/lucinei/projetos/agents-ecosystem/tools/ralph-loop/ (setup-ralph-loop.sh, stop-hook.sh)
  - Fase 2: scripts/ralph-loop/ + references/ralph-executor-policy.md + loop spec/state (voltas guiadas)
- ultimo_check_resumo: |
  Fechamento dos gaps (2026-12-02):
  - Gap 1 (evidência Pronto= no state): registrado test -f/-x setup+stop; `shellcheck -x scripts/ralph-loop/setup-ralph-loop.sh scripts/ralph-loop/stop-hook.sh` sem saída exit 0; `python3 scripts/lint_prompts.py --root . --verbose` erros=0 (avisos R07 de outros arquivos). Seções mínimas da policy confirmadas.
  - Gap 2 (doc drift loop): `docs/loops/fase2-ralph-port-e-policy-loop.md` atualizado para refletir `make shellcheck` cobrindo `scripts/ralph-loop/*.sh`.
  - Gap 3 (stop-hook perl): aprovado pelo usuário; `scripts/ralph-loop/stop-hook.sh` agora checa `perl` antes de extrair `<promise>` e avisa em stderr se ausente (sem remover estado). Validação: `shellcheck -x` nos dois scripts OK; `lint_prompts.py` erros=0.
  - Fronteira: `stop-hook.sh`/contrato Claude Code não operacional como automação garantida no Orchestrator (referência até integração formal).
- sem_progresso_count: 0
- decisoes_recentes:
  - "Volta 1–2 concluídas (port + policy)."
  - "Gaps 1–2 fechados e registrados (2026-12-02)."
  - "Gap 3 fechado com aprovação explícita (2026-12-02): stop-hook checa perl antes de promise."
- aprovacoes_humanas:
  - "2026-12-02: aprovação Volta 1."
  - "2026-12-02: aprovação Volta 2."
  - "2026-12-02: aprovação para editar stop-hook.sh checando perl."
- arquivos_tocados:
  - "scripts/ralph-loop/setup-ralph-loop.sh"
  - "scripts/ralph-loop/stop-hook.sh (ajuste perl check, 2026-12-02)"
  - "references/ralph-executor-policy.md"
  - "docs/loops/fase2-ralph-port-e-policy-loop.md (doc drift, 2026-12-02)"
  - "docs/loops/.state/fase2-ralph-port-e-policy.state.md (atualizado, 2026-12-02)"
- proxima_acao_sugerida: "Fase 2 fechada (sucesso) com evidências no state e fronteira de runtime registrada. Próximos passos opcionais (fora desta fase): (a) commitar alterações da Fase 2, (b) planejar integração/adaptação real do stop-hook para OpenCode se automação futura for desejada (com checklist della policy §7)."

## LoopGate v1 (piloto D1 — exemplo)
- LoopGate v1: OK (G1–G4) — evidencia_minima_ref: loop-spec-conventions.md#5@1.0 — evidencia: "state#ultimo_check_resumo (2026-12-02): test -f/-x setup+stop; shellcheck -x scripts/ralph-loop/{setup-ralph-loop.sh,stop-hook.sh} exit 0; python3 scripts/lint_prompts.py --root . --verbose erros=0 (avisos R07 em outros arquivos). Frontiera runtime registrada em ralph-executor-policy.md §6/estado." — acao: n/a

