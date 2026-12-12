#!/usr/bin/env python3
"""Valida/aplica Command Policy F2 (M7/V2-R2) — parser canônico deny-default.

Não executa o comando. Apenas parseia e decide allow/block/malformed.

Exit: 0 permitido; 2 bloqueado por política; 3 malformado/uso/erro.
"""
from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path
from typing import Any

CONTRACT_PATH = Path(__file__).resolve().parents[1] / "contracts" / "command-policy-f2.json"

RAW_DENY_CHARS = set("|;&><()")
RAW_DENY_SUBSTRINGS = ["\n", "\r", "\x00", "`", "$(", "${", "|&"]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def emit(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, sort_keys=True) + "\n")


def err(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)


def violation(msg: str) -> None:
    print(f"BLOCKED: {msg}", file=sys.stderr)


def load_contract(path: Path) -> dict[str, Any]:
    data = load_json(path)
    if not isinstance(data, dict) or data.get("schema_version") != "command-policy-f2.v1":
        raise ValueError("contrato command-policy-f2 inválido ou schema_version inesperado")
    return data


def extract_command(args: argparse.Namespace) -> str:
    if args.command is not None and args.input is not None:
        raise ValueError("use apenas --command ou --input")
    if args.command is not None:
        if not isinstance(args.command, str):
            raise ValueError("command deve ser string")
        return args.command
    if args.input is not None:
        data = load_json(Path(args.input))
        if not isinstance(data, dict) or "command" not in data:
            raise ValueError("input JSON deve ser objeto com campo 'command'")
        cmd = data["command"]
        if not isinstance(cmd, str):
            raise ValueError("campo command deve ser string")
        return cmd
    raise ValueError("forneça --command ou --input")


def has_raw_denied_construct(command: str, contract: dict[str, Any]) -> tuple[str, str] | None:
    """Return (kind, detail) where kind is 'blocked' or 'malformed'."""
    # control chars (except tab) => malformed
    for i, c in enumerate(command):
        if ord(c) < 32 and c not in ("\t",):
            return ("malformed", f"control_char:0x{ord(c):02x}@{i}")
    deny = contract.get("deny_patterns", {})
    for s in deny.get("raw_substrings", RAW_DENY_SUBSTRINGS):
        if s in command:
            # newlines/null already handled as control chars
            return ("blocked", f"raw_substring:{repr(s)}")
    for ch in deny.get("raw_chars", list(RAW_DENY_CHARS)):
        if ch in command:
            return ("blocked", f"raw_char:{repr(ch)}")
    return None


def tokenize(command: str) -> list[str]:
    # shlex is deterministic parser (no execution). POSIX mode.
    tokens = shlex.split(command, posix=True)
    return tokens


def normalize_exe(token: str) -> str:
    # deny path tricks by normalizing basename but keep original for reporting
    name = Path(token).name
    return name


def match_exe_in(tokens: list[str], spec: dict[str, Any]) -> bool:
    exe = normalize_exe(tokens[0])
    return exe in set(spec.get("executables", []))


def match_exe_args_prefix(tokens: list[str], spec: dict[str, Any]) -> bool:
    exe = normalize_exe(tokens[0])
    if exe != spec.get("exe"):
        return False
    allowed = set(spec.get("allowed_subcommands", []))
    if len(tokens) < 2:
        return False
    return tokens[1] in allowed


def match_python_module(tokens: list[str], spec: dict[str, Any]) -> bool:
    exe = normalize_exe(tokens[0])
    if exe != spec.get("exe"):
        return False
    # python3 -m pytest ...
    if len(tokens) >= 3 and tokens[1] == "-m" and tokens[2] == spec.get("module"):
        return True
    return False


def _safe_script_path(script: str) -> bool:
    # reject path traversal / absolute oddities
    if script.startswith("/"):
        return False
    if "\\" in script:
        return False
    parts = Path(script).parts
    if any(p in ("..", ".") for p in parts):
        return False
    if ".." in script:
        return False
    # must look like a repo-relative script file
    return script.endswith(".py")


def match_python_script_prefixes(tokens: list[str], spec: dict[str, Any]) -> bool:
    exe = normalize_exe(tokens[0])
    if exe != spec.get("exe"):
        return False
    if len(tokens) < 2:
        return False
    # direct script: python3 scripts/validate-foo.py ...
    script = tokens[1]
    if not _safe_script_path(script):
        return False
    prefixes = spec.get("path_prefixes", [])
    return any(script.startswith(p) for p in prefixes)


def match_make_targets(tokens: list[str], spec: dict[str, Any]) -> bool:
    exe = normalize_exe(tokens[0])
    if exe != spec.get("exe"):
        return False
    allowed = set(spec.get("allowed_targets", []))
    # make [opts] target...  - allow only simple targets (no var assignments with shell metachar impossible due to raw check)
    targets = [t for t in tokens[1:] if not t.startswith("-")]
    if not targets:
        return False
    return all(t in allowed for t in targets)


def match_rule(tokens: list[str], rule: dict[str, Any]) -> bool:
    spec = rule.get("match", {})
    typ = spec.get("type")
    if typ == "exe_in":
        return match_exe_in(tokens, spec)
    if typ == "exe_args_prefix":
        return match_exe_args_prefix(tokens, spec)
    if typ == "python_module":
        return match_python_module(tokens, spec)
    if typ == "python_script_prefixes":
        return match_python_script_prefixes(tokens, spec)
    if typ == "make_targets":
        return match_make_targets(tokens, spec)
    return False


def has_denied_arg(tokens: list[str], rule: dict[str, Any]) -> str | None:
    deny_args = set(rule.get("deny_args_contains", []))
    for tok in tokens[1:]:
        if tok in deny_args:
            return tok
    # global hardening for specific commands
    exe = normalize_exe(tokens[0])
    if exe == "find":
        for bad in ("-exec", "-execdir", "-delete", "-ok", "-okdir"):
            if bad in tokens[1:]:
                return bad
    if exe == "sed":
        # block in-place
        for tok in tokens[1:]:
            if tok == "-i" or tok.startswith("-i") or tok == "--in-place":
                return tok
    if exe == "grep" or exe == "rg":
        for bad in ("--pre", "--pcre2-unicode"):
            for tok in tokens[1:]:
                if tok == bad or tok.startswith(bad + "="):
                    return bad
    return None


def check_denied_executable_or_args(tokens: list[str], contract: dict[str, Any]) -> str | None:
    deny = contract.get("deny_patterns", {})
    exe = normalize_exe(tokens[0])
    denied_execs = set(deny.get("denied_executables", []))
    if exe in denied_execs:
        return f"denied_executable:{exe}"
    for prefix in deny.get("denied_executable_prefixes", []):
        if exe.startswith(prefix):
            return f"denied_executable_prefix:{prefix}"
    denied_arg_patterns = deny.get("denied_arg_patterns", {})
    if exe in denied_arg_patterns:
        bad_args = set(denied_arg_patterns[exe])
        for tok in tokens[1:]:
            if tok in bad_args:
                return f"denied_arg:{exe}:{tok}"
            # handle combined like python -c"code" not possible after shlex but be safe
            for bad in bad_args:
                if tok == bad or tok.startswith(bad) and bad.startswith("-"):
                    # e.g. -cstuff
                    if tok == bad:
                        return f"denied_arg:{exe}:{tok}"
    # hard block: python*-c anywhere (including joined form)
    if exe == "python" or exe.startswith("python"):
        for tok in tokens[1:]:
            if tok == "-c" or (tok.startswith("-c")):
                return f"denied_arg:{exe}:-c"
    # hard block: shells with -c
    if exe in {"bash", "sh", "zsh", "dash", "ksh", "fish"}:
        for tok in tokens[1:]:
            if tok.startswith("-") and "c" in tok.lstrip("-"):
                return f"denied_arg:{exe}:{tok}"
    return None


def evaluate(command: str, contract: dict[str, Any]) -> dict[str, Any]:
    # 1) raw denied constructs / malformed control chars
    raw_hit = has_raw_denied_construct(command, contract)
    if raw_hit:
        kind, detail = raw_hit
        if kind == "malformed":
            return {
                "ok": False, "gate": "command-policy-f2", "status": "malformed",
                "exit_code": 3, "reason_code": "MALFORMED_CONTROL_CHAR",
                "reason": f"caractere de controle inválido: {detail}",
                "command": command,
            }
        return {
            "ok": False, "gate": "command-policy-f2", "status": "blocked",
            "exit_code": 2, "reason_code": "DENIED_CONSTRUCT",
            "reason": f"construção negada detectada: {detail}",
            "command": command,
        }

    # 2) parse
    try:
        tokens = tokenize(command)
    except Exception as e:  # noqa: BLE001
        return {
            "ok": False, "gate": "command-policy-f2", "status": "malformed",
            "exit_code": 3, "reason_code": "MALFORMED_COMMAND",
            "reason": f"parser rejeitou comando: {e.__class__.__name__}",
            "command": command,
        }

    if not tokens:
        return {
            "ok": False, "gate": "command-policy-f2", "status": "malformed",
            "exit_code": 3, "reason_code": "EMPTY_COMMAND",
            "reason": "comando vazio após parse",
            "command": command,
        }

    # 3) denied executable/arg checks (blocked, exit 2)
    denied = check_denied_executable_or_args(tokens, contract)
    if denied:
        return {
            "ok": False, "gate": "command-policy-f2", "status": "blocked",
            "exit_code": 2, "reason_code": "DENIED_EXEC_OR_ARG",
            "reason": f"executável/arg negado: {denied}",
            "command": command, "tokens": tokens,
        }

    # 4) allowlist (deny-default)
    for rule in contract.get("allowlist", []):
        if match_rule(tokens, rule):
            bad_arg = has_denied_arg(tokens, rule)
            if bad_arg:
                return {
                    "ok": False, "gate": "command-policy-f2", "status": "blocked",
                    "exit_code": 2, "reason_code": "DENIED_ARG_IN_ALLOWRULE",
                    "reason": f"arg negado na regra {rule.get('id')}: {bad_arg}",
                    "command": command, "tokens": tokens, "rule_id": rule.get("id"),
                }
            return {
                "ok": True, "gate": "command-policy-f2", "status": "allowed",
                "exit_code": 0, "reason_code": "ALLOWLIST_MATCH",
                "reason": f"permitido pela regra {rule.get('id')}",
                "command": command, "tokens": tokens, "rule_id": rule.get("id"),
                "action": rule.get("action"),
            }

    return {
        "ok": False, "gate": "command-policy-f2", "status": "blocked",
        "exit_code": 2, "reason_code": "DENY_DEFAULT_NO_MATCH",
        "reason": "deny-default: nenhum match na allowlist",
        "command": command, "tokens": tokens,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--command", help="Comando a avaliar (string)")
    ap.add_argument("--input", help="Arquivo JSON com campo 'command'")
    ap.add_argument("--contract", default=str(CONTRACT_PATH))
    ap.add_argument("--self-test", action="store_true", help="Executa auto-teste mínimo embutido")
    args = ap.parse_args()

    try:
        contract = load_contract(Path(args.contract))
    except Exception as e:  # noqa: BLE001
        err(f"falha ao carregar contrato: {e}")
        return 3

    if args.self_test:
        # minimal smoke; full coverage in pytest
        cases = [
            ("ls -la", 0),
            ("bash -lc 'echo hi'", 2),
            ("python3 -c 'print(1)'", 2),
            ("echo hi | cat", 2),
        ]
        for cmd, expected in cases:
            r = evaluate(cmd, contract)
            if r["exit_code"] != expected:
                err(f"self-test falhou: {cmd!r} => {r['exit_code']} esperado {expected}")
                return 2
        emit({"ok": True, "gate": "command-policy-f2", "status": "pass", "self_test": "ok"})
        return 0

    try:
        command = extract_command(args)
    except Exception as e:  # noqa: BLE001
        err(str(e))
        return 3

    result = evaluate(command, contract)
    emit(result)
    return int(result["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
