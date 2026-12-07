---
nome: "Mapeamento funcional do opencode-orchestrator"
slug: "mapeamento-funcionalidades"
categoria: "Cobertura"
gatilho: "manual"
base_teorica: "loop iterativo guiado (Estágio S/E1) sobre cobertura funcional: inventariar e verificar cada funcionalidade (tools, skills, subagentes, comandos/flags, validadores, FSM, workflows, gates) contra código/docs reais até open_gaps = 0"
versao: "0.1.0"
executor_preferido: "in_session_guided"
executor_futuro: "ralph_shell_fase2"
sem_progresso_n: 2
caminho_estado: "docs/loops/.state/mapeamento-funcionalidades.state.json"
teto_voltas: 8
teto_custo_opcional: "até 8 voltas guiadas; sem custo financeiro externo previsto"
aprovacao_humana_antes:
  - "promoção de qualquer gate de report-only para bloqueante (CI/Makefile/pre-commit)"
  - "mudança de SoT que exija validate-sot-manifest.py --update (recalcular sha256/last_verified_at)"
  - "git commit, git push, publicação, criação de remote ou qualquer ação remota"
  - "ação destrutiva (apagar/sobrescrever arquivos, reescrever histórico, force)"
---

# Mapeamento funcional do opencode-orchestrator

## Descrição
Loop iterativo guiado que inventaria e verifica as funcionalidades do repositório por categoria — ferramentas/tools, skills empacotadas, subagentes, comandos/flags, validadores, fluxos da FSM, workflows de CI e gates — com evidência `file:`/`cmd:` por item. Cada volta fecha a fatia de maior impacto (pior primeiro) e é medida por um check externo único e determinístico que cruza o mapa contra o inventário real do repositório.

## Use quando
- For necessário saber, com evidência, o que o repositório realmente oferece versus o que está apenas documentado.
- Houver risco de drift entre inventário real (`scripts/`, `skills/`, prompts da raiz, workflows, FSM) e documentação.
- O mantenedor quiser conduzir a cobertura funcional em voltas pequenas e verificáveis, sem automação Ralph nesta fase.

## Entradas
- Repositório `opencode-orchestrator` (leitura de `AGENTS.md`, `docs/`, `references/`, `scripts/`, `skills/`, `install/`, `.github/workflows/`, prompts `*.md` da raiz, `tests/`).
- Catálogo de tools/subagentes do runtime da sessão como referência **informativa** (não verificável no repo ⇒ `[LACUNA runtime]`, nunca inventado).

## Meta
Estado final concreto e verificável: `python3 scripts/functional-map-audit.py --json` retorna `exit 0` **e** `open_gaps == 0`, com `LoopGate v1: OK (G1–G4)` registrado no state primário e evidência por volta no log legível. O mapa `docs/FUNCTIONAL_MAP.md` cobre 100% dos itens canônicos do repositório e cada entrada tem evidência verificável `file:`/`cmd:`.

Definição de `open_gaps` (fórmula declarada; implementada pelo audit da volta 1):
```
open_gaps = itens_nao_mapeados      # item canônico do repo ausente do mapa
          + itens_nao_verificados   # entrada com status nao-verificado/nao-mapeado
          + evidencias_invalidas   # entrada verificado/lacuna-runtime sem file:/cmd: existente
```
Cada parcela é contada por item. **`open_gaps == 0` é a única definição de sucesso.**

Status de entrada aceitos (declarados em `docs/FUNCTIONAL_MAP.md`):
- `verificado`: funcionalidade existe no repo e a evidência (`file:`/`cmd:`) foi conferida → não conta gap.
- `lacuna-runtime`: funcionalidade é fornecida/limitada pelo runtime (não versionável no repo); evidência aponta o documento que registra a fronteira. **Só aceito nas categorias `tools` e `subagentes` (destinos runtime); nunca para artefato canônico do repo.** → não conta gap.
- `nao-verificado`: item mapeado mas pendente de verificação → conta gap.
- `nao-mapeado`: item canônico do repo ainda ausente do mapa → conta gap.

Critério por qual item é canônico (fonte da verdade para o audit, derivado do filesystem em tempo de execução):
1. `scripts/*.py` (validadores/ferramentas).
2. `skills/*/SKILL.md` (skills empacotadas).
3. `*.md` da raiz exceto docs raiz (`README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `AGENTS.md`).
4. `.github/workflows/*.yml`.
5. Estados da FSM `F_IN, F_CTX, F_PLAN, F_ROUTE, F_EXEC, F_VAL, F_SYN`.
6. Guardas `G-H1..G-H10`.
7. Targets do `Makefile`.
Cada item canônico ausente do mapa é `1` em `itens_nao_mapeados`.

Contrato mínimo de saída do audit (`--json`): objeto com `open_gaps` (int), `entries` (int), `by_status`, `by_category`, `missing_canonical` (lista), `invalid_evidence` (lista), `checked_at` (ISO-8601) e `resumo`. Códigos de saída: `0` se `open_gaps == 0`; `2` se `open_gaps > 0`; `1` (ou outro não-0/não-2) em erro de execução do próprio script. **Erro nunca é sucesso.**

### Bootstrap (volta 1)
`scripts/functional-map-audit.py` e `docs/FUNCTIONAL_MAP.md` ainda **não existem**. A volta 1 deve criá-los: audit read-only, somente stdlib, com `--json` e `--help`, implementando exatamente a fórmula e o critério de canonicidade acima; mapa inicial com o esqueleto das categorias. **Enquanto o audit não existir, o estado do loop é `bloqueado` (check ausente), nunca `sucesso`.**

## Verificação (o check que manda)
A cada volta, **rode o check externo** e **registre a evidência** conforme `references/loop-spec-conventions.md §5`. O avaliador não infere sucesso sem essa evidência. `evidencia_minima_ref: loop-spec-conventions.md#5@1.0`. Evidências e o `LoopGate v1` ficam no **state primário** (`caminho_estado`); log legível e relatórios/F_SYN referenciam via `file://`, mas **não** duplicam o `LoopGate v1` como fonte da verdade.

- **Check:** `python3 scripts/functional-map-audit.py --json` (a partir da raiz do repo). Enquanto ausente: `test -f scripts/functional-map-audit.py` falha ⇒ estado `bloqueado`.
- **Pronto =** `exit 0` **e** `open_gaps == 0` na saída JSON.
- **Tipos de evidência aplicáveis:** A (script Python/teste), B (docs de mapa/loop), C (Makefile/CI/pre-commit quando tocados).

## Passos da volta
1. Ler estado em `docs/loops/.state/mapeamento-funcionalidades.state.json` (criar na primeira volta com os campos mínimos de “Memória / estado”).
2. Fotografar baseline comparável (se ainda não existir): saída JSON do audit (ou `check_ausente` antes do audit existir) e registrar em `baseline`.
3. Escolher **uma** mudança de maior impacto (pior primeiro), priorizando a categoria com mais gaps abertos.
4. Aplicar a mudança no mapa (ou criar audit/teste na volta 1). Se a mudança for Classe C, **parar e pedir aprovação humana** antes.
5. Rodar o check externo e registrar evidência (P5: sem segredos; comando, exit, trecho relevante).
6. Preencher/atualizar **`LoopGate v1`** (campo `loopgate` do state JSON) antes de declarar sucesso.
7. Manter a mudança só se `open_gaps` não regrediu; senão reverter e registrar.
8. Atualizar estado: `iteracao_atual`, `open_gaps`, `ultimo_check_resumo`, `sem_progresso_count`, `decisoes_recentes`, `loopgate`.

## Estados de parada
- **sucesso:** `python3 scripts/functional-map-audit.py --json` retorna `exit 0` **e** `open_gaps == 0` **e** `LoopGate v1: OK (G1–G4)` registrado no state com evidências verificáveis.
- **sem-progresso:** `sem_progresso_n` (2) voltas consecutivas sem **redução** de `open_gaps` no audit. Ganho mensurável = queda do inteiro `open_gaps` em relação ao baseline da última melhoria. Registrar baseline e contador no state.
- **bloqueado:** check ausente/indisponível (`scripts/functional-map-audit.py` não existe ou falha de execução), dependência Classe C aguardando aprovação humana, ou limite de ambiente impedindo a volta.
- **esgotado:** `iteracao_atual >= teto_voltas` (8) ou teto de custo atingido. **Erro, timeout ou teto estourado NUNCA é sucesso.**

## Guardrails
- Teto de voltas: `teto_voltas: 8`.
- Aprovação humana antes de: promover gate a bloqueante; mudar SoT com `validate-sot-manifest.py --update`; `git commit`/`push`/publicação; ação destrutiva.
- Uma mudança por volta; nunca declarar sucesso sem evidência do check e sem `LoopGate v1: OK`.
- O audit é read-only e **não pode ser editado depois de rodado** (anti-reward-hacking): uma vez executado, mudar a fórmula/critério exige decisão registrada em `decisoes_recentes` e aprovação quando alterar a definição de sucesso.
- Não registrar segredos/tokens no state ou no log de evidência.
- Não inventar componente sem evidência no repo; o que não for verificável no repo vai para `lacuna-runtime` com evidência documental da fronteira.

## Memória / estado
- Caminho: `docs/loops/.state/mapeamento-funcionalidades.state.json` (state primário, JSON).
- Log legível: `docs/loops/mapeamento-funcionalidades-evidence.md`.
- Campos mínimos (JSON): `iteracao_atual`, `baseline`, `open_gaps`, `ultimo_check_resumo`, `sem_progresso_count`, `decisoes_recentes`, `loopgate`.
- `loopgate` segue o formato canônico de §5.2: `LoopGate v1: <OK|FAIL> (G1–G4) — evidencia_minima_ref: loop-spec-conventions.md#5@1.0 — evidencia: <refs> — acao: <n/a ou ação>`.

## Por que funciona
- **Check externo único** (`functional-map-audit.py`) cruza o mapa contra o filesystem real, evitando autoavaliação e “loop theater”.
- **`open_gaps` como inteiro** transforma cobertura difusa em métrica comparável, permitindo medir progresso e detectar estagnação.
- **`lacuna-runtime` restrito por categoria** impede fechar gaps de artefatos do repo rotulando-os como “runtime”.
- **Estado bloqueado até o audit existir** impede declarar sucesso por ausência de evidência.
- **Sem-progresso por ausência de redução** força parada em 2 voltas sem ganho.
- **LoopGate v1 no state primário** garante evidência verificável antes de qualquer sucesso.

## Como acionar
### Voltas guiadas (Orchestrator, OpenCode)
O Orchestrator conduz voltas sequenciais seguindo “Passos da volta”, registrando evidência a cada volta e parando apenas nos estados acima. Não há comando `/goal` obrigatório; o controle é o protocolo deste documento.

Prompt modelo por volta (adaptar):
> “Volta do loop `mapeamento-funcionalidades`. Leia o estado em `docs/loops/.state/mapeamento-funcionalidades.state.json`. Se `scripts/functional-map-audit.py` não existir, crie-o na volta 1 conforme a spec (read-only, stdlib, `--json`, `--help`) junto com `docs/FUNCTIONAL_MAP.md`. Rode `python3 scripts/functional-map-audit.py --json`. Feche a fatia com mais gaps. Registre evidência e `LoopGate v1` no state. Se `open_gaps == 0`, declare sucesso. Se `sem_progresso_count >= 2`, declare sem-progresso. Respeite o teto de 8 voltas.”

### Ralph (fase 2)
Não disponível nesta fase. Requer `scripts/ralph-loop/` portável e `references/ralph-executor-policy.md`; até lá, apenas voltas guiadas ou execução manual documentada.

## Evidência e registro
- Por volta, no **state primário**: comando executado, resumo/trecho da saída JSON (`open_gaps`, `missing_canonical`, `invalid_evidence`), decisão (manter/reverter), timestamp e `LoopGate v1`.
- No log legível (`docs/loops/mapeamento-funcionalidades-evidence.md`): uma entrada por volta com `cmd`, `exit`, `open_gaps` antes/depois e arquivos tocados.
- No relatório final/F_SYN: referenciar via `file://`; não duplicar o `LoopGate v1` como verdade fora do state.

## Métrica de saúde
- Fórmula: `gaps_fechados / voltas_executadas` (quanto maior, melhor; alvo: `open_gaps == 0` dentro de 8 voltas).
- Registrar também: motivos de parada (sucesso/sem-progresso/bloqueado/esgotado), voltas com reversão e `sem_progresso_count` máximo observado.
- `[PREMISSA]` Defaults de Fase 1 (entrevista): a ferramenta interativa `question` não está disponível neste runtime de subagente, então foram aplicados defaults documentados — check = `functional-map-audit.py`; estados = sucesso/sem-progresso/bloqueado/esgotado; memória em disco (`.state/*.json` + log legível); acionamento = `in_session_guided`. Devolvidos para revisão do mantenedor.
