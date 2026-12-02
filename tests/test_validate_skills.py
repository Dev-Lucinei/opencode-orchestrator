"""Testes para scripts/validate-skills.py (P1-B)."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "validate-skills.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("validate_skills", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return load_mod()


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _make_skill(root: Path, name: str, frontmatter: str | None = None, body: str = "# Skill\n") -> Path:
    skill_dir = root / "skills" / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    if frontmatter is None:
        frontmatter = (
            "---\n"
            f"name: {name}\n"
            "description: Desc teste\n"
            "type: skill\n"
            "version: 1.0.0\n"
            "tags:\n"
            "  - t\n"
            "---\n"
        )
    _write(skill_dir / "SKILL.md", frontmatter + body)
    return skill_dir


def _make_mapping_files(root: Path, skill_names: list[str]) -> None:
    names_blob = "\n".join(skill_names)
    for rel in ("README.md", "AGENTS.md", "orchestrator-agent.md", "skills/README.md"):
        _write(root / rel, f"# doc\n{names_blob}\n")


def test_valid_skill_passes(mod, tmp_path: Path):
    _make_skill(tmp_path, "my-skill")
    _make_mapping_files(tmp_path, ["my-skill"])
    findings = mod.collect_skill_findings(tmp_path)
    erros = [f for f in findings if f.severidade == "ERRO"]
    assert erros == []


def test_missing_frontmatter_fails(mod, tmp_path: Path):
    skill_dir = tmp_path / "skills" / "my-skill"
    skill_dir.mkdir(parents=True)
    _write(skill_dir / "SKILL.md", "# sem frontmatter\n")
    _make_mapping_files(tmp_path, ["my-skill"])
    findings = mod.collect_skill_findings(tmp_path)
    assert any(f.severidade == "ERRO" and "frontmatter" in f.msg.lower() for f in findings)


def test_missing_required_field_fails(mod, tmp_path: Path):
    fm = "---\nname: my-skill\ntype: skill\nversion: 1.0.0\ntags: [a]\n---\n"
    _make_skill(tmp_path, "my-skill", frontmatter=fm)
    _make_mapping_files(tmp_path, ["my-skill"])
    findings = mod.collect_skill_findings(tmp_path)
    assert any(f.severidade == "ERRO" and "description" in f.msg for f in findings)


def test_name_mismatch_fails(mod, tmp_path: Path):
    fm = "---\nname: other-name\ndescription: x\ntype: skill\nversion: 1.0.0\ntags: [a]\n---\n"
    _make_skill(tmp_path, "my-skill", frontmatter=fm)
    _make_mapping_files(tmp_path, ["my-skill"])
    findings = mod.collect_skill_findings(tmp_path)
    assert any(f.severidade == "ERRO" and "diverge do diretório" in f.msg for f in findings)


def test_mapping_missing_fails(mod, tmp_path: Path):
    _make_skill(tmp_path, "my-skill")
    # omit skill name from orchestrator-agent.md
    _write(tmp_path / "README.md", "my-skill\n")
    _write(tmp_path / "AGENTS.md", "my-skill\n")
    _write(tmp_path / "orchestrator-agent.md", "# sem a skill\n")
    _write(tmp_path / "skills/README.md", "my-skill\n")
    findings = mod.collect_skill_findings(tmp_path)
    assert any(
        f.severidade == "ERRO" and f.arquivo == "orchestrator-agent.md" and "my-skill" in f.msg
        for f in findings
    )


def test_skill_dir_without_skill_md_fails(mod, tmp_path: Path):
    (tmp_path / "skills" / "broken-skill").mkdir(parents=True)
    _make_mapping_files(tmp_path, [])
    findings = mod.collect_skill_findings(tmp_path)
    assert any(
        f.severidade == "ERRO" and "SKILL.md ausente" in f.msg and "broken-skill" in f.msg
        for f in findings
    )


def test_type_absent_warns_version_tags_absent_warn(mod, tmp_path: Path):
    fm = "---\nname: my-skill\ndescription: desc\n---\n"
    _make_skill(tmp_path, "my-skill", frontmatter=fm)
    _make_mapping_files(tmp_path, ["my-skill"])
    findings = mod.collect_skill_findings(tmp_path)
    assert not any(f.severidade == "ERRO" for f in findings)
    msgs = [f.msg for f in findings if f.severidade == "AVISO"]
    assert any("type" in m for m in msgs)
    assert any("version" in m for m in msgs)
    assert any("tags" in m for m in msgs)


def test_cli_verbose_ok(tmp_path: Path):
    _make_skill(tmp_path, "my-skill")
    _make_mapping_files(tmp_path, ["my-skill"])
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path), "--verbose"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "RESUMO" in r.stdout
    assert "skills=1" in r.stdout


def test_cli_reports_error(tmp_path: Path):
    fm = "---\nname: my-skill\ntype: skill\nversion: 1.0.0\ntags: [a]\n---\n"
    _make_skill(tmp_path, "my-skill", frontmatter=fm)
    _make_mapping_files(tmp_path, ["my-skill"])
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 1
    assert "R13" in r.stdout
    assert "[ERRO]" in r.stdout


def test_real_repo_passes():
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(REPO_ROOT), "--verbose"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "erros=0" in r.stdout
