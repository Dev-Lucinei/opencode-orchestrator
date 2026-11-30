#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Uso: uninstall.sh

Remove symlinks de compatibilidade criados pelo install.sh que apontam para este repo.
Não remove diretórios reais.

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

declare -a REMOVED=()
declare -a KEPT=()
declare -a MISSING=()

log() { printf '%s\n' "$*"; }
warn() { printf '[AVISO] %s\n' "$*" >&2; }

points_to_repo() {
  local link="$1"
  [[ -L "$link" ]] || return 1
  local cur cur_abs
  cur="$(readlink "$link")"
  if [[ "$cur" == /* ]]; then
    cur_abs="$(realpath -m "$cur")"
  else
    cur_abs="$(realpath -m "$(dirname "$link")/$cur")"
  fi
  [[ "$cur_abs" == "$REPO_REAL" || "$cur_abs" == "$REPO_REAL/"* ]]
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

log "== uninstall.sh =="
log "REPO_ROOT=$REPO_ROOT"
log "OPENCODE_HOME=$OPENCODE_HOME"
log "AGENTS_SKILLS_HOME=$AGENTS_SKILLS_HOME"

remove_if_repo_symlink "$OPENCODE_HOME/references" "references"
remove_if_repo_symlink "$OPENCODE_HOME/scripts" "scripts"
remove_if_repo_symlink "$OPENCODE_HOME/agent" "agent"
remove_if_repo_symlink "$AGENTS_SKILLS_HOME" "skills"

log ""
log "== Resumo =="
log "Removidos: ${#REMOVED[@]}"
for i in "${REMOVED[@]:-}"; do if [[ -n "$i" ]]; then log "  - $i"; fi; done
log "Mantidos: ${#KEPT[@]}"
for i in "${KEPT[@]:-}"; do if [[ -n "$i" ]]; then log "  - $i"; fi; done
log "Ausentes: ${#MISSING[@]}"
for i in "${MISSING[@]:-}"; do if [[ -n "$i" ]]; then log "  - $i"; fi; done
