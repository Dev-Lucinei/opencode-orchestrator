import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path

# Make mcp-sandbox module importable
HERE = Path(__file__).resolve().parent
PKG_DIR = HERE.parent
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import mcp_sandbox_server as srv  # noqa: E402


def make_cfg(workspace: str, **overrides):
    os.environ["MCP_SANDBOX_TOKEN"] = overrides.pop("token", "test-token-123")
    os.environ["MCP_SANDBOX_WORKSPACE"] = workspace
    os.environ["MCP_SANDBOX_ALLOWED_COMMANDS"] = overrides.pop("allowed_commands", "echo,printf,cat")
    os.environ["MCP_SANDBOX_TIMEOUT_SECONDS"] = str(overrides.pop("timeout_seconds", 5))
    os.environ["MCP_SANDBOX_MAX_OUTPUT_BYTES"] = str(overrides.pop("max_output_bytes", 1024))
    os.environ["MCP_SANDBOX_AUDIT_LOG"] = overrides.pop("audit_log", os.path.join(workspace, "audit.log"))
    os.environ["MCP_SANDBOX_BIND"] = "127.0.0.1"
    os.environ["MCP_SANDBOX_PORT"] = str(overrides.pop("port", 8765))
    for k in ["MCP_SANDBOX_TOKEN", "MCP_SANDBOX_WORKSPACE", "MCP_SANDBOX_ALLOWED_COMMANDS",
              "MCP_SANDBOX_TIMEOUT_SECONDS", "MCP_SANDBOX_MAX_OUTPUT_BYTES", "MCP_SANDBOX_AUDIT_LOG",
              "MCP_SANDBOX_BIND", "MCP_SANDBOX_PORT"]:
        if k in overrides:
            os.environ[k] = str(overrides[k])
    cfg = srv.Config()
    cfg.validate()
    return cfg


class TestAuth(unittest.TestCase):
    def test_missing_token_env_rejected(self):
        with tempfile.TemporaryDirectory() as ws:
            os.environ["MCP_SANDBOX_TOKEN"] = ""
            os.environ["MCP_SANDBOX_WORKSPACE"] = ws
            os.environ["MCP_SANDBOX_AUDIT_LOG"] = os.path.join(ws, "audit.log")
            cfg = srv.Config()
            with self.assertRaises(RuntimeError):
                cfg.validate()

    def test_missing_header(self):
        with self.assertRaises(srv.AuthError) as ctx:
            srv.check_bearer_token(None, "secret")
        self.assertEqual(ctx.exception.code, "AUTH_UNAUTHORIZED")
        self.assertEqual(ctx.exception.http_status, 401)

    def test_wrong_scheme(self):
        with self.assertRaises(srv.AuthError):
            srv.check_bearer_token("Basic abc", "secret")

    def test_wrong_token(self):
        with self.assertRaises(srv.AuthError):
            srv.check_bearer_token("Bearer wrong", "secret")

    def test_correct_token(self):
        srv.check_bearer_token("Bearer secret", "secret")  # no raise


class TestJail(unittest.TestCase):
    def test_allows_relative_inside(self):
        with tempfile.TemporaryDirectory() as ws:
            p = Path(ws, "a.txt")
            p.write_text("ok")
            resolved = srv.resolve_jail_path(ws, "a.txt")
            self.assertEqual(resolved, os.path.realpath(str(p)))

    def test_blocks_path_escape_dotdot(self):
        with tempfile.TemporaryDirectory() as ws:
            with self.assertRaises(srv.JailError) as ctx:
                srv.resolve_jail_path(ws, "../etc/passwd")
            self.assertEqual(ctx.exception.code, "JAIL_VIOLATION")

    def test_blocks_absolute_outside(self):
        with tempfile.TemporaryDirectory() as ws:
            with self.assertRaises(srv.JailError):
                srv.resolve_jail_path(ws, "/etc/passwd")

    def test_blocks_symlink_escape(self):
        with tempfile.TemporaryDirectory() as ws:
            outside = tempfile.TemporaryDirectory()
            try:
                link = Path(ws, "linkout")
                link.symlink_to(outside.name)
                with self.assertRaises(srv.JailError):
                    srv.resolve_jail_path(ws, "linkout/secret.txt")
            finally:
                outside.cleanup()

    def test_blocks_null_byte(self):
        with tempfile.TemporaryDirectory() as ws:
            with self.assertRaises(srv.JailError):
                srv.resolve_jail_path(ws, "a\x00b")

    def test_empty_path_rejected(self):
        with tempfile.TemporaryDirectory() as ws:
            with self.assertRaises(srv.ValidationError):
                srv.resolve_jail_path(ws, "")


class TestSchemaValidation(unittest.TestCase):
    def test_tools_call_missing_contract_id(self):
        with self.assertRaises(srv.ValidationError):
            srv.validate_tools_call_params({"name": "git_status", "arguments": {}})

    def test_tools_call_unknown_field(self):
        with self.assertRaises(srv.ValidationError) as ctx:
            srv.validate_tools_call_params({"name": "git_status", "arguments": {}, "contract_id": "c1", "extra": 1})
        self.assertIn("unknown fields", ctx.exception.message)

    def test_tool_unknown_not_in_allowlist_schema(self):
        with self.assertRaises(srv.AllowlistError):
            srv.validate_tool_arguments("rm_rf", {})

    def test_tool_unknown_arg_rejected(self):
        with self.assertRaises(srv.ValidationError):
            srv.validate_tool_arguments("git_status", {"oops": True})

    def test_executar_comando_schema_closed(self):
        with self.assertRaises(srv.ValidationError):
            srv.validate_tool_arguments("executar_comando", {"command": "echo", "args": [], "shell": True})

    def test_executar_comando_args_type(self):
        with self.assertRaises(srv.ValidationError):
            srv.validate_tool_arguments("executar_comando", {"command": "echo", "args": "oops"})

    def test_escrever_content_too_large(self):
        big = "x" * (1024 * 1024 + 1)
        with self.assertRaises(srv.ValidationError):
            srv.validate_tool_arguments("escrever_arquivo", {"path": "a.txt", "content": big})

    def test_git_log_max_count_bounds(self):
        with self.assertRaises(srv.ValidationError):
            srv.validate_tool_arguments("git_log", {"max_count": 0})
        with self.assertRaises(srv.ValidationError):
            srv.validate_tool_arguments("git_log", {"max_count": 201})
        # ok
        srv.validate_tool_arguments("git_log", {"max_count": 10})


class TestTools(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = self.tmp.name
        self.cfg = make_cfg(self.ws, allowed_commands="echo,printf")

    def tearDown(self):
        self.tmp.cleanup()

    def test_executar_comando_allowlisted(self):
        res = srv.tool_executar_comando(self.cfg, {"command": "echo", "args": ["hello"]})
        self.assertEqual(res["exit_code"], 0)
        self.assertIn("hello", res["stdout"])
        self.assertFalse(res["stdout_truncated"])

    def test_executar_comando_not_allowlisted(self):
        with self.assertRaises(srv.AllowlistError) as ctx:
            srv.tool_executar_comando(self.cfg, {"command": "rm", "args": ["-rf", "/"]})
        self.assertEqual(ctx.exception.code, "ALLOWLIST_DENIED")

    def test_executar_comando_timeout(self):
        # use python to sleep (python is not in allowlist as command name 'python'? we can allow it explicitly)
        cfg = make_cfg(self.ws, allowed_commands="python3,python,sleep", timeout_seconds=1, max_output_bytes=1024)
        # pick a python that exists
        py = sys.executable
        # allowlist checks the command name as passed; so use basename
        cfg.allowed_commands.add(os.path.basename(py))
        with self.assertRaises(srv.TimeoutErrorSandbox) as ctx:
            srv.tool_executar_comando(cfg, {"command": os.path.basename(py), "args": ["-c", "import time; time.sleep(5)"]})
        self.assertEqual(ctx.exception.code, "TIMEOUT")

    def test_truncation(self):
        cfg = make_cfg(self.ws, allowed_commands="python3,python", timeout_seconds=5, max_output_bytes=128)
        cfg.allowed_commands.add(os.path.basename(sys.executable))
        res = srv.tool_executar_comando(cfg, {"command": os.path.basename(sys.executable), "args": ["-c", "print('A'*500)"]})
        self.assertTrue(res["stdout_truncated"])
        self.assertLessEqual(len(res["stdout"].encode("utf-8")), 128)

    def test_ler_arquivo_ok(self):
        p = Path(self.ws, "hello.txt")
        p.write_text("conteudo", encoding="utf-8")
        res = srv.tool_ler_arquivo(self.cfg, {"path": "hello.txt"})
        self.assertEqual(res["content"], "conteudo")
        self.assertFalse(res["truncated"])

    def test_ler_arquivo_escape_blocked(self):
        with self.assertRaises(srv.JailError):
            srv.tool_ler_arquivo(self.cfg, {"path": "../etc/passwd"})

    def test_ler_arquivo_symlink_escape_blocked(self):
        outside = tempfile.TemporaryDirectory()
        try:
            secret = Path(outside.name, "secret.txt")
            secret.write_text("segredo")
            link = Path(self.ws, "leak.txt")
            link.symlink_to(str(secret))
            with self.assertRaises(srv.JailError):
                srv.tool_ler_arquivo(self.cfg, {"path": "leak.txt"})
        finally:
            outside.cleanup()

    def test_escrever_arquivo_ok(self):
        res = srv.tool_escrever_arquivo(self.cfg, {"path": "out.txt", "content": "ola"})
        self.assertTrue(res["ok"])
        self.assertEqual(Path(self.ws, "out.txt").read_text(encoding="utf-8"), "ola")

    def test_escrever_arquivo_escape_blocked(self):
        with self.assertRaises(srv.JailError):
            srv.tool_escrever_arquivo(self.cfg, {"path": "../evil.txt", "content": "x"})

    def test_escrever_arquivo_symlink_blocked(self):
        outside = tempfile.TemporaryDirectory()
        try:
            target = Path(outside.name, "target.txt")
            target.write_text("original")
            link = Path(self.ws, "link.txt")
            link.symlink_to(str(target))
            with self.assertRaises((srv.JailError, srv.ToolError)):
                srv.tool_escrever_arquivo(self.cfg, {"path": "link.txt", "content": "pwned"})
            # original must remain untouched
            self.assertEqual(target.read_text(), "original")
        finally:
            outside.cleanup()

    def test_git_status_readonly(self):
        # init a git repo in workspace
        subprocess.run(["git", "init"], cwd=self.ws, check=True, capture_output=True)
        res = srv.tool_git_status(self.cfg, {})
        self.assertIn("exit_code", res)
        self.assertEqual(res["exit_code"], 0)

    def test_git_log_readonly(self):
        subprocess.run(["git", "init"], cwd=self.ws, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=self.ws, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "T"], cwd=self.ws, check=True, capture_output=True)
        p = Path(self.ws, "f.txt")
        p.write_text("x")
        subprocess.run(["git", "add", "f.txt"], cwd=self.ws, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=self.ws, check=True, capture_output=True)
        res = srv.tool_git_log(self.cfg, {"max_count": 5})
        self.assertEqual(res["exit_code"], 0)
        self.assertIn("init", res["stdout"])


class TestHTTPIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = self.tmp.name
        # init git repo for git tools
        subprocess.run(["git", "init"], cwd=self.ws, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=self.ws, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "T"], cwd=self.ws, check=True, capture_output=True)
        (Path(self.ws) / "seed.txt").write_text("seed")
        subprocess.run(["git", "add", "seed.txt"], cwd=self.ws, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "seed"], cwd=self.ws, check=True, capture_output=True)

        self.cfg = make_cfg(self.ws, allowed_commands="echo,printf", timeout_seconds=2, max_output_bytes=256, port=8765)
        self.audit = srv.AuditLogger(self.cfg.audit_log_path)
        self.server = srv.SandboxHTTPServer(("127.0.0.1", 0), self.cfg, self.audit)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def rpc(self, payload, token="test-token-123", content_type="application/json"):
        body = json.dumps(payload).encode("utf-8")
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Content-Type": content_type, "Content-Length": str(len(body))}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        conn.request("POST", "/rpc", body=body, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        conn.close()
        return resp.status, json.loads(raw.decode("utf-8"))

    def test_no_token_401(self):
        status, data = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "ping"}, token=None)
        self.assertEqual(status, 401)
        self.assertEqual(data["error"]["data"]["code"], "AUTH_UNAUTHORIZED")

    def test_bad_token_401(self):
        status, data = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "ping"}, token="wrong")
        self.assertEqual(status, 401)
        self.assertEqual(data["error"]["data"]["code"], "AUTH_UNAUTHORIZED")

    def test_initialize_ok(self):
        status, data = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(status, 200)
        self.assertEqual(data["result"]["serverInfo"]["name"], "mcp-sandbox")

    def test_tools_list(self):
        status, data = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
        self.assertEqual(status, 200)
        names = [t["name"] for t in data["result"]["tools"]]
        self.assertIn("executar_comando", names)
        self.assertIn("ler_arquivo", names)

    def test_tools_call_echo_ok_and_audit_logged(self):
        status, data = self.rpc({
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "executar_comando", "arguments": {"command": "echo", "args": ["hi"]}, "contract_id": "CTR-001"}
        })
        self.assertEqual(status, 200)
        self.assertFalse(data["result"]["isError"])
        # audit log
        log = Path(self.cfg.audit_log_path).read_text()
        self.assertIn("CTR-001", log)
        self.assertIn("executar_comando", log)
        self.assertIn('"result":"ok"', log)
        # no token in log
        self.assertNotIn("test-token-123", log)

    def test_command_not_allowlisted(self):
        status, data = self.rpc({
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "executar_comando", "arguments": {"command": "rm", "args": ["-rf", "/"]}, "contract_id": "CTR-002"}
        })
        self.assertEqual(status, 403)
        self.assertEqual(data["error"]["data"]["code"], "ALLOWLIST_DENIED")
        log = Path(self.cfg.audit_log_path).read_text()
        self.assertIn("CTR-002", log)
        self.assertIn("ALLOWLIST_DENIED", log)

    def test_unknown_tool_denied(self):
        status, data = self.rpc({
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "hack", "arguments": {}, "contract_id": "CTR-003"}
        })
        self.assertEqual(status, 403)
        self.assertEqual(data["error"]["data"]["code"], "ALLOWLIST_DENIED")

    def test_unknown_argument_rejected_no_effect(self):
        # try to write a file but include unknown arg -> must fail and not create file
        status, data = self.rpc({
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "escrever_arquivo", "arguments": {"path": "x.txt", "content": "hi", "mode": "w"}, "contract_id": "CTR-004"}
        })
        self.assertEqual(status, 400)
        self.assertEqual(data["error"]["data"]["code"], "VALIDATION_ERROR")
        self.assertFalse((Path(self.ws) / "x.txt").exists())

    def test_path_escape_blocked(self):
        status, data = self.rpc({
            "jsonrpc": "2.0", "id": 6, "method": "tools/call",
            "params": {"name": "ler_arquivo", "arguments": {"path": "../../etc/passwd"}, "contract_id": "CTR-005"}
        })
        self.assertEqual(status, 403)
        self.assertEqual(data["error"]["data"]["code"], "JAIL_VIOLATION")

    def test_symlink_escape_blocked(self):
        outside = tempfile.TemporaryDirectory()
        try:
            secret = Path(outside.name, "s.txt")
            secret.write_text("topsecret")
            link = Path(self.ws, "link")
            link.symlink_to(str(secret))
            status, data = self.rpc({
                "jsonrpc": "2.0", "id": 7, "method": "tools/call",
                "params": {"name": "ler_arquivo", "arguments": {"path": "link"}, "contract_id": "CTR-006"}
            })
            self.assertEqual(status, 403)
            self.assertEqual(data["error"]["data"]["code"], "JAIL_VIOLATION")
        finally:
            outside.cleanup()

    def test_timeout_typed(self):
        # configure a server with python allowed and short timeout
        cfg = make_cfg(self.ws, allowed_commands=os.path.basename(sys.executable), timeout_seconds=1, max_output_bytes=1024,
                       audit_log=os.path.join(self.ws, "audit2.log"), port=8765)
        audit = srv.AuditLogger(cfg.audit_log_path)
        server = srv.SandboxHTTPServer(("127.0.0.1", 0), cfg, audit)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        t.start()
        try:
            body = json.dumps({
                "jsonrpc": "2.0", "id": 8, "method": "tools/call",
                "params": {"name": "executar_comando", "arguments": {"command": os.path.basename(sys.executable), "args": ["-c", "import time; time.sleep(5)"]}, "contract_id": "CTR-007"}
            }).encode()
            conn = HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("POST", "/rpc", body=body, headers={"Content-Type": "application/json", "Content-Length": str(len(body)), "Authorization": "Bearer test-token-123"})
            resp = conn.getresponse()
            data = json.loads(resp.read().decode())
            conn.close()
            self.assertEqual(resp.status, 408)
            self.assertEqual(data["error"]["data"]["code"], "TIMEOUT")
        finally:
            server.shutdown()
            server.server_close()
            t.join(timeout=2)

    def test_truncation_signaled(self):
        cfg = make_cfg(self.ws, allowed_commands=os.path.basename(sys.executable), timeout_seconds=5, max_output_bytes=128,
                       audit_log=os.path.join(self.ws, "audit3.log"), port=8765)
        audit = srv.AuditLogger(cfg.audit_log_path)
        server = srv.SandboxHTTPServer(("127.0.0.1", 0), cfg, audit)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        t.start()
        try:
            body = json.dumps({
                "jsonrpc": "2.0", "id": 9, "method": "tools/call",
                "params": {"name": "executar_comando", "arguments": {"command": os.path.basename(sys.executable), "args": ["-c", "print('X'*500)"]}, "contract_id": "CTR-008"}
            }).encode()
            conn = HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("POST", "/rpc", body=body, headers={"Content-Type": "application/json", "Content-Length": str(len(body)), "Authorization": "Bearer test-token-123"})
            resp = conn.getresponse()
            data = json.loads(resp.read().decode())
            conn.close()
            self.assertEqual(resp.status, 200)
            result = json.loads(data["result"]["content"][0]["text"])
            self.assertTrue(result["stdout_truncated"])
        finally:
            server.shutdown()
            server.server_close()
            t.join(timeout=2)

    def test_missing_contract_id_rejected(self):
        status, data = self.rpc({
            "jsonrpc": "2.0", "id": 10, "method": "tools/call",
            "params": {"name": "git_status", "arguments": {}}
        })
        self.assertEqual(status, 400)
        self.assertEqual(data["error"]["data"]["code"], "VALIDATION_ERROR")

    def test_unknown_top_level_field_rejected(self):
        status, data = self.rpc({
            "jsonrpc": "2.0", "id": 11, "method": "ping", "params": {}, "evil": True
        })
        self.assertEqual(status, 400)
        self.assertEqual(data["error"]["data"]["code"], "VALIDATION_ERROR")
