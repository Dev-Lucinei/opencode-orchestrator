# S3 — Protocolo de calibração com payload real (B2)

> Status: proposal-quarantined — **proposta quarentenada** (não normativa, não é fonte da verdade)
> **Data:** 2026-12-09
> **Fatia:** S3 da proposta [`sdlc_agentico_evolution_s1_s8.md`](sdlc_agentico_evolution_s1_s8.md)
> **Change-set:** CS-B1 (prepara B2; **não ingere payload real nesta entrega**)

Este documento descreve o protocolo verificável para a calibração do corpus S3 com
**payload real anonimizado**. Ele não cria gate, não altera baseline e não promove
nenhum artefato a normativo. O corpus atual (`tests/fixtures/s3-payload-real/`) é
100% `representative`; a cobertura de payload real é `[LACUNA]` até B2.

## 1. Objetivo e critério de sucesso

- Medir ruído real (falsos positivos/falsos negativos) dos validadores
  `validate-subagent-summary.py` e `validate-contract-schemas.py` sobre payloads
  efetivamente produzidos em sessões OpenCode, e não apenas sobre formas representativas.
- Separar explicitamente `category: real` de `category: representative` no manifest e
  no relatório (`summary.by_category`, `noise_assessment.real_payload_status`).
- **Não** declarar payload real "calibrado" nesta proposta: o critério é a evidência
  coletada em B2 (§8).

## 2. Fonte autorizada

Fonte única autorizada:

- **Sessões OpenCode locais** do mantenedor, especificamente os artefatos:
  - resumos DP-4 (contrato de resumo de subagentes, `validate-subagent-summary.py`);
  - `delegation_plan` (payloads de planejamento de delegação);
  - `mission_contract` (contratos de missão emitidos pelo orquestrador).

Proibições de fonte:

- Nenhuma outra fonte (web, repositórios de terceiros, logs de serviços externos,
  dados de clientes, e-mail, chat) é autorizada sem decisão explícita nova.
- Não copiar árvores de sessão inteiras; extrair o payload mínimo necessário.

## 3. Anonimização e redação

Toda entrada deve passar por redação determinística antes de entrar no corpus.

### 3.1 Classes obrigatórias de redação

| Classe | Exemplos | Placeholder |
|---|---|---|
| Segredos/tokens/chaves | API keys, bearer tokens, JWTs, senhas, private keys | `<REDACTED:SECRET>` |
| Credenciais de conexão | DSNs com usuário/senha, connection strings | `<REDACTED:CREDENTIAL>` |
| PII | nomes de pessoas, CPF/CNPJ, telefone, endereço | `<REDACTED:PII>` |
| E-mail | endereços completos | `<REDACTED:EMAIL>` |
| Paths pessoais | `/home/<user>/...`, `C:\Users\...`, mounts locais | `<REDACTED:PATH>` |
| Hostnames/infra | nomes de máquina, IPs internos, domínios internos | `<REDACTED:HOST>` |

### 3.2 Preservação estrutural

- A redação deve preservar a **forma do contrato**: chaves, tipos, aninhamento,
  nulabilidade e ordem de campos relevantes ao validador.
- Não remover campos obrigatórios nem trocar tipos só para "passar" no validador:
  a entrada deve continuar exercitando o mesmo caminho de validação.
- Placeholders são strings válidas; quando o campo exigir formato específico
  (ex.: data, URL), usar valor sintético que respeite o formato sem carregar dado real.

### 3.3 Critérios de recusa (não ingerir)

Recusar e descartar a entrada, registrando o motivo, quando:

1. a redação não puder preservar a estrutura do contrato sem destruir o caso de teste;
2. houver credencial viva/segredo que não possa ser rotacionado nem redigido com segurança;
3. houver PII de terceiros sem base de uso adequada;
4. a origem não for uma sessão OpenCode local autorizada (§2);
5. a entrada depender de estado/arquivo indisponível e não reproduzível.

### 3.4 Verificação mecânica

- `gitleaks detect --source <corpus> --redact --exit-code 1` limpo sobre o corpus
  candidato (mesma política do repo).
- Busca por padrões residuais (`/home/`, `@`, `sk-`, `ghp_`, `Bearer `) como
  varredura secundária; achados exigem justificativa explícita no registro de proveniência.

## 4. Proveniência por entrada e retenção

Cada entrada `real` deve carregar, no manifest (campo novo, adicionado em B2 — não
nesta entrega):

- `category: "real"`;
- `source`: tipo de artefato de origem (`dp4-summary` | `delegation-plan` | `mission-contract`);
- `collected_at`: data de coleta (ISO `YYYY-MM-DD`);
- `redaction`: método aplicado (`manual-checklist` | `gitleaks+manual`);
- `reviewed_by`: identificador do revisor (papel, sem PII).

Retenção:

- Cópias **brutas** não são versionadas nem persistidas: diretório de trabalho
  `/tmp/opencode/s3-real-payload-<ts>/` é apagado após a revisão.
- Apenas a versão redigida entra no repo; relatórios gerados seguem a retenção
  já existente do artefato de CI (30 dias) e não contêm payload bruto.
- O manifest é o registro de proveniência durável.

## 5. Tamanho amostral mínimo e cobertura

Matriz mínima por `contract_type` × `expected` (`valid`/`invalid`):

- **≥ 4 entradas `real` por célula** → 3 tipos × 2 resultados × 4 = **≥ 24 entradas `real`**.
- Justificativa: com n=4 por célula, um único mismatch já representa 25% da célula,
  tornando sistemático o que hoje seria indistinguível de ruído de amostra; ao mesmo
  tempo, 24 resumos DP-4/contratos longos continuam revisáveis manualmente (a redação
  é manual e é o gargalo de custo).
- Todas as células da matriz devem ser não vazias; nenhuma célula pode ter 0 entradas.
- As entradas `real` devem ser **adicionais** às 14 representativas existentes
  (a baseline representativa é preservada).

## 6. Passos do protocolo (B2)

1. **Coletar** os artefatos autorizados de sessões locais (§2) em diretório de trabalho
   temporário.
2. **Redigir** conforme §3, gerando a versão candidata.
3. **Revisar** manualmente: checklist de redação (§3) + `gitleaks` limpo (§3.4) +
   confirmação de preservação estrutural (§3.2); preencher `reviewed_by`/`redaction`.
4. **Adicionar ao manifest** com `category: "real"` e proveniência (§4), sem alterar
   as entradas representativas existentes.
5. **Re-baseline manual:** `make s3-baseline` (apenas imprime relatório humano + JSON;
   não escreve no manifest).
6. **Comparar drift:** rodar `python3 scripts/validate-s3-corpus-report.py --json` e
   inspecionar `baseline_drift.deltas` e `baseline_drift.regression`.
7. **Registrar FP/FN:** classificar cada mismatch (ruído do validador, entrada mal
   redigida/rotulada, regra ambígua ou `[LACUNA processual]`) e anexar evidência
   (comando + saída) ao registro de calibração.
8. Atualizar a baseline **somente** por decisão explícita registrada (data + motivo),
   preservando a estrutura de `BASELINE_METRICS`/`compute_baseline_drift`.

## 7. Caminho de falha

| Cenário | Ação | Onde fica o sinal |
|---|---|---|
| Redação impossível/segredo vivo | Recusar e descartar a entrada; registrar motivo (§3.3). | Registro de proveniência/recusa. |
| `gitleaks` acusa resíduo | Bloquear a entrada até redigir; não versionar. | Saída do `gitleaks`. |
| FP/FN sobre payload real | Não alterar validador de imediato; classificar e registrar. | `noise_assessment`, `results[].mismatches[]`. |
| Padrão de mismatch repetido (≥2 entradas) | Propor mudança de regra/validador **com** diff + pytest e evidência. | Proposta/ADR + relatório. |
| Drift após adicionar `real` | Investigar antes de re-baseline; re-baseline é manual e justificado. | `baseline_drift`. |
| Validador quebra em payload real | Registrar erro de infra/validador; **não** promover gate. | `results[].runs[].errors`. |
| Lacuna de contrato descoberta | Abrir `[LACUNA]` registrada; não "consertar" silenciosamente. | Proposta/registro de lacuna. |

## 8. Critérios de aceite de B2

B2 só pode reportar sucesso quando **todos** abaixo forem verdadeiros:

1. ≥ 24 entradas `real`, com matriz §5 completa (todas as células ≥ 4) e nenhuma
   entrada representativa alterada/removida.
2. Proveniência completa por entrada (§4) e checklist de redação preenchido.
3. `gitleaks` limpo sobre o corpus; nenhuma ocorrência residual não justificada.
4. `python3 scripts/validate-s3-corpus-report.py --json` com `real_entries >= 24`,
   `real_payload_status != "[LACUNA]"`, `report_only: true`, `blocking: false`.
5. Drift comparado e cada FP/FN classificado com evidência; baseline atualizada
   (se for o caso) com data e motivo registrados.
6. `python3 -m pytest -q` e `python3 scripts/lint_prompts.py --root . --verbose` verdes.
7. Nenhuma promoção de gate e nenhuma mudança em CI/Makefile/pre-commit.

## 9. Proibições e limites

- **Proibido** promover o relatório a gate bloqueante sem **decisão Classe C**
  explícita do mantenedor (ver `docs/PUBLISHING_CLASS_C.md`) e evidência de baixo ruído.
- Esta proposta **não** é fonte normativa; regras normativas vivem nos SoTs do repo.
- A calibração com payload real **não** prova completude semântica do contrato nem
  enforcement runtime (ver `s8-runtime-enforcement-lacuna.md`).
- Não rotular o corpus como "payload real calibrado" antes de B2 satisfazer §8.
