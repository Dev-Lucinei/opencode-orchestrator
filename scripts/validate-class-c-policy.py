#!/usr/bin/env python3
"""Valida política canônica ação × classe de autonomia (M1).

Fonte canônica: references/autonomia-e-estados.md.
Valida 5 ações: commit_local_sem_push(B), push(C), pr_create/abrir_pr(C),
merge/pr_merge(C), publicacao/publish(C).

Exit: 0 OK; 2 mismatch/política violada; 3 uso/erro de leitura.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

DEFAULT_SOT = Path(__file__).resolve().parents[1] / "references" / "autonomia-e-estados.md"

# Tabela canônica embutida (5 ações). Nomes alternativos aceitos.
CANONICAL = {
    "commit_local_sem_push": "B",
    "push": "C",
    "pr_create": "C",  # alias aceito: abrir_pr
    "merge": "C",      # alias aceito: pr_merge
    "publicacao": "C", # alias aceito: publish
}
ALIASES = {
    "abrir_pr": "pr_create",
    "pr_merge": "merge",
    "publish": "publicacao",
}

REQUIRED_SOT_SNIPPETS = [
    "commit local sem push = **Classe B**",
    "push, PR, merge, publicação = **Classe C**",
    "push`, `PR`, `merge` e `publicação` = **Classe C**",  # tolerant alt
]
# We require at least the semantic presence (both B and C rules)
REQUIRED_SEMANTIC = [
    ("commit local sem push", "Classe B"),
    ("push", "Classe C"),
    ("PR", "Classe C"),
    ("merge", "Classe C"),
    ("publicação", "Classe C"),
]


def load_sot(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def cross_check_sot(text: str) -> list[str]:
    violations: list[str] = []
    low = text.lower()
    # Canonical rule line must exist (strong check)
    has_b = "commit local sem push" in low and "classe b" in low
    has_c = ("push" in low and "pr" in low and "merge" in low and ("publicação" in low or "publicacao" in low) and "classe c" in low)
    if not has_b:
        violations.append("sot_missing:commit_local_sem_push_classe_b")
    if not has_c:
        violations.append("sot_missing:push_pr_merge_publicacao_classe_c")
    # Check the explicit canonical sentence presence (more specific)
    if "commit local sem push` = **Classe B**" not in text and "commit local sem push = **Classe B**" not in text:
        violations.append("sot_missing:canonical_b_sentence")
    if "push`, `PR`, `merge` e `publicação` = **Classe C**" not in text and "push, PR, merge, publicação = **Classe C**" not in text:
        violations.append("sot_missing:canonical_c_sentence")
    return violations


def normalize_action(name: str) -> str:
    n = name.strip().lower().replace("-", "_").replace(" ", "_")
    return ALIASES.get(n, n)


def validate_mapping() -> list[str]:
    violations: list[str] = []
    expected = {
        "commit_local_sem_push": "B",
        "push": "C",
        "pr_create": "C",
        "merge": "C",
        "publicacao": "C",
    }
    for action, expected_class in expected.items():
        actual = CANONICAL.get(action)
        if actual != expected_class:
            violations.append(f"mapping_mismatch:{action}:expected={expected_class}:actual={actual}")
    # alias sanity
    alias_checks = {
        "abrir_pr": "C",
        "pr_merge": "C",
        "publish": "C",
    }
    for alias, expected_class in alias_checks.items():
        canon = ALIASES.get(alias)
        if canon is None:
            violations.append(f"alias_missing:{alias}")
            continue
        actual = CANONICAL.get(canon)
        if actual != expected_class:
            violations.append(f"alias_mapping_mismatch:{alias}->{canon}:expected={expected_class}:actual={actual}")
    return violations


def main() -> int:
    ap = argparse.ArgumentParser(description="Valida política ação×classe (M1).")
    ap.add_argument("--sot", default=str(DEFAULT_SOT), help="Caminho do SoT autonomia-e-estados.md")
    ap.add_argument("--print-mapping", action="store_true", help="Imprime mapeamento canônico")
    args = ap.parse_args()

    sot_path = Path(args.sot)
    try:
        text = load_sot(sot_path)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler SoT {sot_path}: {e}", file=sys.stderr)
        return 3

    violations: list[str] = []
    violations.extend(validate_mapping())
    violations.extend(cross_check_sot(text))

    if args.print_mapping:
        for k, v in CANONICAL.items():
            aliases = [a for a, c in ALIASES.items() if c == k]
            alias_s = f" (aliases: {','.join(sorted(aliases))})" if aliases else ""
            print(f"{k}={v}{alias_s}")

    if violations:
        for v in violations:
            print(f"VIOLATION: {v}", file=sys.stderr)
        print(f"INVALID {len(violations)} violation(s)")
        return 2

    print("OK class-c-policy actions=5")
    print("policy: commit_local_sem_push=B push=C pr_create/abrir_pr=C merge/pr_merge=C publicacao/publish=C")
    print(f"sot: {sot_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
