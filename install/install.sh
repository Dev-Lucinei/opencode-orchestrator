#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Uso: install.sh [--force] [--install-template]

Instala o layout de compatibilidade do opencode-orchestrator no ambiente local.
O repo deve estar fora de $OPENCODE_HOME/agent (ex.: ~/src/opencode-orchestrator).

Layout novo:
  - $OPENCODE_HOME/references -> <repo>/references (symlink)
  - $OPENCODE_HOME/scripts    -> <repo>/scripts    (symlink)
  - $OPENCODE_HOME/agent/     = dir real com symlinks individuais para agentes *.md do topo do repo (exceto docs raiz: README.md, CONTRIBUTING.md, CHANGELOG.md, AGENTS.md)
  - $AGENTS_SKILLS_HOME/      = dir real com symlinks individuais para skills empacotadas do repo; preserva entradas locais

Opções:
  --force             Substitui alvo real/symlink conflitante movendo-o para backup em /tmp/opencode/install-backup-<ts>/.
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

same_target() {
  local link="$1" want="$2"
  [[ -L "$link" ]] || return 1
  local cur_abs want_abs
  cur_abs="$(resolve_link "$link")"
  want_abs="$(realpath -m "$want")"
  [[ "$cur_abs" == "$want_abs" ]]
}

path_under() {
  local path="$1" base="$2"
  local path_abs base_abs
  path_abs="$(realpath -m "$path")"
  base_abs="$(realpath -m "$base")"
  [[ "$path_abs" == "$base_abs" || "$path_abs" == "$base_abs/"* ]]
}

backup_real() {
  local path="$1"
  mkdir -p "$BACKUP_DIR"
  chmod 0700 "$BACKUP_DIR"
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

collect_repo_agent_basenames() {
  local -n _out="$1"
  _out=()
  # Denylist de docs raiz: coerente com ROOT_DOCS_DENYLIST em scripts/lint_prompts.py
  local -a denylist=("README.md" "CONTRIBUTING.md" "CHANGELOG.md" "AGENTS.md")
  local f base d skip
  while IFS= read -r f; do
    base="$(basename "$f")"
    skip=0
    for d in "${denylist[@]}"; do
      if [[ "$base" == "$d" ]]; then
        skip=1
        break
      fi
    done
    [[ "$skip" -eq 1 ]] && continue
    _out+=("$base")
  done < <(find "$REPO_ROOT" -maxdepth 1 -type f -name '*.md' | LC_ALL=C sort)
}

manage_agent_dir() {
  local agent_dir="$OPENCODE_HOME/agent"
  local repo_real agent_real_phys
  repo_real="$(realpath -m "$REPO_ROOT")"
  agent_real_phys="$(realpath -m "$agent_dir")"

  if [[ -L "$agent_dir" ]]; then
    local cur_abs
    cur_abs="$(resolve_link "$agent_dir")"
    if path_under "$cur_abs" "$repo_real"; then
      if [[ "$FORCE" -eq 1 ]]; then
        backup_real "$agent_dir"
        mkdir -p "$agent_dir"
        log "[MIGRADO] agent: symlink legado para repo removido (backup) e dir real criado: $agent_dir"
      else
        err "agent: $agent_dir é symlink legado para dentro do repo ($cur_abs). Use --force para migrar para o novo layout (dir real com symlinks individuais)."
        exit 1
      fi
    else
      if [[ "$FORCE" -eq 1 ]]; then
        backup_real "$agent_dir"
        mkdir -p "$agent_dir"
        log "[MIGRADO] agent: symlink conflitante removido (backup) e dir real criado: $agent_dir"
      else
        err "agent: $agent_dir é symlink apontando fora do repo: $cur_abs (use --force para backup+mover)"
        exit 1
      fi
    fi
  elif [[ -d "$agent_dir" ]]; then
    # Guard: repo git no caminho canônico (pré-migração) - falha segura
    if [[ -e "$agent_dir/.git" ]] || [[ "$repo_real" == "$agent_real_phys" ]]; then
      err "agent: $agent_dir é um diretório real contendo repo git (caminho canônico/pré-migração). Mova o repositório para fora de \$OPENCODE_HOME/agent antes de executar o instalador no novo layout."
      exit 1
    fi
  elif [[ -e "$agent_dir" ]]; then
    if [[ "$FORCE" -eq 1 ]]; then
      backup_real "$agent_dir"
      mkdir -p "$agent_dir"
    else
      err "agent: $agent_dir existe e não é diretório/symlink (use --force para backup+mover)"
      exit 1
    fi
  else
    mkdir -p "$agent_dir"
  fi

  local -a selected=()
  collect_repo_agent_basenames selected
  if [[ ${#selected[@]} -eq 0 ]]; then
    warn "agent: nenhum agente *.md encontrado no topo de $REPO_ROOT"
  fi

  local base src target
  for base in "${selected[@]}"; do
    src="$REPO_ROOT/$base"
    target="$agent_dir/$base"
    if [[ -L "$target" ]]; then
      if same_target "$target" "$src"; then
        EXISTING+=("agent-symlink: $target -> $src (já correto)")
      else
        if [[ "$FORCE" -eq 1 ]]; then
          backup_real "$target"
          ln -sfn "$src" "$target"
          CREATED+=("agent-symlink: $target -> $src (substituído)")
          log "[CRIADO] agent-symlink: $target -> $src"
        else
          err "agent-symlink: $target aponta para $(readlink "$target") (use --force)"
          exit 1
        fi
      fi
    elif [[ -e "$target" ]]; then
      if [[ "$FORCE" -eq 1 ]]; then
        backup_real "$target"
        ln -sfn "$src" "$target"
        CREATED+=("agent-symlink: $target -> $src (substituído)")
        log "[CRIADO] agent-symlink: $target -> $src"
      else
        err "agent-symlink: $target existe e não é symlink (use --force para backup+mover)"
        exit 1
      fi
    else
      ln -sfn "$src" "$target"
      CREATED+=("agent-symlink: $target -> $src")
      log "[CRIADO] agent-symlink: $target -> $src"
    fi
  done

  # stale cleanup: only symlinks *.md in agent_dir pointing into REPO_ROOT whose basename not selected
  local entry entry_base cur_abs in_selected
  while IFS= read -r entry; do
    [[ -L "$entry" ]] || continue
    entry_base="$(basename "$entry")"
    [[ "$entry_base" == *.md ]] || continue
    cur_abs="$(resolve_link "$entry")"
    path_under "$cur_abs" "$repo_real" || continue
    in_selected=0
    for base in "${selected[@]}"; do
      if [[ "$base" == "$entry_base" ]]; then in_selected=1; break; fi
    done
    if [[ "$in_selected" -eq 0 ]]; then
      rm "$entry"
      CREATED+=("agent-stale-removido: $entry (era -> $cur_abs)")
      log "[REMOVIDO] agent-stale: $entry (apontava para $cur_abs)"
    fi
  done < <(find "$agent_dir" -maxdepth 1 -mindepth 1 -type l -name '*.md' | LC_ALL=C sort)
}

manage_skills_dir() {
  local skills_dir="$AGENTS_SKILLS_HOME"
  local repo_skills="$REPO_ROOT/skills"

  if [[ ! -d "$repo_skills" ]]; then
    SKIPPED+=("skills: $repo_skills ausente")
    warn "skills: diretório $repo_skills não encontrado; symlinks de skills não gerenciados"
    return 0
  fi

  if [[ -L "$skills_dir" ]]; then
    local cur_abs
    cur_abs="$(resolve_link "$skills_dir")"
    local legacy_abs
    legacy_abs="$(realpath -m "$repo_skills")"
    if [[ "$cur_abs" == "$legacy_abs" ]]; then
      if [[ "$FORCE" -eq 1 ]]; then
        backup_real "$skills_dir"
        mkdir -p "$skills_dir"
        log "[MIGRADO] skills: symlink legado $skills_dir -> $legacy_abs removido (backup) e dir real criado"
      else
        err "skills: $skills_dir é symlink legado para $legacy_abs. Use --force para migrar para dir real com symlinks individuais preservando skills locais."
        exit 1
      fi
    else
      if [[ "$FORCE" -eq 1 ]]; then
        backup_real "$skills_dir"
        mkdir -p "$skills_dir"
        log "[MIGRADO] skills: symlink conflitante removido (backup) e dir real criado: $skills_dir"
      else
        err "skills: $skills_dir é symlink apontando para $cur_abs. Use --force para backup+mover, ou ajuste AGENTS_SKILLS_HOME."
        exit 1
      fi
    fi
  elif [[ -d "$skills_dir" ]]; then
    :
  elif [[ -e "$skills_dir" ]]; then
    if [[ "$FORCE" -eq 1 ]]; then
      backup_real "$skills_dir"
      mkdir -p "$skills_dir"
    else
      err "skills: $skills_dir existe e não é diretório/symlink (use --force)"
      exit 1
    fi
  else
    mkdir -p "$skills_dir"
  fi

  # Build selection of packaged skills from repo/skills, excluding README.md
  local -a selected=()
  local entry base
  while IFS= read -r entry; do
    base="$(basename "$entry")"
    [[ "$base" == "README.md" ]] && continue
    selected+=("$base")
  done < <(find "$repo_skills" -maxdepth 1 -mindepth 1 | LC_ALL=C sort)

  local src target
  for base in "${selected[@]}"; do
    src="$repo_skills/$base"
    target="$skills_dir/$base"
    if [[ -L "$target" ]]; then
      if same_target "$target" "$src"; then
        EXISTING+=("skill-symlink: $target -> $src (já correto)")
      else
        local cur_abs
        cur_abs="$(resolve_link "$target")"
        # Only replace if it points into repo skills or with --force? Contract says "criar/atualizar symlink..."
        # but preserve local entries not pointing to REPO_ROOT/skills/*. Be conservative: if points outside repo/skills, preserve unless --force.
        if path_under "$cur_abs" "$repo_skills"; then
          ln -sfn "$src" "$target"
          CREATED+=("skill-symlink: $target -> $src (atualizado)")
          log "[CRIADO] skill-symlink: $target -> $src"
        elif [[ "$FORCE" -eq 1 ]]; then
          backup_real "$target"
          ln -sfn "$src" "$target"
          CREATED+=("skill-symlink: $target -> $src (substituído com --force)")
          log "[CRIADO] skill-symlink: $target -> $src"
        else
          SKIPPED+=("skill-symlink: $target aponta para $cur_abs (fora de $repo_skills; preservado, use --force para substituir)")
          warn "skill-symlink: $target aponta para fora do repo/skills ($cur_abs); preservado"
        fi
      fi
    elif [[ -e "$target" ]]; then
      # real dir/file exists - preserve local entry, do not destroy
      SKIPPED+=("skill-local-preservado: $target (entrada real local)")
      log "[PRESERVADO] skill local: $target"
    else
      ln -sfn "$src" "$target"
      CREATED+=("skill-symlink: $target -> $src")
      log "[CRIADO] skill-symlink: $target -> $src"
    fi
  done

  # stale cleanup: remove only symlinks in skills_dir pointing to REPO_ROOT/skills/<name> when <name> no longer exists in repo
  local cur_abs in_selected expected
  while IFS= read -r entry; do
    [[ -L "$entry" ]] || continue
    base="$(basename "$entry")"
    expected="$repo_skills/$base"
    if ! same_target "$entry" "$expected"; then
      cur_abs="$(resolve_link "$entry")"
      path_under "$cur_abs" "$repo_skills" || continue
      # points into repo/skills but not the expected <name> target; be conservative, do not remove
      continue
    fi
    in_selected=0
    for src_base in "${selected[@]}"; do
      if [[ "$src_base" == "$base" ]]; then in_selected=1; break; fi
    done
    if [[ "$in_selected" -eq 0 ]]; then
      cur_abs="$(resolve_link "$entry")"
      rm "$entry"
      CREATED+=("skill-stale-removido: $entry (era -> $cur_abs)")
      log "[REMOVIDO] skill-stale: $entry (apontava para $cur_abs)"
    fi
  done < <(find "$skills_dir" -maxdepth 1 -mindepth 1 -type l | LC_ALL=C sort)
}

log "== install.sh =="
log "REPO_ROOT=$REPO_ROOT"
log "OPENCODE_HOME=$OPENCODE_HOME"
log "AGENTS_SKILLS_HOME=$AGENTS_SKILLS_HOME"
log "FORCE=$FORCE"

mkdir -p "$OPENCODE_HOME"

# references e scripts (symlinks para repo)
link_path "$OPENCODE_HOME/references" "$REPO_ROOT/references" "references"
link_path "$OPENCODE_HOME/scripts" "$REPO_ROOT/scripts" "scripts"

# agent: dir real com symlinks individuais
manage_agent_dir

# AGENTS_SKILLS_HOME: dir real com symlinks individuais, preservando locais
manage_skills_dir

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
for i in "${CREATED[@]:-}"; do [[ -n "$i" ]] || continue
    log "  - $i"; done
log "Já existentes/corretos: ${#EXISTING[@]}"
for i in "${EXISTING[@]:-}"; do [[ -n "$i" ]] || continue
    log "  - $i"; done
log "Ignorados/preservados: ${#SKIPPED[@]}"
for i in "${SKIPPED[@]:-}"; do [[ -n "$i" ]] || continue
    log "  - $i"; done
log "Backups: ${#BACKED_UP[@]}"
for i in "${BACKED_UP[@]:-}"; do [[ -n "$i" ]] || continue
    log "  - $i"; done
