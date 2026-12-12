import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate-enforcement-points-f2.py"
CONTRACT = ROOT / "contracts" / "enforcement-points-f2.json"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_enforcement_points_contract_valid():
    r = run_cli("--contract", str(CONTRACT))
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "OK enforcement-points-f2" in out


def test_contract_has_runtime_lacuna_and_global_declaration():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert "[LACUNA runtime]" in data["global_declaration"]
    assert "detect" in data["global_declaration"].lower()
    assert "possível" in data["global_declaration"].lower() or "possivel" in data["global_declaration"].lower()
    assert data["runtime_lacuna"]["id"] == "LACUNA_RUNTIME"
    assert data["runtime_lacuna"]["status"] == "open_by_design"


def test_contract_covers_required_gates_and_families():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    names = {g["gate_name"] for g in data["gates"]}
    families = {g["family"] for g in data["gates"]}
    for required in ("RC-A-preflight", "RC-A-retry-guard", "RC-B-hash", "RC-B-approval", "RC-B-fingerprint", "RC-C-plan-gate", "RC-D-bundle", "F2-command-policy"):
        assert required in names
    for fam in ("RC-A", "RC-B", "RC-C", "RC-D", "F2-M7"):
        assert fam in families


def test_contract_frozen_pr23_scripts_declared():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert set(data["frozen_pr23_scripts"]) == {
        "scripts/enforce-external-send-gates.py",
        "scripts/external_send_harness.py",
    }
    for g in data["gates"]:
        if g["frozen_pr23"]:
            assert g["owner_script"] in data["frozen_pr23_scripts"]


def test_violation_and_malformed_semantics():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    for g in data["gates"]:
        assert g["on_violation"]["exit_code"] == 2
        assert g["on_malformed"]["exit_code"] == 3
        assert g["on_violation"]["side_effect_allowed"] is False
        assert g["on_malformed"]["side_effect_allowed"] is False


def test_invalid_contract_missing_lacuna(tmp_path=None):
    import tempfile
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    data["global_declaration"] = "sem lacuna"
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "bad.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        r = run_cli("--contract", str(p))
        assert r.returncode == 2
        assert "VIOLATION" in r.stderr


def test_invalid_contract_bad_schema(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "bad.json"
        p.write_text(json.dumps({"schema_version": "nope"}), encoding="utf-8")
        r = run_cli("--contract", str(p))
        # missing gates -> exit 3 per validator
        assert r.returncode in (2, 3)


def test_malformed_contract_file_exit_3(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "bad.json"
        p.write_text("{broken", encoding="utf-8")
        r = run_cli("--contract", str(p))
        assert r.returncode == 3

# ---- import-level coverage ----
sys.path.insert(0, str(ROOT / "scripts"))
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("validate_enforcement_points_f2", ROOT / "scripts" / "validate-enforcement-points-f2.py")
mev = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(mev)


def test_module_load_json_and_main_smoke(monkeypatch=None, tmp_path=None):
    import tempfile
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "ok.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        old = sys.argv[:]
        try:
            sys.argv = ["validate-enforcement-points-f2.py", "--contract", str(p)]
            assert mev.main() == 0
        finally:
            sys.argv = old


def test_module_main_invalid(monkeypatch=None, tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "bad.json"
        p.write_text(json.dumps({"schema_version": "bad", "gates": []}), encoding="utf-8")
        old = sys.argv[:]
        try:
            sys.argv = ["validate-enforcement-points-f2.py", "--contract", str(p)]
            assert mev.main() == 3
        finally:
            sys.argv = old


def test_module_main_missing_file(monkeypatch=None, tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        old = sys.argv[:]
        try:
            sys.argv = ["validate-enforcement-points-f2.py", "--contract", str(Path(td) / "nope.json")]
            assert mev.main() == 3
        finally:
            sys.argv = old

def test_module_main_violation_output(monkeypatch=None, tmp_path=None):
    import tempfile, io
    data = json.loads(CONTRACT.read_text(encoding='utf-8'))
    data['gates'][0]['mode_expected'] = 'bad'
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / 'bad.json'
        p.write_text(json.dumps(data), encoding='utf-8')
        old = sys.argv[:]; old_stdout=sys.stdout; old_stderr=sys.stderr
        try:
            sys.argv=['x','--contract',str(p)]
            sys.stdout=io.StringIO(); sys.stderr=io.StringIO()
            rc=mev.main()
        finally:
            sys.argv=old; sys.stdout=old_stdout; sys.stderr=old_stderr
        assert rc == 2

def test_module_main_not_object(monkeypatch=None, tmp_path=None):
    import tempfile, io
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / 'bad.json'
        p.write_text(json.dumps([1,2]), encoding='utf-8')
        old = sys.argv[:]; old_stdout=sys.stdout; old_stderr=sys.stderr
        try:
            sys.argv=['x','--contract',str(p)]
            sys.stdout=io.StringIO(); sys.stderr=io.StringIO()
            rc=mev.main()
        finally:
            sys.argv=old; sys.stdout=old_stdout; sys.stderr=old_stderr
        assert rc == 3
