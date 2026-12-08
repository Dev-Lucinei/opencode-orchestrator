"""Testes do check externo do loop de mapeamento de implementação."""

import json
import os
import subprocess
import sys

SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "scripts",
    "implementation-audit.py",
)

IMPL_HEADER = (
    "| id | categoria | item | status | evidencia | call | test | ausencia | revisor | revisor_status | decisao |\n"
    "|---|---|---|---|---|---|---|---|---|---|---|\n"
)


def _fm_row(entry_id, category, item):
    return "| %s | %s | %s | file:AGENTS.md | verificado |" % (entry_id, category, item)


def _impl_row(entry_id, category, item, status="nao_classificado", evidencia="-", call="-",
              test="-", ausencia="-", revisor="-", revisor_status="-", decisao="-"):
    return "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
        entry_id, category, item, status, evidencia, call, test,
        ausencia, revisor, revisor_status, decisao,
    )


def _make_root(tmp_path, fm_rows, impl_rows, files=None, fmap_exit=0, with_fmap_script=True):
    root = tmp_path
    for rel in ["docs", "scripts", "tests"]:
        os.makedirs(root / rel, exist_ok=True)

    fm_table = "\n".join(["| ID | Categoria | Item | Evidência | Status |", "|---|---|---|---|---|"]
                         + list(fm_rows))
    (root / "docs" / "FUNCTIONAL_MAP.md").write_text("# Mapa funcional\n\n" + fm_table + "\n", encoding="utf-8")

    (root / "docs" / "IMPLEMENTATION_MAP.md").write_text(
        "# Mapa de implementação\n\n" + IMPL_HEADER + "\n".join(impl_rows) + "\n", encoding="utf-8"
    )

    if with_fmap_script:
        (root / "scripts" / "functional-map-audit.py").write_text(
            "import sys\nsys.exit(%d)\n" % fmap_exit, encoding="utf-8"
        )

    for rel, content in (files or {}).items():
        target = root / rel
        os.makedirs(os.path.dirname(target), exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return root


def _run(root):
    proc = subprocess.run(
        [sys.executable, SCRIPT, "--root", str(root), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    payload = json.loads(proc.stdout) if proc.stdout.strip() else None
    return proc.returncode, payload


def test_empty_map_all_missing(tmp_path):
    root = _make_root(
        tmp_path,
        fm_rows=[_fm_row("FM-A-01", "validadores", "a.py"), _fm_row("FM-A-02", "validadores", "b.py")],
        impl_rows=[],
    )
    code, report = _run(root)
    assert code == 2
    assert report["open_gaps"] == 2
    assert set(report["missing_items"]) == {"FM-A-01", "FM-A-02"}


def test_valid_implementado_exercitado(tmp_path):
    root = _make_root(
        tmp_path,
        fm_rows=[_fm_row("FM-A-01", "validadores", "mod.py")],
        impl_rows=[
            _impl_row(
                "FM-A-01", "validadores", "mod.py",
                status="implementado_exercitado",
                evidencia="src/mod.py#L1@foo",
                call="src/mod.py#L1",
                test="tests/test_mod.py#L1",
                revisor="revisor-a",
                revisor_status="confirmado",
            )
        ],
        files={
            "src/mod.py": "def foo():\n    return 1\n",
            "tests/test_mod.py": "def test_foo():\n    assert True\n",
        },
    )
    code, report = _run(root)
    assert code == 0
    assert report["open_gaps"] == 0
    assert report["invalid_evidence"] == []
    assert report["unresolved_conflicts"] == []


def test_missing_path_invalid(tmp_path):
    root = _make_root(
        tmp_path,
        fm_rows=[_fm_row("FM-A-01", "validadores", "mod.py")],
        impl_rows=[
            _impl_row(
                "FM-A-01", "validadores", "mod.py",
                status="parcial", evidencia="src/nao-existe.py#L1", revisor="r",
            )
        ],
    )
    code, report = _run(root)
    assert code == 2
    assert any("FM-A-01" in item for item in report["invalid_evidence"])


def test_line_out_of_range(tmp_path):
    root = _make_root(
        tmp_path,
        fm_rows=[_fm_row("FM-A-01", "validadores", "mod.py")],
        impl_rows=[
            _impl_row(
                "FM-A-01", "validadores", "mod.py",
                status="parcial", evidencia="src/mod.py#L99", revisor="r",
            )
        ],
        files={"src/mod.py": "linha1\nlinha2\n"},
    )
    code, report = _run(root)
    assert code == 2
    assert any("#L99" in item or "fora do arquivo" in item for item in report["invalid_evidence"])


def test_symbol_absent(tmp_path):
    root = _make_root(
        tmp_path,
        fm_rows=[_fm_row("FM-A-01", "validadores", "mod.py")],
        impl_rows=[
            _impl_row(
                "FM-A-01", "validadores", "mod.py",
                status="parcial", evidencia="src/mod.py#L1@simbulo_inexistente", revisor="r",
            )
        ],
        files={"src/mod.py": "def foo():\n    return 1\n"},
    )
    code, report = _run(root)
    assert code == 2
    assert any("símbolo" in item for item in report["invalid_evidence"])


def test_exercitado_sem_revisor(tmp_path):
    root = _make_root(
        tmp_path,
        fm_rows=[_fm_row("FM-A-01", "validadores", "mod.py")],
        impl_rows=[
            _impl_row(
                "FM-A-01", "validadores", "mod.py",
                status="implementado_exercitado",
                evidencia="src/mod.py#L1",
                call="src/mod.py#L1",
                test="tests/test_mod.py#L1",
            )
        ],
        files={
            "src/mod.py": "def foo():\n    return 1\n",
            "tests/test_mod.py": "def test_foo():\n    assert True\n",
        },
    )
    code, report = _run(root)
    assert code == 2
    assert any("revisor" in item for item in report["invalid_evidence"])


def test_runtime_only_categoria_proibida(tmp_path):
    root = _make_root(
        tmp_path,
        fm_rows=[_fm_row("FM-A-01", "validadores", "mod.py")],
        impl_rows=[
            _impl_row(
                "FM-A-01", "validadores", "mod.py",
                status="runtime_only", evidencia="src/mod.py#L1", revisor="r",
            )
        ],
        files={"src/mod.py": "def foo():\n    return 1\n"},
    )
    code, report = _run(root)
    assert code == 2
    assert any("runtime_only" in item for item in report["invalid_evidence"])


def test_contestado_sem_decisao(tmp_path):
    root = _make_root(
        tmp_path,
        fm_rows=[_fm_row("FM-A-01", "validadores", "mod.py")],
        impl_rows=[
            _impl_row(
                "FM-A-01", "validadores", "mod.py",
                status="parcial", evidencia="src/mod.py#L1", revisor="r",
                revisor_status="contestado",
            )
        ],
        files={"src/mod.py": "def foo():\n    return 1\n"},
    )
    code, report = _run(root)
    assert code == 2
    assert report["unresolved_conflicts"]
    assert any("FM-A-01" in item for item in report["unresolved_conflicts"])


def test_dependency_failure_exit3(tmp_path):
    root = _make_root(
        tmp_path,
        fm_rows=[_fm_row("FM-A-01", "validadores", "a.py")],
        impl_rows=[],
        fmap_exit=2,
    )
    code, report = _run(root)
    assert code == 3
    assert report is None


def test_missing_dependency_script_exit3(tmp_path):
    root = _make_root(
        tmp_path,
        fm_rows=[_fm_row("FM-A-01", "validadores", "a.py")],
        impl_rows=[],
        with_fmap_script=False,
    )
    code, report = _run(root)
    assert code == 3
    assert report is None
