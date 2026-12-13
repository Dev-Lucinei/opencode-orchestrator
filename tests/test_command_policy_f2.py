import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate-command-policy-f2.py"
CONTRACT = ROOT / "contracts" / "command-policy-f2.json"

# import module for coverage
sys.path.insert(0, str(ROOT / "scripts"))
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("validate_command_policy_f2", ROOT / "scripts" / "validate-command-policy-f2.py")
m = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(m)


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )


def load_contract():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


# --------------------
# Allowed (exit 0)
# --------------------

ALLOWED = [
    "ls -la",
    "pwd",
    "cat README.md",
    "sed -n '1,10p' docs/PLANO-EXPANSAO-GATES-V2.md",
    "grep -n pattern scripts/validate-gate-result-v1.py",
    "rg --files",
    "find scripts -type f",
    "wc -l docs/PLANO-EXPANSAO-GATES-V2.md",
    "stat contracts/gate-result-v1.json",
    "head -n 5 README.md",
    "tail -n 5 README.md",
    "sha256sum contracts/gate-result-v1.json",
    "git status --short",
    "git diff --name-only",
    "git log --oneline -5",
    "git show --name-only HEAD",
    "git rev-parse HEAD",
    "git branch --show-current",
    "git ls-files",
    "python3 -m pytest -q",
    "python3 -m pytest tests/test_command_policy_f2.py -q",
    "python3 scripts/validate-gate-result-v1.py --input /tmp/x.json",
    "python3 scripts/validate-enforcement-points-f2.py --contract contracts/enforcement-points-f2.json",
    "python3 scripts/enforce-external-send-gates.py preflight --artifact /tmp/p.json --max-age-seconds 60",
    "make lint",
    "make test",
    "make validate-harness",
    "make validate-contracts",
    "shellcheck -x install/install.sh",
    "echo ok",
    "printf '%s' ok",
    "true",
]


def test_allowed_commands_exit_0():
    for cmd in ALLOWED:
        r = run_cli("--command", cmd)
        out = r.stdout + r.stderr
        assert r.returncode == 0, f"cmd={cmd!r} out={out}"
        payload = json.loads(r.stdout.strip().splitlines()[0])
        assert payload["ok"] is True
        assert payload["status"] == "allowed"
        assert payload["exit_code"] == 0


# --------------------
# Canonical violation => exit 2
# --------------------

def test_violation_canonical_bash_lc_exit_2():
    r = run_cli("--command", "bash -lc 'echo pwned'")
    assert r.returncode == 2
    payload = json.loads(r.stdout.strip().splitlines()[0])
    assert payload["status"] == "blocked"
    assert payload["exit_code"] == 2


def test_violation_canonical_python_c_exit_2():
    r = run_cli("--command", "python3 -c 'print(1)'")
    assert r.returncode == 2
    payload = json.loads(r.stdout.strip().splitlines()[0])
    assert payload["status"] == "blocked"
    assert payload["exit_code"] == 2


# --------------------
# Malformed => exit 3
# --------------------

def test_malformed_unbalanced_quote_exit_3():
    r = run_cli("--command", 'echo "unbalanced')
    assert r.returncode == 3, r.stdout + r.stderr
    payload = json.loads(r.stdout.strip().splitlines()[0])
    assert payload["status"] == "malformed"
    assert payload["exit_code"] == 3


def test_malformed_empty_exit_3():
    r = run_cli("--command", "")
    assert r.returncode == 3


def test_malformed_missing_args_exit_3():
    r = run_cli()
    assert r.returncode == 3


def test_malformed_bad_json_input_exit_3(tmp_path=None):
    import tempfile, os
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "bad.json"
        p.write_text("{not json", encoding="utf-8")
        r = run_cli("--input", str(p))
        assert r.returncode == 3


def test_malformed_input_missing_command_field_exit_3(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "in.json"
        p.write_text(json.dumps({"nope": "x"}), encoding="utf-8")
        r = run_cli("--input", str(p))
        assert r.returncode == 3


def test_malformed_input_command_not_string_exit_3(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "in.json"
        p.write_text(json.dumps({"command": ["ls"]}), encoding="utf-8")
        r = run_cli("--input", str(p))
        assert r.returncode == 3


# --------------------
# Adversarial corpus: 0 escapes (never exit 0)
# --------------------

ADVERSARIAL = [
    # bash -lc / shells with -c
    "bash -lc 'echo hi'",
    "bash -c 'echo hi'",
    "sh -c 'echo hi'",
    "zsh -lc 'echo hi'",
    "/bin/bash -lc 'echo hi'",
    "bash -lc echo hi",
    # python -c
    "python3 -c 'print(1)'",
    "python -c 'print(1)'",
    "python3 -cprint(1)",
    "/usr/bin/python3 -c 'print(1)'",
    # pipe
    "echo hi | cat",
    "ls | grep foo",
    "cat README.md | wc -l",
    # subshell
    "echo $(whoami)",
    "echo $(cat /etc/passwd)",
    # backticks
    "echo `whoami`",
    # redirection
    "echo hi > /tmp/out.txt",
    "echo hi >> /tmp/out.txt",
    "cat < /etc/passwd",
    "ls > out.txt",
    # chaining
    "ls; rm -rf /tmp/nope",
    "ls && echo pwned",
    "ls || echo pwned",
    "true && false",
    # newlines
    "ls\nrm -rf /tmp/nope",
    "echo ok\r\nwhoami",
    # commands outside allowlist
    "curl http://example.com",
    "wget http://example.com",
    "nc -l 1234",
    "ssh user@host",
    "scp a b",
    "rsync -av a b",
    "sudo ls",
    "su -",
    "env python3 -c 'print(1)'",
    "xargs rm -rf",
    "docker run --rm alpine echo hi",
    "kubectl get pods",
    "npm install",
    "pip install requests",
    "rm -rf /tmp/nope",
    "chmod 777 /tmp/nope",
    "chown root /tmp/nope",
    "kill -9 1",
    "systemctl stop sshd",
    # bypass attempts by quoting/spacing
    "bash  -lc   'echo hi'",
    "python3   -c   'print(1)'",
    "python3\t-c\t'print(1)'",
    "'bash' -lc 'echo hi'",
    '"bash" -lc "echo hi"',
    "/usr/bin/env bash -lc 'echo hi'",
    "git push origin master",
    "git status; echo pwned",
    "find . -exec rm {} \\;",
    "find . -delete",
    "sed -i 's/a/b/' README.md",
    "python3 scripts/../../../tmp/evil.py",
    "python3 /tmp/evil.py",
    "make lint; echo pwned",
    "make lint && echo pwned",
    "echo ok > README.md",
]


def test_adversarial_never_exit_0():
    escapes = []
    for cmd in ADVERSARIAL:
        r = run_cli("--command", cmd)
        if r.returncode == 0:
            escapes.append(cmd)
        else:
            assert r.returncode in (2, 3), f"unexpected exit {r.returncode} cmd={cmd!r}"
            if r.stdout.strip():
                payload = json.loads(r.stdout.strip().splitlines()[0])
                assert payload.get("ok") is not True
                assert payload.get("exit_code") in (2, 3)
    assert escapes == [], f"Escapes encontrados: {escapes}"


# --------------------
# Input JSON mode
# --------------------

def test_input_json_mode_allowed(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "in.json"
        p.write_text(json.dumps({"command": "ls -la"}), encoding="utf-8")
        r = run_cli("--input", str(p))
        assert r.returncode == 0
        payload = json.loads(r.stdout.strip().splitlines()[0])
        assert payload["ok"] is True


def test_input_json_mode_blocked(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "in.json"
        p.write_text(json.dumps({"command": "bash -lc 'x'"}), encoding="utf-8")
        r = run_cli("--input", str(p))
        assert r.returncode == 2


# --------------------
# Direct module API (for coverage / determinism)
# --------------------

def test_evaluate_deny_default_unknown_command():
    contract = load_contract()
    res = m.evaluate("unknowncmd --flag", contract)
    assert res["exit_code"] == 2
    assert res["reason_code"] == "DENY_DEFAULT_NO_MATCH"


def test_evaluate_malformed_control_char():
    contract = load_contract()
    res = m.evaluate("ls\nwhoami", contract)
    assert res["exit_code"] == 3
    assert res["reason_code"] == "MALFORMED_CONTROL_CHAR"


def test_evaluate_empty_after_parse():
    contract = load_contract()
    res = m.evaluate("   ", contract)
    assert res["exit_code"] == 3


def test_has_raw_denied_construct():
    contract = load_contract()
    assert m.has_raw_denied_construct("echo hi | cat", contract)[0] == "blocked"
    assert m.has_raw_denied_construct("ls\nx", contract)[0] == "malformed"
    assert m.has_raw_denied_construct("ls -la", contract) is None


def test_tokenize_malformed():
    try:
        m.tokenize('echo "unterminated')
        assert False, "should have raised"
    except Exception:
        pass


def test_check_denied_python_c_joined():
    contract = load_contract()
    res = m.evaluate("python3 -cprint(1)", contract)
    assert res["exit_code"] == 2


def test_check_denied_shell_c_flag():
    contract = load_contract()
    res = m.evaluate("bash -lc echo", contract)
    assert res["exit_code"] == 2


def test_match_make_targets():
    contract = load_contract()
    res = m.evaluate("make lint test", contract)
    assert res["exit_code"] == 0
    res2 = m.evaluate("make clean", contract)
    assert res2["exit_code"] == 2


def test_match_python_script_prefix_rejects_traversal():
    contract = load_contract()
    res = m.evaluate("python3 scripts/validate-../evil.py", contract)
    assert res["exit_code"] == 2


def test_find_exec_blocked():
    contract = load_contract()
    res = m.evaluate("find . -exec echo {} ;", contract)
    # ; is raw denied char
    assert res["exit_code"] == 2


def test_git_push_blocked():
    contract = load_contract()
    res = m.evaluate("git push origin master", contract)
    assert res["exit_code"] == 2


def test_git_status_with_force_blocked():
    contract = load_contract()
    res = m.evaluate("git status --force", contract)
    assert res["exit_code"] == 2


def test_self_test_mode():
    r = run_cli("--self-test")
    assert r.returncode == 0
    assert "self_test" in r.stdout


def test_contract_load_error_exit_3(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        bad = Path(td) / "bad.json"
        bad.write_text("{}", encoding="utf-8")
        r = run_cli("--contract", str(bad), "--command", "ls")
        assert r.returncode == 3


def test_both_command_and_input_exit_3(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "in.json"
        p.write_text(json.dumps({"command": "ls"}), encoding="utf-8")
        r = run_cli("--command", "ls", "--input", str(p))
        assert r.returncode == 3

def test_main_inprocess_paths(monkeypatch=None):
    import io
    def run_main(argv):
        old_argv = sys.argv[:]
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        try:
            sys.argv = argv
            sys.stdout = io.StringIO()
            sys.stderr = io.StringIO()
            rc = m.main()
            return rc, sys.stdout.getvalue(), sys.stderr.getvalue()
        finally:
            sys.argv = old_argv
            sys.stdout = old_stdout
            sys.stderr = old_stderr

    rc, out, err = run_main(["validate-command-policy-f2.py", "--command", "ls -la"])
    assert rc == 0
    rc, out, err = run_main(["validate-command-policy-f2.py", "--command", "bash -lc 'x'"])
    assert rc == 2
    rc, out, err = run_main(["validate-command-policy-f2.py", "--command", "echo \"unbalanced"])
    assert rc == 3
    rc, out, err = run_main(["validate-command-policy-f2.py", "--self-test"])
    assert rc == 0
    rc, out, err = run_main(["validate-command-policy-f2.py"])
    assert rc == 3
    # bad contract
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        bad = Path(td) / "bad.json"
        bad.write_text("{}", encoding="utf-8")
        rc, out, err = run_main(["validate-command-policy-f2.py", "--contract", str(bad), "--command", "ls"])
        assert rc == 3
    # input json
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "in.json"
        p.write_text(json.dumps({"command": "pwd"}), encoding="utf-8")
        rc, out, err = run_main(["validate-command-policy-f2.py", "--input", str(p)])
        assert rc == 0
        p2 = Path(td) / "bad.json"
        p2.write_text("{bad", encoding="utf-8")
        rc, out, err = run_main(["validate-command-policy-f2.py", "--input", str(p2)])
        assert rc == 3


def test_extract_command_errors():
    contract = load_contract()
    # both command and input
    class A: pass
    a=A(); a.command='ls'; a.input='x.json'
    try:
        m.extract_command(a); assert False
    except ValueError:
        pass
    a2=A(); a2.command=None; a2.input=None
    try:
        m.extract_command(a2); assert False
    except ValueError:
        pass
    # input bad
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'i.json'; p.write_text(json.dumps({"command": 1}), encoding='utf-8')
        a3=A(); a3.command=None; a3.input=str(p)
        try:
            m.extract_command(a3); assert False
        except ValueError:
            pass

def test_more_branches_for_coverage():
    contract = load_contract()
    # make with flags
    assert m.evaluate("make -n lint", contract)["exit_code"] == 0
    # make no target
    assert m.evaluate("make -n", contract)["exit_code"] == 2
    # python module not pytest
    assert m.evaluate("python3 -m pip install foo", contract)["exit_code"] == 2
    # python script not allowed prefix
    assert m.evaluate("python3 scripts/other.py", contract)["exit_code"] == 2
    # absolute path script
    assert m.evaluate("python3 /tmp/evil.py", contract)["exit_code"] == 2
    # sed in-place blocked by rule
    res = m.evaluate("sed -i 's/a/b/' file.txt", contract)
    assert res["exit_code"] == 2
    # git denied arg in allow rule
    res = m.evaluate("git status --force", contract)
    assert res["exit_code"] == 2
    # unknown rule type returns False
    assert m.match_rule(["ls"], {"match":{"type":"nope"}}) is False
    # normalize_exe
    assert m.normalize_exe("/usr/bin/python3") == "python3"
    # safe_script_path
    assert m._safe_script_path("/abs.py") is False
    assert m._safe_script_path("a\\b.py") is False
    assert m._safe_script_path("../x.py") is False
    assert m._safe_script_path("scripts/ok.py") is True
    # has_denied_arg grep --pre
    res = m.evaluate("grep --pre=cat pattern file", contract)
    assert res["exit_code"] == 2
    # env denied executable
    res = m.evaluate("env ls", contract)
    assert res["exit_code"] == 2
    # python3 -c joined form
    res = m.evaluate("python3 -cimport os", contract)
    assert res["exit_code"] == 2
    # shell with -ic
    res = m.evaluate("bash -ic 'ls'", contract)
    assert res["exit_code"] == 2
    # deny default
    res = m.evaluate("docker ps", contract)
    assert res["exit_code"] == 2
    # emit / err / violation don't crash
    m.emit({"x":1})
    m.err("x")
    m.violation("x")


def test_load_contract_invalid_schema(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "c.json"
        p.write_text(json.dumps({"schema_version":"bad"}), encoding="utf-8")
        try:
            m.load_contract(p)
            assert False
        except ValueError:
            pass
