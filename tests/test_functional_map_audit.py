"""Testes do check externo do loop de mapeamento funcional."""

import json
import os
import subprocess
import sys

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "functional-map-audit.py")


def _row(entry_id, category, item, evidence, status):
    return "| %s | %s | %s | %s | %s |" % (entry_id, category, item, evidence, status)


def _canonical_rows():
    rows = [
        _row("FM-V-01", "validadores", "audit-target.py", "file:scripts/audit-target.py", "verificado"),
        _row("FM-S-01", "skills", "demo", "file:skills/demo/SKILL.md", "verificado"),
        _row("FM-A-01", "subagentes", "orchestrator-agent.md", "file:orchestrator-agent.md", "verificado"),
        _row("FM-W-01", "workflows", "ci.yml", "file:.github/workflows/ci.yml", "verificado"),
        _row("FM-C-01", "comandos", "lint", "cmd:make lint", "verificado"),
    ]
    for state in ["F_IN", "F_CTX", "F_PLAN", "F_ROUTE", "F_EXEC", "F_VAL", "F_SYN"]:
        rows.append(_row("FM-F-%s" % state, "fsm", state, "file:references/fsm-orchestrator.md", "verificado"))
    for i in range(1, 11):
        rows.append(_row("FM-G-%02d" % i, "fsm", "G-H%d" % i, "file:references/fsm-orchestrator.md", "verificado"))
    return rows


def _make_root(tmp_path, extra_rows=(), with_map=True, with_architecture=True, architecture_text=None):
    root = tmp_path
    for rel in ["docs", "scripts", "skills/demo", ".github/workflows", "references"]:
        os.makedirs(root / rel, exist_ok=True)
    (root / "scripts" / "audit-target.py").write_text("", encoding="utf-8")
    (root / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\n---\n", encoding="utf-8")
    (root / "orchestrator-agent.md").write_text("# orchestrator\n", encoding="utf-8")
    (root / ".github" / "workflows" / "ci.yml").write_text("name: ci\n", encoding="utf-8")
    (root / "references" / "fsm-orchestrator.md").write_text("# fsm\n", encoding="utf-8")
    (root / "Makefile").write_text("lint: ## lint\n\techo lint\n", encoding="utf-8")
    if with_architecture:
        text = architecture_text or (
            "# Arquitetura\n\n## 4. Mapa de subagentes\n\n"
            "- orchestrator-agent\n- @explore (runtime)\n- @general (runtime)\n\n## 5. Refs\n"
        )
        (root / "docs" / "ARCHITECTURE.md").write_text(text, encoding="utf-8")
    if with_map:
        rows = _canonical_rows() + list(extra_rows)
        table = "\n".join(["| ID | Categoria | Item | Evidência | Status |", "|---|---|---|---|---|"] + rows)
        (root / "docs" / "FUNCTIONAL_MAP.md").write_text("# Mapa\n\n" + table + "\n", encoding="utf-8")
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


def test_complete_map_zero_gaps(tmp_path):
    code, report = _run(_make_root(tmp_path))
    assert code == 0
    assert report["open_gaps"] == 0
    assert report["missing_canonical"] == []
    assert report["invalid_evidence"] == []


def test_missing_canonical_counts(tmp_path):
    root = _make_root(tmp_path)
    map_path = root / "docs" / "FUNCTIONAL_MAP.md"
    text = map_path.read_text(encoding="utf-8").replace(_row("FM-F-F_VAL", "fsm", "F_VAL", "file:references/fsm-orchestrator.md", "verificado") + "\n", "")
    map_path.write_text(text, encoding="utf-8")
    code, report = _run(root)
    assert code == 2
    assert report["open_gaps"] == 1
    assert "fsm:F_VAL" in report["missing_canonical"]


def test_invalid_evidence_counts(tmp_path):
    bad = _row("FM-T-01", "tools", "question", "file:nao-existe.md", "verificado")
    code, report = _run(_make_root(tmp_path, extra_rows=[bad]))
    assert code == 2
    assert report["open_gaps"] == 1
    assert any("FM-T-01" in item for item in report["invalid_evidence"])


def test_runtime_lacuna_outside_allowed_category(tmp_path):
    bad = _row("FM-V-99", "validadores", "outro.py", "file:scripts/audit-target.py", "lacuna-runtime")
    code, report = _run(_make_root(tmp_path, extra_rows=[bad]))
    assert code == 2
    assert any("FM-V-99" in item for item in report["invalid_evidence"])


def test_gap_status_counts(tmp_path):
    pending = _row("FM-T-02", "tools", "browse", "file:orchestrator-agent.md", "nao-verificado")
    code, report = _run(_make_root(tmp_path, extra_rows=[pending]))
    assert code == 2
    assert report["open_gaps"] == 1
    assert any("FM-T-02" in item for item in report["unverified_entries"])


def test_missing_map_is_error(tmp_path):
    code, report = _run(_make_root(tmp_path, with_map=False))
    assert code == 1
    assert report is None


def test_missing_architecture_mapping_counts(tmp_path):
    root = _make_root(tmp_path)
    # Adiciona um subagente canônico na raiz e no mapa, mas omite no ARCHITECTURE.
    (root / "sdlc-systems-analyst.md").write_text("# sdlc\n", encoding="utf-8")
    row = _row("FM-SA-14", "subagentes", "sdlc-systems-analyst.md", "file:sdlc-systems-analyst.md", "verificado")
    map_path = root / "docs" / "FUNCTIONAL_MAP.md"
    map_path.write_text(map_path.read_text(encoding="utf-8").rstrip() + "\n" + row + "\n", encoding="utf-8")

    code, report = _run(root)
    assert code == 2
    assert report["open_gaps"] >= 1
    assert any("sdlc-systems-analyst.md" in item for item in report["architecture_missing_mapping"])
    assert any("docs/ARCHITECTURE.md §4" in item for item in report["architecture_missing_mapping"])


def test_architecture_mapping_present_passes(tmp_path):
    root = _make_root(tmp_path, architecture_text=(
        "# Arquitetura\n\n## 4. Mapa de subagentes\n\n"
        "- orchestrator-agent\n- sdlc-systems-analyst\n- @explore\n- @general\n\n## 5. Refs\n"
    ))
    (root / "sdlc-systems-analyst.md").write_text("# sdlc\n", encoding="utf-8")
    row = _row("FM-SA-14", "subagentes", "sdlc-systems-analyst.md", "file:sdlc-systems-analyst.md", "verificado")
    map_path = root / "docs" / "FUNCTIONAL_MAP.md"
    map_path.write_text(map_path.read_text(encoding="utf-8").rstrip() + "\n" + row + "\n", encoding="utf-8")

    code, report = _run(root)
    assert code == 0
    assert report["open_gaps"] == 0
    assert report["architecture_missing_mapping"] == []
