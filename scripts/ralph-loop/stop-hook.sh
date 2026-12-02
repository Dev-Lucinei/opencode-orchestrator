#!/bin/bash

# Ralph Loop Stop Hook (portado/adaptado para opencode-orchestrator)
# Origem: agents-ecosystem/tools/ralph-loop/stop-hook.sh
# Nota de portabilidade:
# - Estado padrão: .claude/ralph-loop.local.md (override via RALPH_STATE_FILE).
# - Este hook foi escrito para o formato de input/transcript do Claude Code
#   (HOOK_INPUT JSON com transcript_path, JSONL de mensagens). Em outros runtimes
#   pode ser necessário adaptar a leitura do "último output do assistente".
# - Requer: jq. Se ausente, o comportamento será falhar de forma explícita.

set -euo pipefail

RALPH_STATE_FILE="${RALPH_STATE_FILE:-.claude/ralph-loop.local.md}"

# Read hook input from stdin (advanced stop hook API) when available
HOOK_INPUT=""
if ! HOOK_INPUT=$(cat); then
  HOOK_INPUT=""
fi

if [[ ! -f "$RALPH_STATE_FILE" ]]; then
  exit 0
fi

FRONTMATTER=$(sed -n '/^---$/,/^---$/{ /^---$/d; p; }' "$RALPH_STATE_FILE")
ITERATION=$(echo "$FRONTMATTER" | grep '^iteration:' | sed 's/iteration: *//' || true)
MAX_ITERATIONS=$(echo "$FRONTMATTER" | grep '^max_iterations:' | sed 's/max_iterations: *//' || true)
COMPLETION_PROMISE=$(echo "$FRONTMATTER" | grep '^completion_promise:' | sed 's/completion_promise: *//' | sed 's/^"\(.*\)"$/\1/' || true)

STATE_SESSION=$(echo "$FRONTMATTER" | grep '^session_id:' | sed 's/session_id: *//' || true)
if [[ -n "$HOOK_INPUT" ]] && command -v jq >/dev/null 2>&1; then
  HOOK_SESSION=$(echo "$HOOK_INPUT" | jq -r '.session_id // ""' 2>/dev/null || true)
  if [[ -n "$STATE_SESSION" ]] && [[ "$STATE_SESSION" != "$HOOK_SESSION" ]]; then
    exit 0
  fi
fi

if [[ -z "${ITERATION:-}" ]] || [[ ! "$ITERATION" =~ ^[0-9]+$ ]]; then
  echo "⚠️  Ralph loop: State file corrupted (iteration)" >&2
  rm -f "$RALPH_STATE_FILE"
  exit 0
fi

if [[ -z "${MAX_ITERATIONS:-}" ]] || [[ ! "$MAX_ITERATIONS" =~ ^[0-9]+$ ]]; then
  echo "⚠️  Ralph loop: State file corrupted (max_iterations)" >&2
  rm -f "$RALPH_STATE_FILE"
  exit 0
fi

if [[ $MAX_ITERATIONS -gt 0 ]] && [[ $ITERATION -ge $MAX_ITERATIONS ]]; then
  echo "🛑 Ralph loop: Max iterations ($MAX_ITERATIONS) reached."
  rm -f "$RALPH_STATE_FILE"
  exit 0
fi

if [[ -z "$HOOK_INPUT" ]] || ! command -v jq >/dev/null 2>&1; then
  echo "⚠️  Ralph loop: HOOK_INPUT ausente ou jq não instalado; não é possível inspecionar transcript neste ambiente portado." >&2
  echo "   Estado não removido: $RALPH_STATE_FILE" >&2
  exit 0
fi

TRANSCRIPT_PATH=$(echo "$HOOK_INPUT" | jq -r '.transcript_path // ""')

if [[ -z "$TRANSCRIPT_PATH" ]] || [[ ! -f "$TRANSCRIPT_PATH" ]]; then
  echo "⚠️  Ralph loop: Transcript file not found or not provided" >&2
  rm -f "$RALPH_STATE_FILE"
  exit 0
fi

if ! grep -q '"role":"assistant"' "$TRANSCRIPT_PATH"; then
  echo "⚠️  Ralph loop: No assistant messages found in transcript" >&2
  rm -f "$RALPH_STATE_FILE"
  exit 0
fi

LAST_LINES=$(grep '"role":"assistant"' "$TRANSCRIPT_PATH" | tail -n 100)
if [[ -z "$LAST_LINES" ]]; then
  echo "⚠️  Ralph loop: Failed to extract assistant messages" >&2
  rm -f "$RALPH_STATE_FILE"
  exit 0
fi

set +e
LAST_OUTPUT=$(echo "$LAST_LINES" | jq -rs '
  map(.message.content[]? | select(.type == "text") | .text) | last // ""
' 2>&1)
JQ_EXIT=$?
set -e

if [[ $JQ_EXIT -ne 0 ]]; then
  echo "⚠️  Ralph loop: Failed to parse assistant message JSON" >&2
  rm -f "$RALPH_STATE_FILE"
  exit 0
fi

if [[ "$COMPLETION_PROMISE" != "null" ]] && [[ -n "$COMPLETION_PROMISE" ]]; then
  if ! command -v perl >/dev/null 2>&1; then
    echo "⚠️  Ralph loop: perl não encontrado; não é possível verificar <promise> neste ambiente (requisito do contrato de referência)." >&2
  else
    PROMISE_TEXT=$(echo "$LAST_OUTPUT" | perl -0777 -pe 's/.*?<promise>(.*?)<\/promise>.*/$1/s; s/^\s+|\s+$//g' 2>/dev/null || true)
    if [[ "$PROMISE_TEXT" == "$COMPLETION_PROMISE" ]]; then
      echo "✅ Ralph loop: Detected <promise>$COMPLETION_PROMISE</promise>"
      rm -f "$RALPH_STATE_FILE"
      exit 0
    fi
  fi
fi

# If we reach here, loop continues: increment iteration and block exit (Claude Code semantics).
# Em ambientes não-Claude, este script pode precisar de integração diferente.
NEXT_ITERATION=$((ITERATION + 1))

# Update iteration in state file (portable-ish sed)
if [[ "$OSTYPE" == "darwin"* ]]; then
  sed -i '' "s/^iteration: .*/iteration: $NEXT_ITERATION/" "$RALPH_STATE_FILE"
else
  sed -i "s/^iteration: .*/iteration: $NEXT_ITERATION/" "$RALPH_STATE_FILE"
fi

if [[ "$COMPLETION_PROMISE" != "null" ]] && [[ -n "$COMPLETION_PROMISE" ]]; then
  echo "🔄 Ralph iteration $NEXT_ITERATION | To stop: output <promise>$COMPLETION_PROMISE</promise>"
else
  echo "🔄 Ralph iteration $NEXT_ITERATION | No completion promise set - loop runs infinitely"
fi

# Block exit with feedback (Claude Code stop hook API). Em outros runtimes, o contrato pode variar.
cat <<EOF
{
  "decision": "block",
  "reason": "$(cat "$RALPH_STATE_FILE")"
}
EOF
