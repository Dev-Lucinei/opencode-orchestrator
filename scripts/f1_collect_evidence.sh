#!/usr/bin/env bash
set -u
echo "==F1 EVIDENCE=="
echo "date=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "pwd=$(pwd)"
echo "git_head=$(git rev-parse --short HEAD 2>&1)"; echo "git_head_exit=$?"
echo "git_branch=$(git branch --show-current 2>&1)"; echo "git_branch_exit=$?"
echo "--opencode_version_from_log--"
grep -o 'version=[^ ]*' ~/.local/share/opencode/log/opencode.log 2>/dev/null | tail -1; echo "exit=$?"
echo "--config--"
test -f ~/.config/opencode/opencode.json && echo "config_exists=yes" || echo "config_exists=no"
python3 -c "import json; json.load(open('$HOME/.config/opencode/opencode.json')); print('config_json=valid')" 2>&1; echo "exit=$?"
echo "--plugins_config--"
python3 -c "import json; d=json.load(open('$HOME/.config/opencode/opencode.json')); print('plugins=' + str(d.get('plugin', d.get('plugins', '<absent>'))))" 2>&1; echo "exit=$?"
echo "--permission_table--"
sqlite3 ~/.local/share/opencode/opencode.db ".schema permission" 2>&1 | head -5; echo "exit=$?"
echo "--plugin_dirs--"
ls -d ~/.config/opencode/plugins .opencode/plugins plugins 2>&1 | tail -10
echo "==END=="
