#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Uso: uninstall.sh

Remove symlinks de compatibilidade criados pelo install.sh que apontam para este repo.
Compatível com layout antigo e novo:
  - references/scripts: remove symlink se apontar para o repo.
  - agent (legado symlink): remove se apontar para o repo.
  - agent (novo dir real): remove apenas symlinks *.md dentro do dir que apontem para dentro do repo; remove o dir apenas se ficar vazio.
  - AGENTS_SKILLS_HOME (legado symlink): remove se apontar para <repo>/skills.
  - AGENTS_SKILLS_HOME (dir real): remove apenas symlinks cujos alvos resolvidos estejam dentro de <repo>/skills; preserva entradas locais.

Não remove diretórios reais com conteúdo alheio.

Variáveis de ambiente:
  OPENCODE_HOME        Default: $HOME/.opencode
  AGENTS_SKILLS_HOME   Default: $HOME/.agents/skills
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help) usage; exit 0 ;;
    *) echo "[ERRO] Argumento desconhecido: $1" >&2; usage >&2; exit 2 ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd -P)"
OPENCODE_HOME="${OPENCODE_HOME:-$HOME/.opencode}"
AGENTS_SKILLS_HOME="${AGENTS_SKILLS_HOME:-$HOME/.agents/skills}"
REPO_REAL="$(realpath -m "$REPO_ROOT")"
REPO_SKILLS_REAL="$(realpath -m "$REPO_ROOT/skills")"

declare -a REMOVED=()
declare -a KEPT=()
declare -a MISSING=()

log() { printf '%s\n' "$*"; }
warn() { printf '[AVISO] %s\n' "$*" >&2; }

resolve_link() {
  local link="$1"
  local cur cur_abs
  cur="$(readlink "$link")"
  if [[ "$cur" == /* ]]; then
    cur_abs="$(realpath -m "$cur")"
  else
    cur_abs="$(realpath -m "$(dirname "$link")/$cur")"
  fi
  printf '%s\n' "$cur_abs"
}

path_under() {
  local path="$1" base="$2"
  local path_abs base_abs
  path_abs="$(realpath -m "$path")"
  base_abs="$(realpath -m "$base")"
  [[ "$path_abs" == "$base_abs" || "$path_abs" == "$base_abs/"* ]]
}

points_to_repo() {
  local link="$1"
  [[ -L "$link" ]] || return 1
  local cur_abs
  cur_abs="$(resolve_link "$link")"
  path_under "$cur_abs" "$REPO_REAL"
}

remove_if_repo_symlink() {
  local target="$1" label="$2"
  if [[ ! -e "$target" && ! -L "$target" ]]; then
    MISSING+=("$label: $target (ausente)")
    log "[OK] $label ausente: $target"
    return 0
  fi
  if [[ ! -L "$target" ]]; then
    KEPT+=("$label: $target (não é symlink)")
    log "[MANTIDO] $label não é symlink: $target"
    return 0
  fi
  if points_to_repo "$target"; then
    local prev
    prev="$(readlink "$target")"
    rm "$target"
    REMOVED+=("$label: $target -> $prev")
    log "[REMOVIDO] $label: $target (era -> $prev)"
  else
    KEPT+=("$label: $target -> $(readlink "$target") (aponta fora do repo)")
    log "[MANTIDO] $label aponta fora do repo: $target -> $(readlink "$target")"
  fi
}

cleanup_agent_dir() {
  local agent_dir="$OPENCODE_HOME/agent"
  local label="agent"

  if [[ -L "$agent_dir" ]]; then
    # legacy layout: symlink to repo
    remove_if_repo_symlink "$agent_dir" "$label"
    return 0
  fi

  if [[ ! -e "$agent_dir" && ! -L "$agent_dir" ]]; then
    MISSING+=("$label: $agent_dir (ausente)")
    log "[OK] $label ausente: $agent_dir"
    return 0
  fi

  if [[ ! -d "$agent_dir" ]]; then
    KEPT+=("$label: $agent_dir (existe, mas não é dir/symlink gerenciável)")
    log "[MANTIDO] $label não é dir/symlink gerenciável: $agent_dir"
    return 0
  fi

  local entry cur_abs
  while IFS= read -r entry; do
    [[ -L "$entry" ]] || continue
    cur_abs="$(resolve_link "$entry")"
    if path_under "$cur_abs" "$REPO_REAL"; then
      rm "$entry"
      REMOVED+=("agent-symlink: $entry -> $cur_abs")
      log "[REMOVIDO] agent-symlink: $entry (era -> $cur_abs)"
    else
      KEPT+=("agent-symlink: $entry -> $cur_abs (aponta fora do repo)")
      log "[MANTIDO] agent-symlink aponta fora do repo: $entry -> $cur_abs"
    fi
  done < <(find "$agent_dir" -maxdepth 1 -mindepth 1 -type l | LC_ALL=C sort)

  # remove dir only if empty after cleanup
  if [[ -z "$(find "$agent_dir" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
    rmdir "$agent_dir"
    REMOVED+=("agent-dir: $agent_dir (vazio, removido)")
    log "[REMOVIDO] agent-dir vazio: $agent_dir"
  else
    KEPT+=("agent-dir: $agent_dir (mantido; contém entradas não gerenciadas)")
    log "[MANTIDO] agent-dir contém entradas não gerenciadas: $agent_dir"
  fi
}

cleanup_skills_dir() {
  local skills_dir="$AGENTS_SKILLS_HOME"
  local label="skills"

  if [[ -L "$skills_dir" ]]; then
    local cur_abs
    cur_abs="$(resolve_link "$skills_dir")"
    # legacy: symlink to repo/skills or anywhere under repo
    if path_under "$cur_abs" "$REPO_SKILLS_REAL" || [[ "$cur_abs" == "$REPO_SKILLS_REAL" ]]; then
      local prev
      prev="$(readlink "$skills_dir")"
      rm "$skills_dir"
      REMOVED+=("$label: $skills_dir -> $prev")
      log "[REMOVIDO] $label: $skills_dir (era -> $prev)"
    else
      KEPT+=("$label: $skills_dir -> $(readlink "$skills_dir") (aponta fora do repo/skills)")
      log "[MANTIDO] $label aponta fora do repo/skills: $skills_dir -> $(readlink "$skills_dir")"
    fi
    return 0
  fi

  if [[ ! -e "$skills_dir" && ! -L "$skills_dir" ]]; then
    MISSING+=("$label: $skills_dir (ausente)")
    log "[OK] $label ausente: $skills_dir"
    return 0
  fi

  if [[ ! -d "$skills_dir" ]]; then
    KEPT+=("$label: $skills_dir (existe, mas não é dir/symlink gerenciável)")
    log "[MANTIDO] $label não é dir/symlink gerenciável: $skills_dir"
    return 0
  fi

  local entry cur_abs
  while IFS= read -r entry; do
    [[ -L "$entry" ]] || continue
    cur_abs="$(resolve_link "$entry")"
    if path_under "$cur_abs" "$REPO_SKILLS_REAL"; then
      rm "$entry"
      REMOVED+=("skill-symlink: $entry -> $cur_abs")
      log "[REMOVIDO] skill-symlink: $entry (era -> $cur_abs)"
    else
      KEPT+=("skill-symlink: $entry (preservado; aponta fora do repo/skills)")
    fi
  done < <(find "$skills_dir" -maxdepth 1 -mindepth 1 -type l | LC_ALL=C sort)

  # Never remove AGENTS_SKILLS_HOME dir real - it may be a shared/user dir; be conservative.
  KEPT+=("skills-dir: $skills_dir (dir real preservado)")
  log "[MANTIDO] skills-dir real preservado: $skills_dir"
}

log "== uninstall.sh =="
log "REPO_ROOT=$REPO_ROOT"
log "OPENCODE_HOME=$OPENCODE_HOME"
log "AGENTS_SKILLS_HOME=$AGENTS_SKILLS_HOME"

remove_if_repo_symlink "$OPENCODE_HOME/references" "references"
remove_if_repo_symlink "$OPENCODE_HOME/scripts" "scripts"
cleanup_agent_dir
cleanup_skills_dir

log ""
log "== Resumo =="
log "Removidos: ${#REMOVED[@]}"
for i in "${REMOVED[@]:-}"; do [[ -n "$i" ]] || continue
    log "  - $i"; done
log "Mantidos: ${#KEPT[@]}"
for i in "${KEPT[@]:-}"; do [[ -n "$i" ]] || continue
    log "  - $i"; done
log "Ausentes: ${#MISSING[@]}"
for i in "${MISSING[@]:-}"; do [[ -n "$i" ]] || continue
    log "  - $i"; done
