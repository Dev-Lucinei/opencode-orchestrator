# mcp-sandbox

Servidor **MCP (HTTP, JSON-RPC 2.0)** em Python (stdlib only) para despacho controlado em VM sandbox.

## Controles de segurança (5)

1. **Token Bearer escopado**: lido de `MCP_SANDBOX_TOKEN` (obrigatório). Comparação em tempo constante (`hmac.compare_digest`). Sem token / token inválido => `401` tipado (`AUTH_UNAUTHORIZED`).
2. **Allowlist deny-by-default**:
   - `executar_comando`: executa apenas comandos cujo nome está em `MCP_SANDBOX_ALLOWED_COMMANDS` (lista explícita). Sem shell (`shell=False`), argv em lista.
   - `ler_arquivo` / `escrever_arquivo`: restritos ao `MCP_SANDBOX_WORKSPACE` (jail). Caminho resolvido com `realpath`; fuga por `..` ou symlink => bloqueio tipado (`JAIL_VIOLATION`). Escrita por symlink é recusada.
   - `git_status` / `git_log`: somente leitura, argv fixo, executado no workspace.
3. **Validação de argumentos por schema fechado**: campos desconhecidos ou tipos inválidos => `VALIDATION_ERROR` tipado, **zero efeito** (nenhuma ação executada).
4. **Log append-only com ID do contrato**: cada `tools/call` registra linha JSONL (append + fsync) com `ts`, `contract_id`, `who`, `tool`, `result`, `duration_ms`. Sem segredos (token/conteúdo não são logados).
5. **Contenção**: timeout por chamada (`MCP_SANDBOX_TIMEOUT_SECONDS`), teto de saída (`MCP_SANDBOX_MAX_OUTPUT_BYTES`) com truncamento sinalizado (`*_truncated: true`), encerramento tipado em negação/limite (`TIMEOUT`, `ALLOWLIST_DENIED`, `JAIL_VIOLATION`, etc.). Sem loop.

## Requisitos

- Python 3.11+ (stdlib only). Sem dependências externas.
- Git instalado (apenas para `git_status`/`git_log`).

## Variáveis de ambiente

| Variável | Obrigatória | Default | Descrição |
|---|---:|---|---|
| `MCP_SANDBOX_TOKEN` | sim | - | Token Bearer (segredo). |
| `MCP_SANDBOX_WORKSPACE` | não | `cwd` | Diretório jail (deve existir). |
| `MCP_SANDBOX_ALLOWED_COMMANDS` | não | vazio (deny) | Lista CSV de comandos permitidos (ex.: `echo,printf`). |
| `MCP_SANDBOX_TIMEOUT_SECONDS` | não | `10` | Timeout por chamada (1..300). |
| `MCP_SANDBOX_MAX_OUTPUT_BYTES` | não | `65536` | Teto de saída por stream (bytes). |
| `MCP_SANDBOX_AUDIT_LOG` | não | `<workspace>/mcp-sandbox-audit.log` | Caminho do log JSONL append-only. |
| `MCP_SANDBOX_BIND` | não | `127.0.0.1` | Endereço de bind. |
| `MCP_SANDBOX_PORT` | não | `8765` | Porta. |

## Gerar token

```bash
# gera token aleatório (64 hex chars) - guarde em local seguro
python3 -c "import secrets; print(secrets.token_hex(32))"
```

## Executar (manual)

```bash
export MCP_SANDBOX_TOKEN="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
export MCP_SANDBOX_WORKSPACE="/srv/sandbox/workspace"
export MCP_SANDBOX_ALLOWED_COMMANDS="echo,printf"
export MCP_SANDBOX_AUDIT_LOG="/var/log/mcp-sandbox/audit.log"
export MCP_SANDBOX_BIND="127.0.0.1"
export MCP_SANDBOX_PORT="8765"

python3 /opt/mcp-sandbox/mcp_sandbox_server.py
```

Checagem de config:

```bash
MCP_SANDBOX_TOKEN=... MCP_SANDBOX_WORKSPACE=... python3 /opt/mcp-sandbox/mcp_sandbox_server.py --check-config
```

## Instalação na VM (systemd)

1. Copiar diretório `mcp-sandbox/` para `/opt/mcp-sandbox/`:

```bash
sudo mkdir -p /opt/mcp-sandbox
sudo cp -r mcp-sandbox/* /opt/mcp-sandbox/
sudo chown -R root:root /opt/mcp-sandbox
```

2. Criar usuário dedicado e workspace jail:

```bash
sudo useradd --system --create-home --home-dir /srv/sandbox --shell /usr/sbin/nologin mcp-sandbox || true
sudo mkdir -p /srv/sandbox/workspace /var/log/mcp-sandbox
sudo chown -R mcp-sandbox:mcp-sandbox /srv/sandbox /var/log/mcp-sandbox
sudo chmod 750 /srv/sandbox/workspace /var/log/mcp-sandbox
```

3. Criar arquivo de ambiente (segredo):

```bash
sudo install -d -m 750 /etc/mcp-sandbox
sudo bash -c 'umask 077; cat > /etc/mcp-sandbox/mcp-sandbox.env <<EOF
MCP_SANDBOX_TOKEN=REPLACE_WITH_GENERATED_TOKEN
MCP_SANDBOX_WORKSPACE=/srv/sandbox/workspace
MCP_SANDBOX_ALLOWED_COMMANDS=echo,printf
MCP_SANDBOX_TIMEOUT_SECONDS=10
MCP_SANDBOX_MAX_OUTPUT_BYTES=65536
MCP_SANDBOX_AUDIT_LOG=/var/log/mcp-sandbox/audit.log
MCP_SANDBOX_BIND=127.0.0.1
MCP_SANDBOX_PORT=8765
EOF'
sudo chown root:mcp-sandbox /etc/mcp-sandbox/mcp-sandbox.env
sudo chmod 640 /etc/mcp-sandbox/mcp-sandbox.env
```

Gere o token e substitua `REPLACE_WITH_GENERATED_TOKEN`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
sudoedit /etc/mcp-sandbox/mcp-sandbox.env
```

4. Criar unit systemd `/etc/systemd/system/mcp-sandbox.service`:

```ini
[Unit]
Description=MCP Sandbox Server (HTTP JSON-RPC)
After=network.target

[Service]
Type=simple
User=mcp-sandbox
Group=mcp-sandbox
WorkingDirectory=/srv/sandbox/workspace
EnvironmentFile=/etc/mcp-sandbox/mcp-sandbox.env
ExecStart=/usr/bin/python3 /opt/mcp-sandbox/mcp_sandbox_server.py
Restart=on-failure
RestartSec=2
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/srv/sandbox/workspace /var/log/mcp-sandbox
UMask=0077

[Install]
WantedBy=multi-user.target
```

5. Ativar:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now mcp-sandbox.service
sudo systemctl status mcp-sandbox.service --no-pager
```

## Uso (JSON-RPC)

Todas as requisições exigem `Authorization: Bearer <token>` e `Content-Type: application/json`.

### Initialize

```bash
curl -sS -H "Authorization: Bearer $MCP_SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  http://127.0.0.1:8765/rpc
```

### Listar ferramentas

```bash
curl -sS -H "Authorization: Bearer $MCP_SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
  http://127.0.0.1:8765/rpc
```

### Chamar ferramenta (exige `contract_id`)

```bash
curl -sS -H "Authorization: Bearer $MCP_SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"git_status","arguments":{},"contract_id":"CTR-2026-001"}}' \
  http://127.0.0.1:8765/rpc
```

Exemplo `executar_comando` (comando deve estar na allowlist):

```bash
curl -sS -H "Authorization: Bearer $MCP_SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"executar_comando","arguments":{"command":"echo","args":["hello"]},"contract_id":"CTR-2026-001"}}' \
  http://127.0.0.1:8765/rpc
```

## Erros tipados

| Código | HTTP | Significado |
|---|---:|---|
| `AUTH_UNAUTHORIZED` | 401 | Token ausente/inválido |
| `ALLOWLIST_DENIED` | 403 | Ferramenta/comando fora da allowlist |
| `JAIL_VIOLATION` | 403 | Fuga de caminho/symlink |
| `VALIDATION_ERROR` | 400 | Schema fechado violado / argumento inválido |
| `TIMEOUT` | 408 | Timeout por chamada |
| `TOOL_ERROR` | 500 | Erro de execução controlado |

## Testes

```bash
cd /home/hatch/workspace/opencode-orchestrator
python3 -m unittest discover -s mcp-sandbox/tests -p 'test_*.py' -v
```

## Limitações conhecidas (explícitas)

- `executar_comando` usa allowlist por nome de comando (sem shell). Argumentos são aceitos como strings; o operador deve manter a allowlist mínima e comandos seguros para o contexto.
- O servidor é HTTP JSON-RPC simples (não implementa transporte SSE/streaming MCP completo). Adequado para despacho controlado ponto-a-ponto na VM.
- Log contém metadados (quem/tool/contract_id/resultado/duração/chaves de args), nunca token nem conteúdo de arquivo.
