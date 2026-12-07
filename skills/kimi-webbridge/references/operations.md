# Operations: daemon lifecycle and recovery

Read this only when a tool call can't reach the daemon, or the user explicitly asks to install / start / troubleshoot kimi-webbridge.

## The daemon

The `kimi-webbridge` binary lives at `~/.kimi-webbridge/bin/kimi-webbridge` (Windows: `%USERPROFILE%\.kimi-webbridge\bin\kimi-webbridge.exe`) and serves a local HTTP daemon on `127.0.0.1:10086`. Status, PID, and logs live under `~/.kimi-webbridge/`.

## Recovery — what to do when a tool call fails

1. **Daemon not reachable (connection refused)** → start it yourself, don't ask the user. `start` is idempotent: it no-ops if the daemon is already up, and concurrent starts converge to a single daemon (the OS lets only one process bind port 10086).
   - macOS / Linux: `~/.kimi-webbridge/bin/kimi-webbridge start`
   - Windows: `& "$env:USERPROFILE\.kimi-webbridge\bin\kimi-webbridge.exe" start`

   Then retry the tool call / re-check status.
   - **Quick check / poll após start (ou quando `running:true` mas `extension_connected:false`):** fazer poll read-only de `GET http://127.0.0.1:10086/status` a cada 2-3s por até 30s antes de concluir que a extensão não conectou. O WebSocket pode reconectar de forma assíncrona; service worker MV3 pode estar dormente. **Não** tratar amostra única `extension_connected:false` como falha definitiva quando o daemon estiver `running:true`. Só após o bound de 30s declarar bloqueio (pedir ativação/compartilhamento da extensão; sem restart/stop/uninstall em loop).
2. **`command not found` / binary missing** → not installed. Point the user to the help page below to install it.
3. **Extension won't connect, or anything still broken after a `start` + retry** → don't deep-troubleshoot. Point the user to the help page:
   - English: https://www.kimi.com/features/webbridge
   - 中文: https://www.kimi.com/zh-cn/features/webbridge

## Do NOT do automatically

Never run `stop` / `restart` / `uninstall` on your own. They kill the running daemon; if the user runs the **Kimi Desktop App** (which manages its own daemon), an external stop/restart also fights the app. If a hard restart is genuinely needed, ask the user to do it themselves — reopen the Kimi Desktop App, or run `kimi-webbridge restart` by hand.

## /status JSON fields

- `running` (bool) — daemon listening on `:10086`
- `version` (string) — daemon build version
- `extension_connected` (bool) — a WebSocket client (the browser extension) is attached
- `extension_id` (string) — the Chrome/Edge extension ID, empty if none
- `uptime_seconds` (int)
- `skill_mismatch` / `update_available` (objects, optional) — version advisories. Do not run suggested installation or upgrade commands automatically.

`extension_connected:true` confirms the extension WebSocket is attached; it does **not** confirm Chrome/Edge's separate “Allow access to file URLs” permission required by local-file uploads.

> Nota: `extension_connected:true` confirma o WebSocket da extensão; não confirma (a) a permissão "Allow access to file URLs" exigida por upload de arquivos locais, nem (b) a existência de abas acessíveis — `list_tabs` vazio com status OK significa apenas "sem abas compartilhadas/abertas no contexto", não desconexão.

> Nota (preflight): após `start`, ou quando `running:true` mas `extension_connected:false`, fazer poll read-only de `GET /status` a cada 2-3s por até 30s antes de concluir desconexão da extensão (reconexão WebSocket async; service worker MV3 pode estar dormente). Amostra única `false` = indeterminada.
