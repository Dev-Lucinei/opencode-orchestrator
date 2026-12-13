"""Guarda-corpo de blocos ```json em skills/**/*.md.

Garante que todo bloco cercado por ```json em skills (SKILL.md, references/,
workflows/) é JSON sintaticamente válido. Blocos que declaram
`schema_version == "ext-registry.v1"` também precisam validar contra o
validador canônico (strict), impedindo exemplos divergentes do contrato
(regressão do achado I4: "shape mínimo" incompatível com ext-registry.v1).

Determinístico, sem rede. Não substitui a validação documental/Manual do
conteúdo; cobre apenas a barreira estrutural barata (sintaxe + shape).
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = REPO_ROOT / "skills"
EXT_VALIDATOR = REPO_ROOT / "scripts" / "validate-ext-registry.py"
JSON_BLOCK_RE = re.compile(r"```json\s*\n(.*?)```", re.S)


def _collect() -> list[tuple[str, int, int, object, str | None]]:
    """Retorna (path, line, idx, obj|None, parse_error|None) por bloco."""
    out: list[tuple[str, int, int, object, str | None]] = []
    for md in sorted(SKILLS_ROOT.rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        for idx, m in enumerate(JSON_BLOCK_RE.finditer(text), start=1):
            line = text[: m.start()].count("\n") + 1
            block = m.group(1)
            try:
                obj: object = json.loads(block)
                err: str | None = None
            except Exception as exc:  # noqa: BLE001 - reportar motivo cru ao dev
                obj, err = None, str(exc)
            out.append((md.relative_to(REPO_ROOT).as_posix(), line, idx, obj, err))
    return out


ENTRIES = _collect()
_IDS = [f"{p}:{lin}#{i}" for (p, lin, i, _, _) in ENTRIES]
EXT_ENTRIES = [
    (p, lin, i, obj)
    for (p, lin, i, obj, err) in ENTRIES
    if err is None and isinstance(obj, dict) and obj.get("schema_version") == "ext-registry.v1"
]
_EXT_IDS = [f"{p}:{lin}#{i}" for (p, lin, i, _) in EXT_ENTRIES]


def _load_ext_validator():
    spec = importlib.util.spec_from_file_location("validate_ext_registry_skill_block", EXT_VALIDATOR)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_skills_json_blocks_found():
    # Evita "teste vazio" silencioso: o extrator precisa encontrar blocos.
    assert ENTRIES, "nenhum bloco ```json encontrado em skills/**/*.md"


@pytest.mark.parametrize("entry", ENTRIES, ids=_IDS)
def test_skill_json_block_parses(entry):
    path, line, idx, _obj, err = entry
    assert err is None, f"{path}:{line} bloco ```json #{idx} inválido: {err}"


@pytest.mark.parametrize("ext_entry", EXT_ENTRIES, ids=_EXT_IDS)
def test_ext_registry_block_is_schema_valid(ext_entry):
    path, line, idx, obj = ext_entry
    mod = _load_ext_validator()
    errs = mod.validate_event(obj, 1, True)
    assert not errs, f"{path}:{line} bloco ext-registry.v1 #{idx} viola schema: {[e.__dict__ for e in errs]}"
