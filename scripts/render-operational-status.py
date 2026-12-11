#!/usr/bin/env python3
"""Renderiza status operacional derivado (Markdown) a partir de snapshot JSON.

Renderer puro JSON->MD (sem scraping L*/S*/D*, sem LLM). Artefato derivado
(authority=non_sot_derived_view). NÃO é SoT e NÃO prevalece sobre references/*
nem docs/ARCHITECTURE.md §5.3.

Uso:
  python3 scripts/render-operational-status.py --input <snapshot.json> --output <status.md> [--check]

Exit: 0 = render/verificação sem drift (IO/determinismo ok); NÃO significa saúde pass/warn
  (health/status vêm do snapshot). 1 = drift/target ausente em --check. 2 = erro de I/O/uso.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "operational-snapshot.v1"
KIND = "derived_operational_snapshot"
AUTHORITY = "non_sot_derived_view"
DEFAULT_OUTPUT = "/tmp/opencode/operational-status.md"
NOTE_MAX = 160

TOP_LEVEL_KEYS = {
    "schema_version",
    "kind",
    "authority",
    "source_repo",
    "source_commit",
    "input_fingerprint",
    "generator",
    "sot_refs",
    "results",
    "drift",
    "health",
    "limitations",
    "tasks",
}
RESULT_KEYS = {
    "id",
    "status",
    "status_basis",
    "reason_code",
    "epistemic",
    "evidence_ref",
    "note",
    "result",
}
EVIDENCE_KEYS = {"type", "locator"}
TASKS_KEYS = {"source", "schema_version", "summary", "items", "status", "note"}
TASKS_SUMMARY_KEYS = {"total", "pendente", "em_andamento", "concluido", "bloqueado"}
TASK_ITEM_KEYS = {
    "id",
    "title",
    "status",
    "owner",
    "scope",
    "acceptance",
    "evidence",
    "blocked_by",
    "notes",
    "updated_at",
    "plan_ref",
}


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _safe_source_label(input_arg: str, root: Path) -> str:
    """Retorna label relativo/seguro para rodapé (sem path absoluto)."""
    p = Path(input_arg)
    if not p.is_absolute():
        # normaliza separadores e remove .. perigoso
        parts = []
        for part in p.as_posix().split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                parts.append("..")
            else:
                parts.append(part)
        rel = "/".join(parts) if parts else p.name
        # se escapou acima do root por .., usa nome
        if rel.startswith(".."):
            return p.name
        return rel
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except Exception:
        return p.name


def _md_escape_cell(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    text = text.replace("\r", " ").replace("\n", " ")
    text = text.replace("|", "\\|")
    return text.strip()


def _short_note(value: Any, limit: int = NOTE_MAX) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r", " ").replace("\n", " ").strip()
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)] + "..."


def _load_snapshot(path: Path) -> dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise
    except OSError:
        raise
    try:
        payload = json.loads(raw)
    except Exception as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("snapshot deve ser um objeto JSON")
    return payload


def _validate_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    # Allowlist defensiva: rejeita chaves top-level desconhecidas para evitar vazamento.
    extra = set(payload.keys()) - TOP_LEVEL_KEYS
    if extra:
        raise ValueError(f"campos não allowlisted no top-level: {sorted(extra)}")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"schema_version inválido: {payload.get('schema_version')!r}")
    if payload.get("kind") != KIND:
        raise ValueError(f"kind inválido: {payload.get('kind')!r}")
    if payload.get("authority") != AUTHORITY:
        raise ValueError(f"authority inválida: {payload.get('authority')!r}")
    results = payload.get("results")
    if not isinstance(results, list):
        raise ValueError("results inválido")
    health = payload.get("health")
    if not isinstance(health, dict):
        raise ValueError("health inválido")
    limitations = payload.get("limitations")
    if not isinstance(limitations, list):
        raise ValueError("limitations inválido")
    return payload


def _normalize_result(item: Any) -> dict[str, Any]:
    if not isinstance(item, dict):
        return {
            "id": "(invalid)",
            "status": "unknown",
            "status_basis": "",
            "reason_code": "parse_error",
            "epistemic": "lacuna",
            "evidence_ref": {"type": "unknown"},
            "note": "item de resultado inválido (ignorado parcialmente)",
        }
    # mantém apenas campos conhecidos
    out: dict[str, Any] = {}
    for k in RESULT_KEYS:
        if k in item:
            out[k] = item[k]
    ev = out.get("evidence_ref")
    if isinstance(ev, dict):
        out["evidence_ref"] = {k: ev[k] for k in EVIDENCE_KEYS if k in ev}
    else:
        out["evidence_ref"] = {"type": "unknown"}
    return out


def _normalize_tasks(payload: dict[str, Any]) -> dict[str, Any] | None:
    raw = payload.get("tasks")
    if raw is None:
        return None
    if not isinstance(raw, dict):
        return {"status": "unknown", "note": "[LACUNA] bloco tasks inválido (tipo inesperado).", "source": "", "schema_version": "unknown", "summary": {}, "items": []}
    out: dict[str, Any] = {}
    for k in TASKS_KEYS:
        if k in raw:
            out[k] = raw[k]
    if not isinstance(out.get("summary"), dict):
        out["summary"] = {}
    if not isinstance(out.get("items"), list):
        out["items"] = []
    return out


def _render_tasks_section(lines: list[str], tasks: dict[str, Any] | None) -> None:
    lines.append("## Tarefas do projeto")
    lines.append("")
    if tasks is None:
        lines.append("- [LACUNA] bloco `tasks` ausente no snapshot (input versionado não informado).")
        lines.append("")
        return
    status = str(tasks.get("status", "unknown"))
    source = _md_escape_cell(tasks.get("source", ""))
    schema_version = _md_escape_cell(tasks.get("schema_version", ""))
    lines.append(f"- source: `{source}`")
    lines.append(f"- schema_version: `{schema_version}`")
    lines.append(f"- status: `{_md_escape_cell(status)}`")
    summary = tasks.get("summary") if isinstance(tasks.get("summary"), dict) else {}
    lines.append(
        "- summary: "
        + f"total={_md_escape_cell(summary.get('total', 0))} "
        + f"pendente={_md_escape_cell(summary.get('pendente', 0))} "
        + f"em_andamento={_md_escape_cell(summary.get('em_andamento', 0))} "
        + f"concluido={_md_escape_cell(summary.get('concluido', 0))} "
        + f"bloqueado={_md_escape_cell(summary.get('bloqueado', 0))}"
    )
    note = tasks.get("note")
    if note:
        lines.append(f"- note: {_md_escape_cell(_short_note(note, 200))}")
    if status != "ok":
        lines.append("- [LACUNA] tarefas indisponíveis/inválidas; sem inventário confiável.")
        lines.append("")
        return
    items = tasks.get("items") if isinstance(tasks.get("items"), list) else []
    norm_items: list[dict[str, Any]] = []
    for it in items:
        if isinstance(it, dict):
            norm_items.append(it)
    norm_items.sort(key=lambda x: str(x.get("id", "")))
    lines.append("")
    lines.append("| id | status | title | owner | plan_ref | blocked_by | evidence(notes) |")
    lines.append("|---|---|---|---|---|---|---|")
    for it in norm_items:
        blocked_by = it.get("blocked_by") if isinstance(it.get("blocked_by"), list) else []
        evidence = it.get("evidence") if isinstance(it.get("evidence"), list) else []
        notes = it.get("notes", "")
        ev_parts = [str(x) for x in evidence[:2]]
        if notes:
            ev_parts.append(f"nota: {notes}")
        ev_text = " ; ".join(ev_parts)
        plan_ref = it.get("plan_ref")
        if not isinstance(plan_ref, str) or not plan_ref.strip():
            plan_ref = "-"
        row = [
            _md_escape_cell(it.get("id", "")),
            _md_escape_cell(it.get("status", "")),
            _md_escape_cell(_short_note(it.get("title", ""), 80)),
            _md_escape_cell(it.get("owner", "")),
            _md_escape_cell(_short_note(plan_ref, 60)),
            _md_escape_cell(_short_note(", ".join(str(x) for x in blocked_by), 80)),
            _md_escape_cell(_short_note(ev_text, 120)),
        ]
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")


def render_markdown(snapshot: dict[str, Any], source_label: str | None) -> str:
    snap = _validate_snapshot(snapshot)
    health = snap.get("health") if isinstance(snap.get("health"), dict) else {}
    health_ok = health.get("ok")
    health_summary = health.get("summary")
    results_raw = snap.get("results") if isinstance(snap.get("results"), list) else []
    results = [_normalize_result(r) for r in results_raw]
    results.sort(key=lambda r: str(r.get("id", "")))

    limitations = snap.get("limitations") if isinstance(snap.get("limitations"), list) else []
    sot_refs = snap.get("sot_refs") if isinstance(snap.get("sot_refs"), list) else []

    lines: list[str] = []
    lines.append("# Status Operacional (derivado)")
    lines.append("")
    lines.append("> **non_sot_derived_view** — authority: `non_sot_derived_view`.")
    lines.append("> Este artefato é derivado/não-SoT e **não autoritativo; em conflito prevalece SoT/contrato declarado**.")
    lines.append("> Precedência: `references/*` e `docs/ARCHITECTURE.md §5.3` prevalecem; GUIA curado prevalece para narrativa.")
    lines.append("")
    lines.append("## Resumo (health)")
    lines.append("")
    lines.append("- Geração: `OK` (snapshot/render sem drift; não indica saúde operacional)")
    lines.append(
        f"- Saúde operacional: `ok={_md_escape_cell(health_ok)}` `resumo={_md_escape_cell(health_summary)}`"
    )
    lines.append(f"- schema_version: `{_md_escape_cell(snap.get('schema_version'))}`")
    lines.append(f"- source_repo: `{_md_escape_cell(snap.get('source_repo'))}`")
    lines.append("")
    _render_tasks_section(lines, _normalize_tasks(snap))
    lines.append("## Resultados")
    lines.append("")
    lines.append("| id | status | status_basis | reason_code | epistemic | evidence_locator | note |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in results:
        ev = r.get("evidence_ref") if isinstance(r.get("evidence_ref"), dict) else {}
        locator = ev.get("locator", "")
        row = [
            _md_escape_cell(r.get("id", "")),
            _md_escape_cell(r.get("status", "")),
            _md_escape_cell(r.get("status_basis", "")),
            _md_escape_cell(r.get("reason_code", "")),
            _md_escape_cell(r.get("epistemic", "")),
            _md_escape_cell(locator),
            _md_escape_cell(_short_note(r.get("note", ""))),
        ]
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")
    lines.append("## Limitações [LACUNA]")
    lines.append("")
    if limitations:
        for item in limitations:
            lines.append(f"- {_md_escape_cell(item)}")
    else:
        lines.append("- [LACUNA] snapshot não informou limitações.")
    lines.append("")
    lines.append("## Referências SoT (precedência)")
    lines.append("")
    if sot_refs:
        for ref in sot_refs:
            lines.append(f"- `{_md_escape_cell(ref)}`")
    else:
        lines.append("- `references/*`")
        lines.append("- `docs/ARCHITECTURE.md §5.3`")
    lines.append("")
    lines.append("## Fonte")
    lines.append("")
    if source_label:
        lines.append(f"- fonte: `{_md_escape_cell(source_label)}`")
    else:
        lines.append("- fonte: `(não informada)`")
    lines.append("")
    return "\n".join(lines)


def canonical_md_bytes(text: str) -> bytes:
    # UTF-8, LF, newline final (já garantido pelo render). Normaliza CRLF defensivamente.
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    return normalized.encode("utf-8")


def cmd_render(input_path: Path, output_path: Path, check: bool, input_arg: str) -> int:
    root = _repo_root()
    try:
        snapshot = _load_snapshot(input_path)
    except FileNotFoundError:
        print(f"erro: input ausente: {input_path}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"erro I/O ao ler input: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"erro de contrato/schema no input: {exc}", file=sys.stderr)
        return 2

    try:
        source_label = _safe_source_label(input_arg, root)
        md = render_markdown(snapshot, source_label)
        target_bytes = canonical_md_bytes(md)
    except ValueError as exc:
        print(f"erro de contrato/schema: {exc}", file=sys.stderr)
        return 2

    if check:
        # NO-WRITE: não criar arquivo nem dir pai.
        try:
            existing = output_path.read_bytes()
        except FileNotFoundError:
            print(f"[DRIFT] target ausente: {output_path}", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"erro I/O ao ler target para --check: {exc}", file=sys.stderr)
            return 2
        if existing == target_bytes:
            print(f"[OK] status sem drift: {output_path}", file=sys.stderr)
            return 0
        print(f"[DRIFT] status divergente: {output_path}", file=sys.stderr)
        return 1

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(target_bytes)
    except OSError as exc:
        print(f"erro I/O ao escrever status: {exc}", file=sys.stderr)
        return 2
    print(f"[OK] status gerado: {output_path}", file=sys.stderr)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Renderiza status operacional derivado (Markdown) a partir de snapshot JSON. "
            "Non-SoT/derived. Sem rede. Sem scraping de L*/S*/D*."
        )
    )
    ap.add_argument("--input", required=True, help="Caminho do snapshot JSON (operational-snapshot.v1)")
    ap.add_argument("--output", default=DEFAULT_OUTPUT, help=f"Caminho do Markdown (default: {DEFAULT_OUTPUT})")
    ap.add_argument(
        "--check",
        action="store_true",
        help="NO-WRITE: compara bytes canônicos; exit 1 em drift/missing, 2 em erro I/O/input.",
    )
    args = ap.parse_args()
    try:
        return cmd_render(Path(args.input), Path(args.output), args.check, args.input)
    except OSError as exc:
        print(f"erro I/O: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
