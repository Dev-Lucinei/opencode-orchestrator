#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Uso: install.sh [--force] [--install-template]

Instala symlinks de compatibilidade do opencode-agent no ambiente local.

Opções:
  --force             Substitui alvo real conflitante movendo-o para backup em /tmp/opencode/install-backup-<ts>/.
  --install-template  Copia templates/AGENTS.md.example para ~/.config/opencode/AGENTS.md apenas se inexistente.
  -h, --help          Mostra esta ajuda.

Variáveis de ambiente:
  OPENCODE_HOME        Default: $HOME/.opencode
  AGENTS_SKILLS_HOME   Default: $HOME/.agents/skills
EOF
}

FORCE=0
INSTALL_TEMPLATE=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --force) FORCE=1; shift ;;
    --install-template) INSTALL_TEMPLATE=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "[ERRO] Argumento desconhecido: $1" >&2; usage >&2; exit 2 ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd -P)"
OPENCODE_HOME="${OPENCODE_HOME:-$HOME/.opencode}"
AGENTS_SKILLS_HOME="${AGENTS_SKILLS_HOME:-$HOME/.agents/skills}"
TS="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="/tmp/opencode/install-backup-$TS"

declare -a CREATED=()
declare -a EXISTING=()
declare -a SKIPPED=()
declare -a BACKED_UP=()

log() { printf '%s\n' "$*"; }
warn() { printf '[AVISO] %s\n' "$*" >&2; }
err() { printf '[ERRO] %s\n' "$*" >&2; }

ensure_parent() {
  local target="$1"
  mkdir -p "$(dirname "$target")"
}

same_target() {
  local link="$1" want="$2"
  [[ -L "$link" ]] || return 1
  local cur cur_abs want_abs
  cur="$(readlink "$link")"
  if [[ "$cur" == /* ]]; then
    cur_abs="$(realpath -m "$cur")"
  else
    cur_abs="$(realpath -m "$(dirname "$link")/$cur")"
  fi
  want_abs="$(realpath -m "$want")"
  [[ "$cur_abs" == "$want_abs" ]]
}

backup_real() {
  local path="$1"
  mkdir -p -m 0700 "$BACKUP_DIR"
  local base dest
  base="$(basename "$path")"
  dest="$BACKUP_DIR/${base}.$TS.$$"
  mv "$path" "$dest"
  BACKED_UP+=("$path -> $dest")
  log "[BACKUP] $path -> $dest"
}

link_path() {
  local target="$1" src="$2" label="$3"
  ensure_parent "$target"

  if [[ -L "$target" ]]; then
    if same_target "$target" "$src"; then
      EXISTING+=("$label: $target -> $src (já correto)")
      log "[OK] $label já aponta para $src"
      return 0
    fi
    if [[ "$FORCE" -eq 1 ]]; then
      backup_real "$target"
    else
      err "$label: symlink existente aponta para outro destino: $target -> $(readlink "$target") (use --force)"
      exit 1
    fi
  elif [[ -e "$target" ]]; then
    if [[ "$FORCE" -eq 1 ]]; then
      backup_real "$target"
    else
      err "$label: alvo existe e não é symlink: $target (use --force para backup+mover)"
      exit 1
    fi
  fi

  ln -sfn "$src" "$target"
  CREATED+=("$label: $target -> $src")
  log "[CRIADO] $label: $target -> $src"
}

log "== install.sh =="
log "REPO_ROOT=$REPO_ROOT"
log "OPENCODE_HOME=$OPENCODE_HOME"
log "AGENTS_SKILLS_HOME=$AGENTS_SKILLS_HOME"
log "FORCE=$FORCE"

mkdir -p "$OPENCODE_HOME"

# references e scripts
link_path "$OPENCODE_HOME/references" "$REPO_ROOT/references" "references"
link_path "$OPENCODE_HOME/scripts" "$REPO_ROOT/scripts" "scripts"

# agent -> repo quando repo não estiver já no caminho canônico
CANONICAL_AGENT="$OPENCODE_HOME/agent"
REPO_REAL="$(realpath -m "$REPO_ROOT")"
CANON_REAL="$(realpath -m "$CANONICAL_AGENT")"
if [[ "$REPO_REAL" == "$CANON_REAL" ]]; then
  EXISTING+=("agent: repo já está no caminho canônico $CANONICAL_AGENT")
  log "[OK] agent: repo já está no caminho canônico"
else
  link_path "$CANONICAL_AGENT" "$REPO_ROOT" "agent"
fi

# AGENTS_SKILLS_HOME -> repo/skills (D6)
if [[ -d "$REPO_ROOT/skills" ]]; then
  link_path "$AGENTS_SKILLS_HOME" "$REPO_ROOT/skills" "skills"
else
  SKIPPED+=("skills: $REPO_ROOT/skills ausente")
  warn "skills: diretório $REPO_ROOT/skills não encontrado; symlink não criado"
fi

# core.hooksPath
if git -C "$REPO_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
  current_hooks="$(git -C "$REPO_ROOT" config --get core.hooksPath || true)"
  if [[ "$current_hooks" == "scripts/githooks" ]]; then
    EXISTING+=("core.hooksPath: já configurado como scripts/githooks")
    log "[OK] core.hooksPath já configurado"
  else
    git -C "$REPO_ROOT" config core.hooksPath scripts/githooks
    CREATED+=("core.hooksPath: scripts/githooks (antes: ${current_hooks:-<vazio>})")
    log "[CRIADO] core.hooksPath=scripts/githooks"
  fi
else
  SKIPPED+=("core.hooksPath: $REPO_ROOT não é repo git")
  warn "core.hooksPath: $REPO_ROOT não é repositório git; ignorado"
fi

# template AGENTS.md (opcional, nunca sobrescrever)
TEMPLATE_SRC="$REPO_ROOT/templates/AGENTS.md.example"
CONFIG_AGENTS="$HOME/.config/opencode/AGENTS.md"
if [[ "$INSTALL_TEMPLATE" -eq 1 ]]; then
  if [[ ! -f "$TEMPLATE_SRC" ]]; then
    SKIPPED+=("template AGENTS.md: fonte ausente $TEMPLATE_SRC")
    warn "template AGENTS.md: fonte não encontrada: $TEMPLATE_SRC"
  elif [[ -e "$CONFIG_AGENTS" ]]; then
    SKIPPED+=("template AGENTS.md: $CONFIG_AGENTS já existe (não sobrescrito)")
    log "[OK] template AGENTS.md: destino já existe, não sobrescrito"
  else
    mkdir -p "$(dirname "$CONFIG_AGENTS")"
    cp "$TEMPLATE_SRC" "$CONFIG_AGENTS"
    CREATED+=("template AGENTS.md: copiado para $CONFIG_AGENTS")
    log "[CRIADO] template AGENTS.md copiado para $CONFIG_AGENTS"
  fi
else
  if [[ -f "$TEMPLATE_SRC" && ! -e "$CONFIG_AGENTS" ]]; then
    log "[INFO] template AGENTS.md disponível: use --install-template para copiar $TEMPLATE_SRC -> $CONFIG_AGENTS (nunca sobrescreve)"
  fi
  SKIPPED+=("template AGENTS.md: não solicitado (--install-template ausente)")
fi

log ""
log "== Resumo =="
log "Criados/atualizados: ${#CREATED[@]}"
for i in "${CREATED[@]:-}"; do if [[ -n "$i" ]]; then log "  - $i"; fi; done
log "Já existentes/corretos: ${#EXISTING[@]}"
for i in "${EXISTING[@]:-}"; do if [[ -n "$i" ]]; then log "  - $i"; fi; done
log "Ignorados: ${#SKIPPED[@]}"
for i in "${SKIPPED[@]:-}"; do if [[ -n "$i" ]]; then log "  - $i"; fi; done
log "Backups: ${#BACKED_UP[@]}"
for i in "${BACKED_UP[@]:-}"; do if [[ -n "$i" ]]; then log "  - $i"; fi; done
