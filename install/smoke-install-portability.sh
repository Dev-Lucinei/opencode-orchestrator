#!/usr/bin/env bash
# Smoke de portabilidade install/uninstall em sandbox limpa (/tmp).
# Não toca HOME real; usa OPENCODE_HOME e AGENTS_SKILLS_HOME em /tmp.
# Uso: bash install/smoke-install-portability.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd -P)"

TS="$(date +%Y%m%d-%H%M%S)"
SANDBOX="/tmp/opencode/smoke-install-$TS.$$"
REPO_COPY="$SANDBOX/repo"
OPENCODE_HOME="$SANDBOX/opencode-home"
AGENTS_SKILLS_HOME="$SANDBOX/agents-skills"
CONFIG_HOME="$SANDBOX/config"
export OPENCODE_HOME AGENTS_SKILLS_HOME
export HOME="$SANDBOX/fake-home"
export XDG_CONFIG_HOME="$CONFIG_HOME"

PASS=0
FAIL=0

log() { printf '[smoke] %s\n' "$*"; }
ok() { PASS=$((PASS + 1)); printf '[PASS] %s\n' "$*"; }
bad() { FAIL=$((FAIL + 1)); printf '[FAIL] %s\n' "$*" >&2; }

assert_eq() {
  local desc="$1" expected="$2" actual="$3"
  if [[ "$expected" == "$actual" ]]; then ok "$desc"; else bad "$desc (expected='$expected' actual='$actual')"; fi
}

assert_true() {
  local desc="$1"; shift
  if "$@"; then ok "$desc"; else bad "$desc"; fi
}

assert_symlink_to() {
  local link="$1" expected="$2"
  if [[ -L "$link" ]]; then
    local cur cur_abs expected_abs
    cur="$(readlink "$link")"
    if [[ "$cur" == /* ]]; then
      cur_abs="$(realpath -m "$cur")"
    else
      cur_abs="$(realpath -m "$(dirname "$link")/$cur")"
    fi
    expected_abs="$(realpath -m "$expected")"
    if [[ "$cur_abs" == "$expected_abs" ]]; then
      ok "symlink $link -> $expected"
    else
      bad "symlink $link aponta para $cur_abs (esperado $expected_abs)"
    fi
  else
    bad "$link não é symlink"
  fi
}

cleanup() {
  local rc=$?
  if [[ $rc -eq 0 && $FAIL -eq 0 ]]; then
    rm -rf "$SANDBOX"
    log "sandbox removida: $SANDBOX"
  else
    log "sandbox preservada para diagnóstico: $SANDBOX"
  fi
  exit $rc
}
trap cleanup EXIT

mkdir -p /tmp/opencode
rm -rf "$SANDBOX"
mkdir -p "$SANDBOX" "$REPO_COPY" "$HOME" "$CONFIG_HOME"
chmod 0700 "$SANDBOX"

log "SANDBOX=$SANDBOX"
log "copiando repo para sandbox (sem .git de trabalho real mutado)"
# Copia repo; inclui .git para permitir core.hooksPath no repo copy.
cp -a "$REPO_ROOT"/. "$REPO_COPY"/
# Remove artefatos locais que não devem interferir
rm -rf "$REPO_COPY/.pytest_cache" "$REPO_COPY/tests/__pycache__" "$REPO_COPY/scripts/__pycache__"

INSTALL="$REPO_COPY/install/install.sh"
UNINSTALL="$REPO_COPY/install/uninstall.sh"
chmod +x "$INSTALL" "$UNINSTALL"

log "== 1) install inicial =="
bash "$INSTALL"

assert_true "$OPENCODE_HOME/references é symlink" test -L "$OPENCODE_HOME/references"
assert_true "$OPENCODE_HOME/scripts é symlink" test -L "$OPENCODE_HOME/scripts"
assert_true "$OPENCODE_HOME/agent é dir real" test -d "$OPENCODE_HOME/agent"
assert_true "$OPENCODE_HOME/agent não é symlink" bash -c "! test -L \"$OPENCODE_HOME/agent\""
assert_symlink_to "$OPENCODE_HOME/references" "$REPO_COPY/references"
assert_symlink_to "$OPENCODE_HOME/scripts" "$REPO_COPY/scripts"

# Agent symlinks: todos *.md do topo exceto denylist
deny=(README.md CONTRIBUTING.md CHANGELOG.md AGENTS.md)
while IFS= read -r f; do
  base="$(basename "$f")"
  skip=0
  for d in "${deny[@]}"; do [[ "$base" == "$d" ]] && skip=1; done
  [[ $skip -eq 1 ]] && continue
  assert_symlink_to "$OPENCODE_HOME/agent/$base" "$REPO_COPY/$base"
done < <(find "$REPO_COPY" -maxdepth 1 -type f -name '*.md' | LC_ALL=C sort)

for d in "${deny[@]}"; do
  if [[ -e "$OPENCODE_HOME/agent/$d" || -L "$OPENCODE_HOME/agent/$d" ]]; then
    bad "denylist não deveria estar em agent/: $d"
  else
    ok "denylist ausente em agent/: $d"
  fi
done

# Skills layout
assert_true "$AGENTS_SKILLS_HOME é dir real" test -d "$AGENTS_SKILLS_HOME"
assert_true "$AGENTS_SKILLS_HOME não é symlink" bash -c "! test -L \"$AGENTS_SKILLS_HOME\""
while IFS= read -r entry; do
  base="$(basename "$entry")"
  [[ "$base" == "README.md" ]] && continue
  assert_symlink_to "$AGENTS_SKILLS_HOME/$base" "$REPO_COPY/skills/$base"
done < <(find "$REPO_COPY/skills" -maxdepth 1 -mindepth 1 | LC_ALL=C sort)

log "== 2) idempotência =="
out2="$(bash "$INSTALL" 2>&1)"
echo "$out2" | tail -20
# segunda execução não deve criar novos symlinks de agent/skills/references/scripts
if echo "$out2" | grep -q '\[CRIADO\] references:'; then bad "idempotência: references recriado"; else ok "idempotência: references não recriado"; fi
if echo "$out2" | grep -q '\[CRIADO\] scripts:'; then bad "idempotência: scripts recriado"; else ok "idempotência: scripts não recriado"; fi
if echo "$out2" | grep -q '\[CRIADO\] agent-symlink:'; then bad "idempotência: agent-symlink recriado"; else ok "idempotência: agent symlinks estáveis"; fi

log "== 3) --force backup em conflito =="
# cria conflito real em references
rm "$OPENCODE_HOME/references"
mkdir -p "$OPENCODE_HOME/references"
echo "conflito" > "$OPENCODE_HOME/references/local.txt"
set +e
if bash "$INSTALL" >/tmp/opencode/smoke-install-force-fail.out 2>&1; then
  bad "--force ausente deveria falhar em conflito"
else
  ok "--force ausente falha em conflito real"
fi
set -e

out_force="$(bash "$INSTALL" --force 2>&1)"
echo "$out_force" | tail -20
assert_symlink_to "$OPENCODE_HOME/references" "$REPO_COPY/references"
backup_dir="$(echo "$out_force" | sed -n 's/.*BACKUP[^/]*\(\/tmp\/opencode\/install-backup-[^ ]*\).*/\1/p' | head -1)"
if [[ -z "$backup_dir" ]]; then
  # fallback: procurar backup recente
  backup_dir="$(find /tmp/opencode -maxdepth 1 -type d -name 'install-backup-*' -print 2>/dev/null | LC_ALL=C sort -r | head -1 || true)"
fi
if [[ -n "$backup_dir" && -d "$backup_dir" ]]; then
  ok "--force criou backup: $backup_dir"
  if find "$backup_dir" -name 'references*' | grep -q .; then
    ok "backup contém references conflitante"
  else
    bad "backup não contém references conflitante"
  fi
else
  bad "--force não produziu backup detectável"
fi

log "== 4) preserva entradas locais em skills e agent =="
mkdir -p "$AGENTS_SKILLS_HOME/minha-skill-local"
echo "local" > "$AGENTS_SKILLS_HOME/minha-skill-local/README.md"
ln -sfn "$SANDBOX/fake-external-skill" "$AGENTS_SKILLS_HOME/external-skill-link"
mkdir -p "$SANDBOX/fake-external-skill"
echo "keeper" > "$OPENCODE_HOME/agent/nota-local.txt"
bash "$INSTALL" >/dev/null
assert_true "skill local real preservada" test -f "$AGENTS_SKILLS_HOME/minha-skill-local/README.md"
assert_true "skill symlink externo preservado" test -L "$AGENTS_SKILLS_HOME/external-skill-link"
assert_true "arquivo local em agent preservado" test -f "$OPENCODE_HOME/agent/nota-local.txt"

log "== 5) uninstall limpa apenas gerenciados =="
bash "$UNINSTALL"
assert_true "references removido" bash -c "! test -e \"$OPENCODE_HOME/references\" && ! test -L \"$OPENCODE_HOME/references\""
assert_true "scripts removido" bash -c "! test -e \"$OPENCODE_HOME/scripts\" && ! test -L \"$OPENCODE_HOME/scripts\""
# agent dir deve ser removido se ficou apenas com nota-local.txt? nota-local.txt é entrada não gerenciada - dir deve ser mantido
assert_true "agent dir mantido por entrada local" test -d "$OPENCODE_HOME/agent"
assert_true "nota-local.txt preservada após uninstall" test -f "$OPENCODE_HOME/agent/nota-local.txt"
# symlinks de agentes gerenciados devem ter sumido
managed_agent_left=0
while IFS= read -r f; do
  base="$(basename "$f")"
  skip=0
  for d in "${deny[@]}"; do [[ "$base" == "$d" ]] && skip=1; done
  [[ $skip -eq 1 ]] && continue
  if [[ -L "$OPENCODE_HOME/agent/$base" ]]; then managed_agent_left=1; fi
done < <(find "$REPO_COPY" -maxdepth 1 -type f -name '*.md' | LC_ALL=C sort)
if [[ $managed_agent_left -eq 0 ]]; then ok "symlinks gerenciados de agent removidos"; else bad "ainda há symlinks gerenciados em agent"; fi

# skills: symlinks empacotados removidos, locais preservados, dir real preservado
assert_true "AGENTS_SKILLS_HOME dir real preservado" test -d "$AGENTS_SKILLS_HOME"
assert_true "skill local real preservada após uninstall" test -f "$AGENTS_SKILLS_HOME/minha-skill-local/README.md"
assert_true "skill symlink externo preservado após uninstall" test -L "$AGENTS_SKILLS_HOME/external-skill-link"
packaged_left=0
while IFS= read -r entry; do
  base="$(basename "$entry")"
  [[ "$base" == "README.md" ]] && continue
  if [[ -L "$AGENTS_SKILLS_HOME/$base" ]]; then
    cur_abs="$(realpath -m "$(dirname "$AGENTS_SKILLS_HOME/$base")/$(readlink "$AGENTS_SKILLS_HOME/$base")")"
    repo_skills_abs="$(realpath -m "$REPO_COPY/skills")"
    if [[ "$cur_abs" == "$repo_skills_abs/"* ]]; then packaged_left=1; fi
  fi
done < <(find "$REPO_COPY/skills" -maxdepth 1 -mindepth 1 | LC_ALL=C sort)
if [[ $packaged_left -eq 0 ]]; then ok "symlinks empacotados de skills removidos"; else bad "ainda há symlinks empacotados em skills"; fi

log "== Resumo =="
log "PASS=$PASS FAIL=$FAIL"
if [[ $FAIL -ne 0 ]]; then
  log "SMOKE FAIL"
  exit 1
fi
log "SMOKE OK"
