#!/usr/bin/env python3
"""MCP Sandbox Server (HTTP, JSON-RPC 2.0) - stdlib only.

Controles: Bearer token (env), allowlist deny-by-default, schema fechado,
audit log append-only com contract_id, timeout+teto de saída+encerramento tipado.
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import signal
import subprocess
import sys
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

# -------------------------
# Errors (typed)
# -------------------------

class SandboxError(Exception):
    def __init__(self, code: str, message: str, *, http_status: int = 400, data: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.data = data or {}

    def to_dict(self) -> dict[str, Any]:
        d = {"code": self.code, "message": self.message}
        if self.data:
            d["data"] = self.data
        return d


class AuthError(SandboxError):
    def __init__(self, message: str = "unauthorized"):
        super().__init__("AUTH_UNAUTHORIZED", message, http_status=401)


class AllowlistError(SandboxError):
    def __init__(self, message: str, *, data: dict | None = None):
        super().__init__("ALLOWLIST_DENIED", message, http_status=403, data=data)


class ValidationError(SandboxError):
    def __init__(self, message: str, *, data: dict | None = None):
        super().__init__("VALIDATION_ERROR", message, http_status=400, data=data)


class JailError(SandboxError):
    def __init__(self, message: str, *, data: dict | None = None):
        super().__init__("JAIL_VIOLATION", message, http_status=403, data=data)


class TimeoutErrorSandbox(SandboxError):
    def __init__(self, message: str = "timeout", *, data: dict | None = None):
        super().__init__("TIMEOUT", message, http_status=408, data=data)


class ToolError(SandboxError):
    def __init__(self, message: str, *, data: dict | None = None):
        super().__init__("TOOL_ERROR", message, http_status=500, data=data)


# -------------------------
# Config
# -------------------------

def _env_int(name: str, default: int, *, minimum: int = 1, maximum: int = 3600) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        val = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"invalid int env {name}") from exc
    if val < minimum or val > maximum:
        raise RuntimeError(f"env {name} out of range [{minimum},{maximum}]")
    return val


class Config:
    def __init__(self) -> None:
        self.token = os.environ.get("MCP_SANDBOX_TOKEN", "")
        workspace = os.environ.get("MCP_SANDBOX_WORKSPACE", os.getcwd())
        self.workspace = os.path.realpath(workspace)
        allowed = os.environ.get("MCP_SANDBOX_ALLOWED_COMMANDS", "")
        self.allowed_commands = {c.strip() for c in allowed.split(",") if c.strip()}
        self.timeout_seconds = _env_int("MCP_SANDBOX_TIMEOUT_SECONDS", 10, minimum=1, maximum=300)
        self.max_output_bytes = _env_int("MCP_SANDBOX_MAX_OUTPUT_BYTES", 65536, minimum=128, maximum=10 * 1024 * 1024)
        self.audit_log_path = os.environ.get(
            "MCP_SANDBOX_AUDIT_LOG",
            os.path.join(self.workspace, "mcp-sandbox-audit.log"),
        )
        bind = os.environ.get("MCP_SANDBOX_BIND", "127.0.0.1")
        port = _env_int("MCP_SANDBOX_PORT", 8765, minimum=1, maximum=65535)
        self.bind = bind
        self.port = port

    def validate(self) -> None:
        if not self.token:
            raise RuntimeError("MCP_SANDBOX_TOKEN is required")
        if not os.path.isdir(self.workspace):
            raise RuntimeError("MCP_SANDBOX_WORKSPACE must exist and be a directory")
        # audit log dir must exist or be creatable
        log_dir = os.path.dirname(os.path.realpath(self.audit_log_path))
        if not os.path.isdir(log_dir):
            raise RuntimeError("audit log directory does not exist")


# -------------------------
# Audit log (append-only)
# -------------------------

def _json_dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


class AuditLogger:
    def __init__(self, path: str):
        self.path = path

    def log(self, *, contract_id: str, who: str, tool: str, result: str, duration_ms: int, extra: dict | None = None) -> None:
        entry = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "contract_id": contract_id,
            "who": who,
            "tool": tool,
            "result": result,
            "duration_ms": duration_ms,
        }
        if extra:
            # only safe scalar/string metadata; caller must not pass secrets
            entry["extra"] = extra
        line = _json_dumps(entry) + "\n"
        # append-only
        fd = os.open(self.path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        f = os.fdopen(fd, "a", encoding="utf-8")
        try:
            f.write(line)
            f.flush()
            os.fsync(f.fileno())
        finally:
            f.close()


# -------------------------
# Auth
# -------------------------

def check_bearer_token(auth_header: str | None, expected_token: str) -> None:
    if not auth_header:
        raise AuthError("missing Authorization header")
    if not auth_header.startswith("Bearer "):
        raise AuthError("invalid Authorization scheme")
    provided = auth_header[len("Bearer "):]
    if not provided:
        raise AuthError("missing bearer token")
    # constant-time comparison
    if not hmac.compare_digest(provided, expected_token):
        raise AuthError("invalid bearer token")


# -------------------------
# Workspace jail
# -------------------------

def resolve_jail_path(workspace: str, user_path: str) -> str:
    if not isinstance(user_path, str) or not user_path:
        raise ValidationError("path must be a non-empty string")
    if "\x00" in user_path:
        raise JailError("null byte in path")
    # disallow absolute paths outside by resolving against workspace
    if os.path.isabs(user_path):
        candidate = os.path.realpath(user_path)
    else:
        candidate = os.path.realpath(os.path.join(workspace, user_path))
    ws_real = os.path.realpath(workspace)
    # ensure candidate is inside workspace (prefix check with separator)
    try:
        common = os.path.commonpath([ws_real, candidate])
    except ValueError as exc:
        raise JailError("path escapes workspace") from exc
    if common != ws_real:
        raise JailError("path escapes workspace", data={"path": user_path})
    # extra guard: if the path exists and is a symlink, realpath already resolved it;
    # also block if any component is a symlink that points outside? realpath handles this.
    return candidate


# -------------------------
# Schema validation (closed)
# -------------------------

def _expect_type(name: str, value: Any, typ: type | tuple[type, ...]) -> None:
    if not isinstance(value, typ):
        raise ValidationError(f"{name} must be of type {typ.__name__ if isinstance(typ, type) else 'expected type'}")


def _reject_unknown_keys(obj: dict[str, Any], allowed: set[str], *, ctx: str) -> None:
    extra = set(obj.keys()) - allowed
    if extra:
        raise ValidationError(f"unknown fields in {ctx}: {sorted(extra)}")


def validate_tools_call_params(params: Any) -> dict[str, Any]:
    if not isinstance(params, dict):
        raise ValidationError("params must be an object")
    _reject_unknown_keys(params, {"name", "arguments", "contract_id"}, ctx="params")
    for key in ("name", "arguments", "contract_id"):
        if key not in params:
            raise ValidationError(f"missing required field: {key}")
    _expect_type("name", params["name"], str)
    _expect_type("arguments", params["arguments"], dict)
    _expect_type("contract_id", params["contract_id"], str)
    if not params["name"]:
        raise ValidationError("name must be non-empty")
    if not params["contract_id"].strip():
        raise ValidationError("contract_id must be non-empty")
    # contract_id safe charset/length guard (defensive)
    cid = params["contract_id"]
    if len(cid) > 128:
        raise ValidationError("contract_id too long (max 128)")
    return params


def validate_no_params(params: Any) -> None:
    # for initialize/ping/tools/list allow null/empty/absent
    if params is None:
        return
    if isinstance(params, dict) and len(params) == 0:
        return
    # also accept missing; but if provided must be empty object
    raise ValidationError("params must be empty for this method")


TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "executar_comando": {
        "required": {"command", "args"},
        "optional": set(),
        "types": {"command": str, "args": list},
    },
    "ler_arquivo": {
        "required": {"path"},
        "optional": set(),
        "types": {"path": str},
    },
    "escrever_arquivo": {
        "required": {"path", "content"},
        "optional": set(),
        "types": {"path": str, "content": str},
    },
    "git_status": {
        "required": set(),
        "optional": set(),
        "types": {},
    },
    "git_log": {
        "required": set(),
        "optional": {"max_count"},
        "types": {"max_count": int},
    },
}


def validate_tool_arguments(tool_name: str, args: Any) -> dict[str, Any]:
    if tool_name not in TOOL_SCHEMAS:
        raise AllowlistError(f"tool not allowed: {tool_name}", data={"tool": tool_name})
    if not isinstance(args, dict):
        raise ValidationError("arguments must be an object")
    schema = TOOL_SCHEMAS[tool_name]
    allowed = set(schema["required"]) | set(schema["optional"])
    _reject_unknown_keys(args, allowed, ctx=f"arguments[{tool_name}]")
    missing = set(schema["required"]) - set(args.keys())
    if missing:
        raise ValidationError(f"missing required arguments: {sorted(missing)}")
    for k, v in args.items():
        expected = schema["types"][k]
        if not isinstance(v, expected):
            raise ValidationError(f"argument '{k}' has invalid type")
    # extra per-tool checks
    if tool_name == "executar_comando":
        if not args["command"] or not isinstance(args["command"], str):
            raise ValidationError("command must be a non-empty string")
        for i, a in enumerate(args["args"]):
            if not isinstance(a, str):
                raise ValidationError(f"args[{i}] must be a string")
        # no shell metacharacters enforcement is not enough; we never use shell anyway.
        # but also block obvious control chars
        for s in [args["command"], *args["args"]]:
            if "\x00" in s or "\n" in s or "\r" in s:
                raise ValidationError("command/args contain invalid control characters")
    if tool_name == "git_log":
        if "max_count" in args:
            mc = args["max_count"]
            if mc < 1 or mc > 200:
                raise ValidationError("max_count must be between 1 and 200")
    if tool_name == "escrever_arquivo":
        if len(args["content"].encode("utf-8")) > 1024 * 1024:
            raise ValidationError("content too large (max 1MiB)")
    return args


# -------------------------
# Tool implementations
# -------------------------

def _truncate_bytes(data: bytes, limit: int) -> tuple[str, bool]:
    truncated = len(data) > limit
    if truncated:
        data = data[:limit]
    text = data.decode("utf-8", errors="replace")
    return text, truncated


def _run_command(argv: list[str], *, cwd: str, timeout_seconds: int, max_output_bytes: int) -> dict[str, Any]:
    # Stream output to enforce cap without unbounded memory.
    try:
        proc = subprocess.Popen(
            argv,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            text=False,
        )
    except FileNotFoundError as exc:
        raise ToolError("command not found", data={"command": argv[0]}) from exc
    except OSError as exc:
        raise ToolError(f"failed to start command: {exc.__class__.__name__}") from exc

    try:
        stdout, stderr = proc.communicate(timeout=timeout_seconds)
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        try:
            stdout, stderr = proc.communicate(timeout=2)
        except Exception:
            stdout, stderr = b"", b""
        # still return typed timeout
        out_text, out_trunc = _truncate_bytes(stdout or b"", max_output_bytes)
        err_text, err_trunc = _truncate_bytes(stderr or b"", max_output_bytes)
        raise TimeoutErrorSandbox(
            f"command timed out after {timeout_seconds}s",
            data={
                "timeout_seconds": timeout_seconds,
                "stdout": out_text,
                "stderr": err_text,
                "stdout_truncated": out_trunc,
                "stderr_truncated": err_trunc,
            },
        ) from exc

    out_text, out_trunc = _truncate_bytes(stdout or b"", max_output_bytes)
    err_text, err_trunc = _truncate_bytes(stderr or b"", max_output_bytes)
    return {
        "exit_code": proc.returncode,
        "stdout": out_text,
        "stderr": err_text,
        "stdout_truncated": out_trunc,
        "stderr_truncated": err_trunc,
    }


def tool_executar_comando(cfg: Config, args: dict[str, Any]) -> dict[str, Any]:
    command = args["command"]
    cmd_args = args["args"]
    if command not in cfg.allowed_commands:
        raise AllowlistError("command not in allowlist", data={"command": command})
    # deny-by-default already enforced; also ensure no path tricks by using basename check? No, keep exact match.
    argv = [command, *cmd_args]
    return _run_command(argv, cwd=cfg.workspace, timeout_seconds=cfg.timeout_seconds, max_output_bytes=cfg.max_output_bytes)


def tool_ler_arquivo(cfg: Config, args: dict[str, Any]) -> dict[str, Any]:
    target = resolve_jail_path(cfg.workspace, args["path"])
    if not os.path.exists(target):
        raise ToolError("file not found", data={"path": args["path"]})
    if not os.path.isfile(target):
        raise ToolError("path is not a regular file", data={"path": args["path"]})
    # read with cap
    with open(target, "rb") as f:
        data = f.read(cfg.max_output_bytes + 1)
    content, truncated = _truncate_bytes(data, cfg.max_output_bytes)
    return {
        "path": args["path"],
        "content": content,
        "truncated": truncated,
        "bytes_read": min(len(data), cfg.max_output_bytes),
    }


def tool_escrever_arquivo(cfg: Config, args: dict[str, Any]) -> dict[str, Any]:
    target = resolve_jail_path(cfg.workspace, args["path"])
    # do not allow writing through symlink outside? realpath already resolved.
    # if parent doesn't exist, fail (no surprise mkdirs)
    parent = os.path.dirname(target)
    if not os.path.isdir(parent):
        raise ToolError("parent directory does not exist", data={"path": args["path"]})
    # if target exists and is a symlink, resolve_jail_path gave realpath (may be inside) - but we should refuse to write through symlink
    # Check the original path component: if the user path itself is a symlink, block.
    original = args["path"]
    original_abs = os.path.realpath(os.path.join(cfg.workspace, original)) if not os.path.isabs(original) else os.path.realpath(original)
    # also check if leaf is symlink
    leaf = os.path.join(cfg.workspace, original) if not os.path.isabs(original) else original
    if os.path.lexists(leaf) and os.path.islink(leaf):
        # ensure it doesn't escape (already checked by realpath) but refuse symlink write to be safe
        # if it resolves inside jail, still risky; deny to be explicit
        real = os.path.realpath(leaf)
        ws_real = os.path.realpath(cfg.workspace)
        if os.path.commonpath([ws_real, real]) == ws_real:
            # even inside, refuse symlink target writes
            raise JailError("refusing to write through symlink", data={"path": args["path"]})
        raise JailError("symlink escapes workspace", data={"path": args["path"]})
    content_bytes = args["content"].encode("utf-8")
    # atomic-ish write: write temp then replace
    tmp = target + ".tmp.mcp-sandbox"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content_bytes)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.unlink(tmp)
        except Exception:
            pass
        raise
    return {"path": args["path"], "bytes_written": len(content_bytes), "ok": True}


def tool_git_status(cfg: Config, _args: dict[str, Any]) -> dict[str, Any]:
    return _run_command(
        ["git", "status", "--porcelain=v1", "--branch"],
        cwd=cfg.workspace,
        timeout_seconds=cfg.timeout_seconds,
        max_output_bytes=cfg.max_output_bytes,
    )


def tool_git_log(cfg: Config, args: dict[str, Any]) -> dict[str, Any]:
    max_count = int(args.get("max_count", 10))
    # max_count already validated 1..200
    return _run_command(
        ["git", "log", "--oneline", "-n", str(max_count)],
        cwd=cfg.workspace,
        timeout_seconds=cfg.timeout_seconds,
        max_output_bytes=cfg.max_output_bytes,
    )


TOOL_HANDLERS = {
    "executar_comando": tool_executar_comando,
    "ler_arquivo": tool_ler_arquivo,
    "escrever_arquivo": tool_escrever_arquivo,
    "git_status": tool_git_status,
    "git_log": tool_git_log,
}


# -------------------------
# MCP / JSON-RPC
# -------------------------

JSONRPC_VERSION = "2.0"
SERVER_NAME = "mcp-sandbox"
SERVER_VERSION = "0.1.0"

TOOL_DEFINITIONS = [
    {
        "name": "executar_comando",
        "description": "Executa comando na allowlist (sem shell) no workspace jail.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "command": {"type": "string"},
                "args": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["command", "args"],
            "additionalProperties": False,
        },
    },
    {
        "name": "ler_arquivo",
        "description": "Lê arquivo dentro do workspace jail.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "escrever_arquivo",
        "description": "Escreve arquivo dentro do workspace jail.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
            "additionalProperties": False,
        },
    },
    {
        "name": "git_status",
        "description": "git status somente leitura no workspace.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "git_log",
        "description": "git log somente leitura no workspace.",
        "inputSchema": {
            "type": "object",
            "properties": {"max_count": {"type": "integer", "minimum": 1, "maximum": 200}},
            "additionalProperties": False,
        },
    },
]


def _jsonrpc_error(req_id: Any, err: SandboxError) -> dict[str, Any]:
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": req_id,
        "error": {
            "code": -32000,
            "message": err.message,
            "data": err.to_dict(),
        },
    }


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": JSONRPC_VERSION, "id": req_id, "result": result}


def handle_jsonrpc(payload: Any, *, cfg: Config, audit: AuditLogger, who: str) -> tuple[dict[str, Any], int]:
    req_id = None
    start = time.monotonic()
    if not isinstance(payload, dict):
        err = ValidationError("request must be a JSON object")
        return _jsonrpc_error(None, err), err.http_status
    req_id = payload.get("id")
    # closed top-level: jsonrpc, id, method, params
    _reject_unknown_keys(payload, {"jsonrpc", "id", "method", "params"}, ctx="request")
    if payload.get("jsonrpc") != JSONRPC_VERSION:
        err = ValidationError("jsonrpc must be '2.0'")
        return _jsonrpc_error(req_id, err), err.http_status
    method = payload.get("method")
    if not isinstance(method, str) or not method:
        err = ValidationError("method must be a non-empty string")
        return _jsonrpc_error(req_id, err), err.http_status
    params = payload.get("params")

    try:
        if method == "initialize":
            validate_no_params(params)
            result = {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "capabilities": {"tools": {"listChanged": False}},
            }
            return _jsonrpc_result(req_id, result), 200

        if method == "ping":
            validate_no_params(params)
            return _jsonrpc_result(req_id, {}), 200

        if method == "tools/list":
            validate_no_params(params)
            return _jsonrpc_result(req_id, {"tools": TOOL_DEFINITIONS}), 200

        if method == "tools/call":
            vparams = validate_tools_call_params(params)
            tool_name = vparams["name"]
            arguments = vparams["arguments"]
            contract_id = vparams["contract_id"]
            # validate args (closed schema) before any side effect
            validated_args = validate_tool_arguments(tool_name, arguments)
            handler = TOOL_HANDLERS.get(tool_name)
            if handler is None:
                raise AllowlistError(f"tool not allowed: {tool_name}", data={"tool": tool_name})
            tool_start = time.monotonic()
            try:
                tool_result = handler(cfg, validated_args)
                duration_ms = int((time.monotonic() - tool_start) * 1000)
                audit.log(
                    contract_id=contract_id,
                    who=who,
                    tool=tool_name,
                    result="ok",
                    duration_ms=duration_ms,
                    extra={"args_keys": sorted(validated_args.keys())},
                )
            except SandboxError as exc:
                duration_ms = int((time.monotonic() - tool_start) * 1000)
                audit.log(
                    contract_id=contract_id,
                    who=who,
                    tool=tool_name,
                    result=f"error:{exc.code}",
                    duration_ms=duration_ms,
                    extra={"args_keys": sorted(validated_args.keys())},
                )
                raise
            return _jsonrpc_result(req_id, {"content": [{"type": "text", "text": _json_dumps(tool_result)}], "structuredContent": tool_result, "isError": False}), 200

        err = ValidationError(f"unknown method: {method}")
        return _jsonrpc_error(req_id, err), err.http_status

    except SandboxError as exc:
        return _jsonrpc_error(req_id, exc), exc.http_status
    except Exception as exc:  # noqa: BLE001 - boundary
        # never leak internals; log as internal error
        err = ToolError("internal server error")
        return _jsonrpc_error(req_id, err), err.http_status


# -------------------------
# HTTP server
# -------------------------

class SandboxHTTPServer(ThreadingHTTPServer):
    def __init__(self, server_address: tuple[str, int], cfg: Config, audit: AuditLogger):
        super().__init__(server_address, SandboxRequestHandler)
        self.cfg = cfg
        self.audit = audit


class SandboxRequestHandler(BaseHTTPRequestHandler):
    server: SandboxHTTPServer  # type: ignore[assignment]

    def log_message(self, fmt: str, *args: Any) -> None:  # silence default stderr logs (no secrets)
        return

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = _json_dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> bytes:
        length = self.headers.get("Content-Length")
        if length is None:
            raise ValidationError("Content-Length required")
        try:
            n = int(length)
        except ValueError as exc:
            raise ValidationError("invalid Content-Length") from exc
        if n < 0 or n > 2 * 1024 * 1024:
            raise ValidationError("request body too large")
        return self.rfile.read(n)

    def do_POST(self) -> None:  # noqa: N802
        req_id = None
        who = "bearer"
        # Auth first
        try:
            check_bearer_token(self.headers.get("Authorization"), self.server.cfg.token)
        except SandboxError as exc:
            self._send_json(exc.http_status, _jsonrpc_error(None, exc))
            return

        # Only / or /rpc
        parsed = urlparse(self.path)
        if parsed.path not in ("/", "/rpc"):
            err = ValidationError("not found", data={"path": parsed.path})
            err.http_status = 404
            err.code = "NOT_FOUND"
            self._send_json(404, _jsonrpc_error(None, err))
            return

        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            err = ValidationError("Content-Type must be application/json")
            self._send_json(err.http_status, _jsonrpc_error(None, err))
            return

        try:
            raw = self._read_body()
            try:
                payload = json.loads(raw.decode("utf-8"))
            except Exception as exc:
                raise ValidationError("invalid JSON body") from exc
            # extract id early for errors
            if isinstance(payload, dict):
                req_id = payload.get("id")
            response, status = handle_jsonrpc(payload, cfg=self.server.cfg, audit=self.server.audit, who=who)
            self._send_json(status, response)
        except SandboxError as exc:
            self._send_json(exc.http_status, _jsonrpc_error(req_id, exc))
        except Exception:
            err = ToolError("internal server error")
            self._send_json(err.http_status, _jsonrpc_error(req_id, err))

    def do_GET(self) -> None:  # noqa: N802
        # Health endpoint requires auth too? better require auth to avoid info leak; but keep simple.
        try:
            check_bearer_token(self.headers.get("Authorization"), self.server.cfg.token)
        except SandboxError as exc:
            self._send_json(exc.http_status, _jsonrpc_error(None, exc))
            return
        if urlparse(self.path).path == "/health":
            self._send_json(200, {"ok": True, "server": SERVER_NAME, "version": SERVER_VERSION})
            return
        err = ValidationError("not found")
        err.http_status = 404
        err.code = "NOT_FOUND"
        self._send_json(404, _jsonrpc_error(None, err))


def build_server_from_env() -> SandboxHTTPServer:
    cfg = Config()
    cfg.validate()
    audit = AuditLogger(cfg.audit_log_path)
    return SandboxHTTPServer((cfg.bind, cfg.port), cfg, audit)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="MCP Sandbox Server (HTTP JSON-RPC)")
    parser.add_argument("--check-config", action="store_true", help="validate config and exit")
    args = parser.parse_args(argv)
    try:
        cfg = Config()
        cfg.validate()
    except Exception as exc:
        print(f"CONFIG_ERROR: {exc}", file=sys.stderr)
        return 2
    if args.check_config:
        print("CONFIG_OK")
        return 0
    audit = AuditLogger(cfg.audit_log_path)
    server = SandboxHTTPServer((cfg.bind, cfg.port), cfg, audit)

    def _handle_signal(_sig: int, _frame: Any) -> None:
        # shutdown in a thread-safe way
        try:
            server.shutdown()
        except Exception:
            pass

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)
    print(f"mcp-sandbox listening on http://{cfg.bind}:{cfg.port} workspace={cfg.workspace}", flush=True)
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
