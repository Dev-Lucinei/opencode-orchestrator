#!/usr/bin/env python3
"""Helper mínimo para o fluxo kimi-webbridge (stdlib only, sem rede).

Subcomandos:
  fill-cmd             Gera JSON de comando `fill` para uso com curl --data-binary.
  save-response        Salva resposta externa com header de não-confiabilidade.
  append-evidence      Acrescenta 1 linha JSON em arquivo JSONL (append-only).
  append-evidence-batch Acrescenta N eventos JSON em arquivo JSONL (append-only), com validação mínima e auto-preenchimento de ts/detail.
  verify-presubmit     Verifica fingerprint pré-submit (contrato de segurança) e retorna JSON.
  dom-condition-snippet Gera snippet JS read-only para espera estrutural (P0), sem executar JS.
  sanitize             Scan mecânico conservador de padrões sensíveis + SHA256.
  evidence-summary     Resumo read-only de JSONL de evidência (contagens/timestamps/invalid_lines).
  capture-summary      Resumo read-only de captura local com sinais heurísticos de truncamento/risco.
  clean-context        Limpeza local determinística de HTML/texto (sem rede; não substitui read_page).

Não executa comandos arbitrários, não faz rede, não altera estado do daemon.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _write_text(path: str, content: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# Padrões sensíveis conservadores (NÃO apenas email). Usados para scan mecânico.
_SENSITIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("bearer_token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*")),
    ("api_key_assignment", re.compile(r"(?i)\b(api[_-]?key|secret|token|password|passwd|pwd)\b\s*[:=]\s*['\"]?[^\s'\"`]{8,}")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("url_credential", re.compile(r"(?i)\bhttps?://[^/\s:@]+:[^/\s@]+@")),
    ("jwt_like", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
]


def _scan_sensitive(text: str) -> dict:
    matches: list[dict] = []
    for name, pattern in _SENSITIVE_PATTERNS:
        found = pattern.findall(text)
        if found:
            matches.append({"pattern": name, "count": len(found)})
    return {
        "status": "FAIL" if matches else "PASS",
        "sha256": _sha256_text(text),
        "matches_count": sum(m["count"] for m in matches),
        "matches": matches,
    }


_DOM_CONDITION_KINDS = {
    "selector_present",
    "selector_visible",
    "selector_absent",
    "composer_empty",
    "all_of",
    "any_of",
}


def _js_str(value: str) -> str:
    # JSON string é literal JS seguro (aspas/escapes), evitando injeção no snippet.
    return json.dumps(value, ensure_ascii=False)


def _dom_condition_expr(spec: object, *, _depth: int = 0) -> str:
    if _depth > 10:
        raise ValueError("condição composta profunda demais (max 10)")
    if not isinstance(spec, dict):
        raise ValueError("condição deve ser um objeto JSON")
    kind = spec.get("condition")
    if not isinstance(kind, str) or not kind:
        raise ValueError("condição sem campo 'condition' (string)")
    if kind not in _DOM_CONDITION_KINDS:
        raise ValueError(f"condition inválida: {kind!r}")
    if kind in ("selector_present", "selector_visible", "selector_absent", "composer_empty"):
        selector = spec.get("selector")
        if not isinstance(selector, str) or not selector.strip():
            raise ValueError(f"condition '{kind}' exige 'selector' (string não-vazia)")
        sel = _js_str(selector)
        if kind == "selector_present":
            return f"Boolean(document.querySelector({sel}))"
        if kind == "selector_absent":
            return f"!document.querySelector({sel})"
        if kind == "selector_visible":
            return (
                "(() => {"
                f" const el = document.querySelector({sel});"
                " if (!el) return false;"
                " const r = el.getClientRects();"
                " if (!r || r.length === 0) return false;"
                " const s = window.getComputedStyle(el);"
                " return s.visibility !== 'hidden' && s.display !== 'none';"
                " })()"
            )
        # composer_empty: input/textarea (value) ou contenteditable (textContent/innerText)
        return (
            "(() => {"
            f" const el = document.querySelector({sel});"
            " if (!el) return false;"
            " const v = ('value' in el ? (el.value ?? '') : (el.innerText ?? el.textContent ?? ''));"
            " return String(v).trim().length === 0;"
            " })()"
        )
    # all_of / any_of
    children = spec.get("conditions")
    if not isinstance(children, list) or not children:
        raise ValueError(f"condition '{kind}' exige 'conditions' (lista não-vazia)")
    parts = [_dom_condition_expr(c, _depth=_depth + 1) for c in children]
    joiner = " && " if kind == "all_of" else " || "
    return "(" + joiner.join(parts) + ")"


def _dom_condition_description(spec: object) -> str:
    if not isinstance(spec, dict):
        return "condição inválida"
    kind = spec.get("condition", "?")
    if kind in ("selector_present", "selector_visible", "selector_absent", "composer_empty"):
        return f"{kind} selector={spec.get('selector', '')!r}"
    if kind in ("all_of", "any_of"):
        children = spec.get("conditions") or []
        inner = "; ".join(_dom_condition_description(c) for c in children) if isinstance(children, list) else "?"
        return f"{kind}({inner})"
    return str(kind)


def cmd_dom_condition_snippet(args: argparse.Namespace) -> int:
    # Spec via --spec-json OU via args individuais (--condition/--selector/--conditions-json).
    if args.spec_json is not None and args.condition is not None:
        print("erro: use --spec-json OU --condition (não ambos)", file=sys.stderr)
        return 2
    if args.spec_json is not None:
        try:
            spec = json.loads(args.spec_json)
        except json.JSONDecodeError as exc:
            print(f"erro: --spec-json não é JSON válido: {exc}", file=sys.stderr)
            return 2
    else:
        if not args.condition:
            print("erro: informe --spec-json ou --condition", file=sys.stderr)
            return 2
        spec = {"condition": args.condition}
        if args.selector is not None:
            spec["selector"] = args.selector
        if args.conditions_json is not None:
            try:
                spec["conditions"] = json.loads(args.conditions_json)
            except json.JSONDecodeError as exc:
                print(f"erro: --conditions-json não é JSON válido: {exc}", file=sys.stderr)
                return 2
    try:
        expr = _dom_condition_expr(spec)
        desc = _dom_condition_description(spec)
    except ValueError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    snippet = f"(() => Boolean({expr}))()"
    result = {"snippet": snippet, "description": desc, "read_only": True}
    out = json.dumps(result, ensure_ascii=False)
    if args.out:
        _write_text(args.out, out + "\n")
    sys.stdout.write(out + "\n")
    return 0


def cmd_fill_cmd(args: argparse.Namespace) -> int:
    if bool(args.prompt_file) == bool(args.prompt_text is not None):
        print("erro: informe exatamente um de --prompt-file ou --prompt-text", file=sys.stderr)
        return 2
    prompt = _read_text(args.prompt_file) if args.prompt_file else (args.prompt_text or "")
    payload = {
        "action": "fill",
        "args": {"selector": args.selector, "value": prompt},
        "session": args.session,
    }
    out = json.dumps(payload, ensure_ascii=False)
    if args.out:
        _write_text(args.out, out + "\n")
        print(args.out)
    else:
        sys.stdout.write(out + "\n")
    return 0


def cmd_save_response(args: argparse.Namespace) -> int:
    if bool(args.text_file) == bool(args.text is not None):
        print("erro: informe exatamente um de --text-file ou --text", file=sys.stderr)
        return 2
    text = _read_text(args.text_file) if args.text_file else (args.text or "")
    extraction_mode = args.extraction_mode
    if extraction_mode not in ("raw_full", "last_turn_anchor"):
        print("erro: --extraction-mode deve ser raw_full|last_turn_anchor", file=sys.stderr)
        return 2
    captured_at = args.captured_at or _utc_now()
    header = [
        "FONTE EXTERNA, NAO CONFIAVEL",
        f"session: {args.session}",
        f"ext_id: {args.ext_id}",
        f"chat_url: {args.chat_url}",
        f"captured_at: {captured_at}",
        f"extraction_mode: {extraction_mode}",
        "---",
        "",
    ]
    body = "\n".join(header) + text
    if not body.endswith("\n"):
        body += "\n"
    _write_text(args.file, body)
    print(args.file)
    return 0


def cmd_append_evidence(args: argparse.Namespace) -> int:
    detail: object
    if args.detail:
        try:
            detail = json.loads(args.detail)
        except json.JSONDecodeError as exc:
            print(f"erro: --detail não é JSON válido: {exc}", file=sys.stderr)
            return 2
    else:
        detail = {}
    event = {
        "ts": args.ts or _utc_now(),
        "session": args.session,
        "ext_id": args.ext_id,
        "phase": args.phase,
        "status": args.status,
        "detail": detail,
    }
    # Campos opcionais (compatibilidade retroativa: só inclui quando informados)
    if args.duration_ms is not None:
        event["duration_ms"] = args.duration_ms
    if args.cmd_count is not None:
        event["cmd_count"] = args.cmd_count
    p = Path(args.file)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    print(args.file)
    return 0


def _normalize_evidence_event(ev: object, index: int) -> dict:
    if not isinstance(ev, dict):
        raise ValueError(f"evento #{index} não é objeto JSON")
    required = ("session", "ext_id", "phase", "status")
    missing = [k for k in required if k not in ev or ev[k] is None or (isinstance(ev[k], str) and not ev[k].strip())]
    if missing:
        raise ValueError(f"evento #{index} sem campos obrigatórios: {', '.join(missing)}")
    out = dict(ev)
    ts = out.get("ts")
    if ts is None or (isinstance(ts, str) and not ts.strip()):
        out["ts"] = _utc_now()
    if "detail" not in out or out["detail"] is None:
        out["detail"] = {}
    # duration_ms/cmd_count opcionais: manter ausentes quando não informados.
    return out


def _load_events_input(args: argparse.Namespace) -> list:
    if bool(args.events_file) == bool(args.events_json is not None):
        raise ValueError("informe exatamente um de --events-file ou --events-json")
    raw = _read_text(args.events_file) if args.events_file else (args.events_json or "")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"--events-json/--events-file não é JSON válido: {exc}") from exc
    if not isinstance(data, list):
        raise ValueError("entrada de batch deve ser uma lista JSON de eventos (objetos)")
    return data


def cmd_append_evidence_batch(args: argparse.Namespace) -> int:
    try:
        events = _load_events_input(args)
        normalized = [_normalize_evidence_event(ev, i) for i, ev in enumerate(events)]
    except ValueError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    p = Path(args.file)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        for ev in normalized:
            fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
    print(args.file)
    return 0


def _norm_text(s: str | None) -> str:
    return (s or "").strip()


def cmd_verify_presubmit(args: argparse.Namespace) -> int:
    mismatches: list[str] = []
    reasons: list[str] = []

    expected_url = _norm_text(args.expected_url)
    actual_url = _norm_text(args.actual_url)
    if not expected_url or not actual_url:
        print("erro: --expected-url e --actual-url são obrigatórios", file=sys.stderr)
        return 2
    if expected_url != actual_url:
        mismatches.append("url_mismatch")
        reasons.append(f"expected_url={expected_url!r} actual_url={actual_url!r}")

    expected_title = _norm_text(args.expected_title) if args.expected_title is not None else None
    actual_title = _norm_text(args.actual_title) if args.actual_title is not None else None
    if args.expected_title is not None:
        if args.actual_title is None:
            mismatches.append("title_missing")
            reasons.append("expected_title informado mas actual_title ausente")
        elif expected_title != actual_title:
            mismatches.append("title_mismatch")
            reasons.append(f"expected_title={expected_title!r} actual_title={actual_title!r}")

    # Compositor: conteúdo atual (texto) ou len/head explícitos
    composer_text: str | None = None
    if bool(args.composer_text_file) and (args.composer_text is not None):
        print("erro: informe no máximo um de --composer-text-file ou --composer-text", file=sys.stderr)
        return 2
    if args.composer_text_file:
        composer_text = _read_text(args.composer_text_file)
    elif args.composer_text is not None:
        composer_text = args.composer_text

    actual_len: int | None = args.composer_len
    actual_head: str | None = args.composer_head
    if composer_text is not None:
        actual_len = len(composer_text)
        head_n = args.head_n
        actual_head = composer_text[:head_n]

    composer_checked = any(
        x is not None
        for x in [
            composer_text,
            args.composer_len,
            args.composer_head,
            args.expected_composer_len,
            args.expected_composer_head,
            args.expected_composer_sha256,
            args.expected_composer_fingerprint,
            args.composer_fingerprint,
        ]
    ) or bool(args.composer_not_empty)
    if composer_checked:
        has_actual = any(x is not None for x in [composer_text, args.composer_len, args.composer_head, args.composer_fingerprint])
        if not has_actual:
            # só expectativa foi dada sem atual
            mismatches.append("composer_actual_missing")
            reasons.append("expectativa de compositor informada sem valor atual (texto/len/head/fingerprint)")
        else:
            if actual_len is not None and actual_len <= 0:
                mismatches.append("composer_empty")
                reasons.append("compositor vazio (len<=0)")
            if args.composer_not_empty and (actual_len is None or actual_len <= 0):
                if "composer_empty" not in mismatches:
                    mismatches.append("composer_empty")
                    reasons.append("compositor não preenchido")
            if args.expected_composer_len is not None and actual_len is not None:
                if actual_len != args.expected_composer_len:
                    mismatches.append("composer_len_mismatch")
                    reasons.append(f"expected_len={args.expected_composer_len} actual_len={actual_len}")
            if args.expected_composer_head is not None:
                if actual_head is None:
                    mismatches.append("composer_head_missing")
                    reasons.append("expected_composer_head informado mas head atual ausente")
                elif actual_head != args.expected_composer_head:
                    mismatches.append("composer_head_mismatch")
                    reasons.append("head atual difere do esperado")
            if args.expected_composer_sha256 is not None:
                if composer_text is None:
                    mismatches.append("composer_sha256_missing")
                    reasons.append("expected_composer_sha256 informado mas texto do compositor ausente")
                else:
                    actual_sha = _sha256_text(composer_text)
                    if actual_sha != args.expected_composer_sha256:
                        mismatches.append("composer_sha256_mismatch")
                        reasons.append(f"expected_sha256={args.expected_composer_sha256} actual_sha256={actual_sha}")
            if args.expected_composer_fingerprint is not None:
                if args.composer_fingerprint is None:
                    mismatches.append("composer_fingerprint_missing")
                    reasons.append("expected_composer_fingerprint informado mas composer_fingerprint ausente")
                elif args.composer_fingerprint != args.expected_composer_fingerprint:
                    mismatches.append("composer_fingerprint_mismatch")
                    reasons.append("fingerprint do compositor difere do esperado")

    submit_externo_detectado = bool(args.new_user_turn or args.state_divergent)
    if args.new_user_turn:
        mismatches.append("new_user_turn_detected")
        reasons.append("novo user-turn detectado após prefill")
    if args.state_divergent:
        mismatches.append("state_divergent")
        reasons.append(args.state_divergent_reason or "estado divergente detectado")

    # Sinal forte conservador: compositor vazio quando havia expectativa de conteúdo não-vazio.
    expected_nonempty = (
        (args.expected_composer_len is not None and args.expected_composer_len > 0)
        or bool(args.expected_composer_head)
        or bool(args.expected_composer_sha256)
        or bool(args.expected_composer_fingerprint)
        or bool(args.composer_not_empty)
    )
    if "composer_empty" in mismatches and expected_nonempty:
        submit_externo_detectado = True
        reasons.append("sinal forte: compositor vazio, mas havia expectativa de conteúdo não-vazio")

    ok = len(mismatches) == 0
    result = {
        "ok": ok,
        # Semântica: `ok` é o gate de bloqueio (qualquer mismatch => ok=false).
        # `submit_externo_detectado` indica sinal forte de submit/turno externo
        # (new_user_turn/state_divergent ou compositor vazio com expectativa de conteúdo não-vazio).
        # Mismatches de conteúdo (ex.: head/len/fingerprint mudou mas não vazio) bloqueiam, mas
        # não são marcados como submit externo por padrão (conservador).
        "submit_externo_detectado": submit_externo_detectado,
        "mismatches": mismatches,
        "reasons": reasons,
        "checks": {
            "expected_url": expected_url,
            "actual_url": actual_url,
            "expected_title": args.expected_title,
            "actual_title": args.actual_title,
            "composer_len": actual_len,
            "composer_head": actual_head,
            "composer_fingerprint": args.composer_fingerprint,
            "new_user_turn": bool(args.new_user_turn),
            "state_divergent": bool(args.state_divergent),
        },
    }
    out = json.dumps(result, ensure_ascii=False)
    if args.out:
        _write_text(args.out, out + "\n")
    sys.stdout.write(out + "\n")
    return 0 if ok else 1


def cmd_sanitize(args: argparse.Namespace) -> int:
    if bool(args.text_file) == bool(args.text is not None):
        print("erro: informe exatamente um de --text-file ou --text", file=sys.stderr)
        return 2
    text = _read_text(args.text_file) if args.text_file else (args.text or "")
    result = _scan_sensitive(text)
    out = json.dumps(result, ensure_ascii=False)
    if args.out:
        _write_text(args.out, out + "\n")
    sys.stdout.write(out + "\n")
    # Exit 0 para relatório determinístico (status no JSON); uso inválido = 2.
    return 0


def _parse_ts_value(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        ts = float(value)
        # Heurística conservadora: epoch ms quando magnitude é grande.
        if ts > 1e12:
            ts = ts / 1000.0
        elif ts > 1e10:
            ts = ts / 1000.0
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        if re.fullmatch(r"-?\d+(?:\.\d+)?", s):
            try:
                return _parse_ts_value(float(s))
            except ValueError:
                return None
        iso = s[:-1] + "+00:00" if s.endswith("Z") else s
        try:
            dt = datetime.fromisoformat(iso)
        except ValueError:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    return None


def cmd_evidence_summary(args: argparse.Namespace) -> int:
    p = Path(args.file)
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        print(f"erro: não foi possível ler arquivo: {exc}", file=sys.stderr)
        return 2

    total = 0
    by_phase: dict[str, int] = {}
    by_status: dict[str, int] = {}
    first_ts: str | None = None
    last_ts: str | None = None
    parseable_dts: list[datetime] = []
    invalid_lines = 0
    parse_errors: list[dict[str, object]] = []
    max_errors = 20

    for i, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            invalid_lines += 1
            if len(parse_errors) < max_errors:
                parse_errors.append({"line": i, "error": str(exc)[:200]})
            continue
        if not isinstance(obj, dict):
            obj = {"_value": obj}
        total += 1
        phase = obj.get("phase")
        status = obj.get("status")
        phase_key = phase if isinstance(phase, str) and phase else "(missing)"
        status_key = status if isinstance(status, str) and status else "(missing)"
        by_phase[phase_key] = by_phase.get(phase_key, 0) + 1
        by_status[status_key] = by_status.get(status_key, 0) + 1

        dt = _parse_ts_value(obj.get("ts"))
        if dt is not None:
            parseable_dts.append(dt)
            ts_norm = dt.isoformat().replace("+00:00", "Z")
            if first_ts is None:
                first_ts = ts_norm
            last_ts = ts_norm

    duration_ms_observed: int | None = None
    if len(parseable_dts) >= 2:
        duration_ms_observed = int((max(parseable_dts) - min(parseable_dts)).total_seconds() * 1000)

    result = {
        "file": str(p),
        "total_events": total,
        "by_phase": by_phase,
        "by_status": by_status,
        "first_ts": first_ts,
        "last_ts": last_ts,
        "duration_ms_observed": duration_ms_observed,
        "invalid_lines": invalid_lines,
        "parse_errors": parse_errors,
    }
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


def cmd_capture_summary(args: argparse.Namespace) -> int:
    p = Path(args.file)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"erro: não foi possível ler arquivo: {exc}", file=sys.stderr)
        return 2

    chars = len(text)
    lines = text.splitlines()
    signals: list[str] = []
    notes: list[str] = []
    complete_marker_seen: bool | None = None

    fence_count = sum(1 for line in lines if line.lstrip().startswith("```"))
    if fence_count % 2 != 0:
        signals.append("unbalanced_code_fences")
        notes.append(f"contagem de fences ``` = {fence_count} (ímpar)")

    if text and not text.endswith("\n"):
        signals.append("missing_final_newline")
        notes.append("arquivo não termina com newline (sinal leve)")

    trunc_markers = ["[truncated]", "TRUNCATED", "... (truncated)"]
    found_markers = [m for m in trunc_markers if m in text]
    if found_markers:
        signals.append("truncation_marker")
        notes.append("marcadores encontrados: " + ", ".join(found_markers))

    stripped = text.lstrip()
    looks_json = stripped.startswith("{") or stripped.startswith("[")
    json_parsed = None
    json_parse_error = None
    if looks_json:
        try:
            json_parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            json_parse_error = str(exc)[:200]

    has_complete_false = False
    has_continue_true = False
    if json_parsed is not None:
        def _walk(obj: object) -> None:
            nonlocal has_complete_false, has_continue_true
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if k == "complete" and v is False:
                        has_complete_false = True
                    if k == "continueAvailable" and v is True:
                        has_continue_true = True
                    _walk(v)
            elif isinstance(obj, list):
                for it in obj:
                    _walk(it)

        def _has_key(obj: object, key: str) -> bool:
            if isinstance(obj, dict):
                if key in obj:
                    return True
                return any(_has_key(v, key) for v in obj.values())
            if isinstance(obj, list):
                return any(_has_key(it, key) for it in obj)
            return False

        _walk(json_parsed)
        if _has_key(json_parsed, "complete") or _has_key(json_parsed, "continueAvailable"):
            complete_marker_seen = has_complete_false or has_continue_true
        else:
            complete_marker_seen = None
    elif looks_json:
        if re.search(r'"complete"\s*:\s*false\b', text):
            has_complete_false = True
        if re.search(r'"continueAvailable"\s*:\s*true\b', text):
            has_continue_true = True
        if has_complete_false or has_continue_true:
            complete_marker_seen = True
        elif re.search(r'"complete"\s*:', text) or re.search(r'"continueAvailable"\s*:', text):
            complete_marker_seen = False
    else:
        # Fallback conservador para capturas não-JSON (ex.: markdown com bloco JSON)
        # sem parsear estrutura: detecta apenas marcadores explícitos.
        if re.search(r'"complete"\s*:\s*false\b', text):
            has_complete_false = True
        if re.search(r'"continueAvailable"\s*:\s*true\b', text):
            has_continue_true = True
        if has_complete_false or has_continue_true:
            complete_marker_seen = True

    if has_complete_false:
        signals.append("json_complete_false")
    if has_continue_true:
        signals.append("json_continue_available_true")
    if looks_json and json_parse_error is not None:
        signals.append("json_parse_broken")
        notes.append(f"JSON parse falhou: {json_parse_error}")

    # Heurística conservadora de risco.
    if any(s in {"truncation_marker", "json_complete_false", "json_continue_available_true", "json_parse_broken"} for s in signals):
        risk = "high"
    elif "unbalanced_code_fences" in signals:
        risk = "medium"
    elif signals and all(s == "missing_final_newline" for s in signals):
        risk = "low"
        notes.append("risco mantido baixo (sinal leve)")
    elif not signals:
        risk = "low"
    else:
        risk = "medium"

    result = {
        "path": str(p),
        "chars": chars,
        "lines": len(lines),
        "signals": signals,
        "truncated_risk": risk,
        "complete_marker_seen": complete_marker_seen,
        "notes": notes,
    }
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


class _CleanContextExtractor(HTMLParser):
    # AVISO: limpeza local best-effort. NÃO é garantia de captura completa;
    # o contrato de completude continua sendo `read_page` (kimi-webbridge).
    _SKIP_TAGS = {"script", "style", "nav", "noscript", "svg", "template"}
    _BLOCK_TAGS = {
        "p", "div", "br", "li", "ul", "ol", "section", "article", "main", "header", "footer",
        "h1", "h2", "h3", "h4", "h5", "h6", "tr", "td", "th", "thead", "tbody", "table",
        "pre", "blockquote", "hr", "form", "fieldset", "legend", "aside", "title",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self.parts: list[str] = []
        self.removed_tags: dict[str, int] = {}

    def _enter_skip(self, tag: str) -> None:
        self._skip_depth += 1
        self.removed_tags[tag] = self.removed_tags.get(tag, 0) + 1

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in self._SKIP_TAGS:
            self._enter_skip(tag)
            return
        if self._skip_depth:
            return
        if tag in self._BLOCK_TAGS:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("- ")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self._SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if tag in self._BLOCK_TAGS:
            self.parts.append("\n")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in self._SKIP_TAGS:
            self.removed_tags[tag] = self.removed_tags.get(tag, 0) + 1
            return
        if self._skip_depth:
            return
        if tag in self._BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if data:
            self.parts.append(data)

    def get_text(self) -> str:
        raw = "".join(self.parts).replace("\r\n", "\n").replace("\r", "\n")
        out_lines: list[str] = []
        blank = False
        for line in raw.split("\n"):
            collapsed = re.sub(r"[ \t\f\v]+", " ", line).strip()
            if collapsed == "-":
                collapsed = ""
            if not collapsed:
                if not blank:
                    out_lines.append("")
                blank = True
            else:
                out_lines.append(collapsed)
                blank = False
        return "\n".join(out_lines).strip()


def _clean_context_text(html_text: str) -> tuple[str, dict[str, int]]:
    parser = _CleanContextExtractor()
    parser.feed(html_text)
    parser.close()
    return parser.get_text(), parser.removed_tags


def cmd_clean_context(args: argparse.Namespace) -> int:
    # Limpeza local determinística (stdlib). Não usa rede, não executa scripts,
    # não substitui read_page como contrato de captura completa.
    if bool(args.file) == bool(args.text is not None):
        print("erro: informe exatamente um de --file ou --text", file=sys.stderr)
        return 2
    fmt = args.format or "json"
    if fmt not in ("json", "text"):
        print("erro: --format deve ser json|text", file=sys.stderr)
        return 2

    source: str
    if args.file:
        p = Path(args.file)
        try:
            raw = p.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"erro: não foi possível ler arquivo: {exc}", file=sys.stderr)
            return 2
        source = str(p)
    else:
        raw = args.text or ""
        source = "<text>"

    cleaned, removed_tags = _clean_context_text(raw)
    result = {
        "chars_before": len(raw),
        "chars_after": len(cleaned),
        "removed_tags": removed_tags,
        "text": cleaned,
    }

    if args.out:
        out_path = Path(args.out)
        if args.file:
            try:
                same = Path(args.file).resolve() == out_path.resolve()
            except OSError:
                same = str(Path(args.file)) == str(out_path)
            if same:
                print("erro: --out não pode sobrescrever o arquivo de entrada", file=sys.stderr)
                return 2
        try:
            _write_text(args.out, cleaned + ("" if cleaned == "" else "\n"))
        except OSError as exc:
            print(f"erro: não foi possível gravar --out: {exc}", file=sys.stderr)
            return 2

    if fmt == "text":
        sys.stdout.write(cleaned + ("" if cleaned == "" else "\n"))
    else:
        sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0



def _rpg_page_cursor(page: dict) -> str | None:
    for k in ("cursor", "currentCursor", "current_cursor", "page_cursor"):
        v = page.get(k)
        if isinstance(v, str) and v.strip():
            return v
    return None


def _rpg_page_next_cursor(page: dict) -> str | None:
    for k in ("nextCursor", "next_cursor", "next", "nextPageCursor"):
        if k not in page:
            continue
        v = page.get(k)
        if v is None:
            return None
        if isinstance(v, str):
            s = v.strip()
            return s if s else None
        return None
    return None


def _rpg_page_total_chars(page: dict) -> int | None:
    for k in ("totalChars", "total_chars", "total", "charCount", "char_count"):
        if k not in page:
            continue
        v = page.get(k)
        if isinstance(v, bool) or v is None:
            return None
        if isinstance(v, int):
            return v
        if isinstance(v, float) and v.is_integer():
            return int(v)
    return None


def _rpg_page_content_sig(page: dict) -> tuple[str | None, int | None]:
    for k in ("content_hash", "hash", "contentHash"):
        v = page.get(k)
        if isinstance(v, str) and v:
            return (f"hash:{v}", None)
    for k in ("content", "text", "markdown", "body", "chunk"):
        v = page.get(k)
        if isinstance(v, str):
            return (f"sha256:{_sha256_text(v)}", len(v))
    for k in ("content_len", "chars", "contentChars", "content_chars"):
        v = page.get(k)
        if isinstance(v, bool) or v is None:
            continue
        if isinstance(v, int) and v >= 0:
            return (f"len:{v}", v)
    return (None, None)


def _rpg_load_pages(raw: str) -> list[dict]:
    raw = raw.strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        pages: list[dict] = []
        for i, line in enumerate(raw.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"linha {i} não é JSON válido: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"linha {i} não é objeto JSON")
            pages.append(obj)
        return pages
    if isinstance(data, list):
        out: list[dict] = []
        for i, item in enumerate(data):
            if not isinstance(item, dict):
                raise ValueError(f"item #{i} não é objeto JSON")
            out.append(item)
        return out
    if isinstance(data, dict):
        for k in ("pages", "items", "observations", "chunks", "events"):
            v = data.get(k)
            if isinstance(v, list):
                out2: list[dict] = []
                for i, item in enumerate(v):
                    if not isinstance(item, dict):
                        raise ValueError(f"{k}[{i}] não é objeto JSON")
                    out2.append(item)
                return out2
        return [data]
    raise ValueError("entrada deve ser lista JSON, objeto JSON ou JSONL de objetos")


def evaluate_read_pages(pages: list[dict], *, max_pages: int = 50) -> dict:
    """Avaliador puro de sequência de páginas/chunks read_page (sem rede/browser)."""
    if max_pages < 1:
        raise ValueError("max_pages deve ser >= 1")

    pages_read = 0
    unique_cursors: list[str] = []
    seen_cursor_set: set[str] = set()
    seen_next_cursor_set: set[str] = set()
    last_cursor: str | None = None
    next_cursor: str | None = None
    complete_seen = False
    total_chars_observed: int | None = None
    retry_used = False
    stop_reason: str | None = None
    capture_status: str = "partial"
    prev_content_sig: str | None = None
    prev_content_len: int | None = None
    prev_total_chars: int | None = None

    def _mark_cursor(c: str | None) -> None:
        if c and c not in seen_cursor_set:
            seen_cursor_set.add(c)
            unique_cursors.append(c)

    def _result() -> dict:
        return {
            "pages_read": pages_read,
            "unique_cursors": unique_cursors,
            "last_cursor": last_cursor,
            "next_cursor": next_cursor,
            "complete_seen": complete_seen,
            "total_chars_observed": total_chars_observed,
            "retry_used": retry_used,
            "stop_reason": stop_reason,
            "capture_status": capture_status,
        }

    if not pages:
        return {
            "pages_read": 0,
            "unique_cursors": [],
            "last_cursor": None,
            "next_cursor": None,
            "complete_seen": False,
            "total_chars_observed": None,
            "retry_used": False,
            "stop_reason": "missing_next_cursor",
            "capture_status": "partial",
        }

    def _has_new(sig: str | None, clen: int | None, total: int | None, prev_sig: str | None, prev_len: int | None, prev_total: int | None, first: bool) -> bool:
        if sig is not None and prev_sig is not None:
            return sig != prev_sig
        if clen is not None and prev_len is not None:
            return clen != prev_len
        if total is not None and prev_total is not None:
            return total != prev_total
        return first

    def _eval_retry(page_r: dict, prev_sig: str | None, prev_len: int | None, prev_total: int | None, prev_nxt: str | None, prev_cur: str | None) -> None:
        nonlocal pages_read, last_cursor, next_cursor, complete_seen, total_chars_observed, stop_reason, capture_status
        if not isinstance(page_r, dict):
            raise ValueError("página de retentativa não é objeto JSON")
        if pages_read >= max_pages:
            stop_reason = "max_pages"
            capture_status = "partial"
            return
        pages_read += 1
        cur_r = _rpg_page_cursor(page_r)
        if cur_r is not None:
            last_cursor = cur_r
            _mark_cursor(cur_r)
        nxt_r = _rpg_page_next_cursor(page_r)
        next_cursor = nxt_r
        nxt_r_was_seen = nxt_r is not None and nxt_r in seen_cursor_set
        if nxt_r is not None:
            _mark_cursor(nxt_r)
        page_complete_r = page_r.get("complete") is True
        if page_complete_r:
            complete_seen = True
        total_r = _rpg_page_total_chars(page_r)
        sig_r, len_r = _rpg_page_content_sig(page_r)
        has_new_r = _has_new(sig_r, len_r, total_r, prev_sig, prev_len, prev_total, False)
        repeated_r = False
        if nxt_r is not None:
            if (cur_r is not None and nxt_r == cur_r) or (nxt_r in seen_next_cursor_set) or nxt_r_was_seen:
                repeated_r = True
            elif prev_nxt is not None and nxt_r == prev_nxt:
                repeated_r = True
            elif prev_cur is not None and nxt_r == prev_cur:
                repeated_r = True
        if total_r is not None:
            total_chars_observed = total_r
        if page_complete_r and has_new_r and not repeated_r:
            capture_status = "captured"
            stop_reason = "complete"
            return
        if repeated_r:
            stop_reason = "repeated_cursor"
        elif not has_new_r:
            stop_reason = "no_new_content"
        else:
            stop_reason = "retry_exhausted"
        capture_status = "partial"

    i = 0
    while i < len(pages):
        page = pages[i]
        if not isinstance(page, dict):
            raise ValueError(f"página #{i} não é objeto JSON")
        if pages_read >= max_pages:
            stop_reason = "max_pages"
            capture_status = "partial"
            return _result()

        pages_read += 1
        cur = _rpg_page_cursor(page)
        if cur is not None:
            last_cursor = cur
            _mark_cursor(cur)
        nxt = _rpg_page_next_cursor(page)
        next_cursor = nxt
        nxt_was_seen = nxt is not None and nxt in seen_cursor_set
        if nxt is not None:
            _mark_cursor(nxt)

        page_complete = page.get("complete") is True
        if page_complete:
            complete_seen = True

        total_chars = _rpg_page_total_chars(page)
        content_sig, content_len = _rpg_page_content_sig(page)
        has_new_content = _has_new(content_sig, content_len, total_chars, prev_content_sig, prev_content_len, prev_total_chars, pages_read == 1)

        total_chars_inconsistent = False
        if (not page_complete) and total_chars is not None and prev_total_chars is not None:
            if total_chars < prev_total_chars:
                total_chars_inconsistent = True
            elif total_chars > prev_total_chars and not has_new_content:
                total_chars_inconsistent = True
        if (not page_complete) and total_chars is not None and total_chars_observed is not None and total_chars < total_chars_observed:
            total_chars_inconsistent = True

        if total_chars is not None:
            total_chars_observed = total_chars
        elif content_len is not None and total_chars_observed is None:
            total_chars_observed = content_len

        repeated_cursor = False
        if nxt is None:
            cursor_issue = "missing_next_cursor"
        else:
            if (cur is not None and nxt == cur) or (nxt in seen_next_cursor_set) or nxt_was_seen:
                repeated_cursor = True
                cursor_issue = "repeated_cursor"
            else:
                cursor_issue = ""

        def _maybe_retry(reason: str) -> bool:
            nonlocal retry_used, stop_reason, capture_status, i
            stop_reason = reason
            capture_status = "partial"
            if (not retry_used) and (i + 1) < len(pages):
                retry_used = True
                if nxt is not None:
                    seen_next_cursor_set.add(nxt)
                prev_sig, prev_len, prev_total, prev_nxt, prev_cur = content_sig, content_len, total_chars, nxt, cur
                i += 1
                _eval_retry(pages[i], prev_sig, prev_len, prev_total, prev_nxt, prev_cur)
                return True
            return False

        if total_chars_inconsistent:
            stop_reason = "total_chars_inconsistent"
            capture_status = "partial"
            return _result()

        if not page_complete:
            if cursor_issue == "repeated_cursor":
                stop_reason = "repeated_cursor"
                capture_status = "partial"
                return _result()
            if cursor_issue == "missing_next_cursor":
                if _maybe_retry("missing_next_cursor"):
                    return _result()
                return _result()
            if not has_new_content:
                if _maybe_retry("no_new_content"):
                    return _result()
                return _result()
            # incompleto mas com next cursor válido e conteúdo novo: continua
            seen_next_cursor_set.add(nxt)  # type: ignore[arg-type]
            prev_content_sig, prev_content_len, prev_total_chars = content_sig, content_len, total_chars
            i += 1
            continue

        # complete == true
        capture_status = "captured"
        stop_reason = "complete"
        if nxt is not None:
            seen_next_cursor_set.add(nxt)
        return _result()

    if complete_seen:
        stop_reason = "complete"
        capture_status = "captured"
    else:
        stop_reason = "max_pages" if pages_read >= max_pages else "missing_next_cursor"
        capture_status = "partial"
    return _result()


def cmd_read_page_guard(args: argparse.Namespace) -> int:
    # Avaliador puro (sem rede/browser). Lê sequência JSON/JSONL e retorna decisão.
    if args.pages_file and args.pages_json is not None:
        print("erro: use --pages-file OU --pages-json (não ambos)", file=sys.stderr)
        return 2
    try:
        if args.pages_file:
            raw = _read_text(args.pages_file)
        elif args.pages_json is not None:
            raw = args.pages_json
        else:
            raw = sys.stdin.read()
        pages = _rpg_load_pages(raw)
        result = evaluate_read_pages(pages, max_pages=args.max_pages)
    except (ValueError, OSError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    out = json.dumps(result, ensure_ascii=False)
    if args.out:
        _write_text(args.out, out + "\n")
    sys.stdout.write(out + "\n")
    return 0

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Helper mínimo kimi-webbridge (stdlib, sem rede).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_fill = sub.add_parser("fill-cmd", help="Gera cmd.json para action=fill.")
    p_fill.add_argument("--session", required=True)
    p_fill.add_argument("--selector", required=True, help="Ex.: @e1 ou seletor CSS")
    g = p_fill.add_mutually_exclusive_group(required=True)
    g.add_argument("--prompt-file")
    g.add_argument("--prompt-text")
    p_fill.add_argument("--out", help="Arquivo de saída (default: stdout)")
    p_fill.set_defaults(func=cmd_fill_cmd)

    p_resp = sub.add_parser("save-response", help="Salva response.md com header FONTE EXTERNA, NAO CONFIAVEL.")
    p_resp.add_argument("--file", required=True)
    p_resp.add_argument("--session", required=True)
    p_resp.add_argument("--ext-id", required=True)
    p_resp.add_argument("--chat-url", required=True)
    p_resp.add_argument("--extraction-mode", default="raw_full", choices=["raw_full", "last_turn_anchor"])
    p_resp.add_argument("--captured-at")
    g2 = p_resp.add_mutually_exclusive_group(required=True)
    g2.add_argument("--text-file")
    g2.add_argument("--text")
    p_resp.set_defaults(func=cmd_save_response)

    p_ev = sub.add_parser("append-evidence", help="Append de 1 evento JSONL (append-only).")
    p_ev.add_argument("--file", required=True)
    p_ev.add_argument("--session", required=True)
    p_ev.add_argument("--ext-id", required=True)
    p_ev.add_argument("--phase", required=True,
                      help="preflight|find_tab|snapshot|fill|presend_fingerprint|submit|wait|postcheck|read_page|screenshot|state")
    p_ev.add_argument("--status", required=True, help="ok|fail|blocked|info|partial")
    p_ev.add_argument("--detail", help="JSON inline (objeto/valor); default {}")
    p_ev.add_argument("--ts")
    p_ev.add_argument("--duration-ms", type=int, dest="duration_ms", help="Duração opcional em ms")
    p_ev.add_argument("--cmd-count", type=int, dest="cmd_count", help="Contagem opcional de comandos")
    p_ev.set_defaults(func=cmd_append_evidence)

    p_batch = sub.add_parser(
        "append-evidence-batch",
        help="Append de N eventos JSONL (append-only). Valida campos mínimos e auto-preenche ts/detail quando ausentes.",
    )
    p_batch.add_argument("--file", required=True)
    gb = p_batch.add_mutually_exclusive_group(required=True)
    gb.add_argument("--events-file", help="Arquivo JSON com lista de eventos (objetos)")
    gb.add_argument("--events-json", help="JSON inline com lista de eventos (objetos)")
    p_batch.set_defaults(func=cmd_append_evidence_batch)

    p_v = sub.add_parser(
        "verify-presubmit",
        help=(
            "Verifica fingerprint pré-submit. Gate: qualquer mismatch => ok=false (exit 1). "
            "submit_externo_detectado=true sinaliza forte evidência de submit/turno externo "
            "(new_user_turn/state_divergent ou compositor vazio com expectativa de conteúdo não-vazio)."
        ),
    )
    p_v.add_argument("--expected-url", required=True)
    p_v.add_argument("--actual-url", required=True)
    p_v.add_argument("--expected-title")
    p_v.add_argument("--actual-title")
    gv = p_v.add_mutually_exclusive_group(required=False)
    gv.add_argument("--composer-text-file")
    gv.add_argument("--composer-text")
    p_v.add_argument("--composer-len", type=int)
    p_v.add_argument("--composer-head")
    p_v.add_argument("--expected-composer-len", type=int)
    p_v.add_argument("--expected-composer-head")
    p_v.add_argument("--expected-composer-sha256")
    p_v.add_argument("--expected-composer-fingerprint", help="Fingerprint esperado (string opaca; comparado com --composer-fingerprint)")
    p_v.add_argument("--composer-fingerprint", help="Fingerprint atual (string opaca)")
    p_v.add_argument("--composer-not-empty", action="store_true")
    p_v.add_argument("--head-n", type=int, default=120, help="Tamanho do head calculado a partir do texto (default: 120)")
    p_v.add_argument("--new-user-turn", action="store_true")
    p_v.add_argument("--state-divergent", action="store_true")
    p_v.add_argument("--state-divergent-reason")
    p_v.add_argument("--out", help="Arquivo de saída JSON (opcional; também imprime em stdout)")
    p_v.set_defaults(func=cmd_verify_presubmit)

    p_dom = sub.add_parser(
        "dom-condition-snippet",
        help="Gera snippet JS read-only para espera estrutural (P0). Não executa JS; saída JSON {snippet,description,read_only}.",
    )
    p_dom.add_argument("--spec-json", help="Spec JSON da condição (objeto). Alternativa a --condition.")
    p_dom.add_argument(
        "--condition",
        choices=["selector_present", "selector_visible", "selector_absent", "composer_empty", "all_of", "any_of"],
        help="Tipo da condição (uso com --selector ou --conditions-json).",
    )
    p_dom.add_argument("--selector", help="Seletor CSS (para selector_present/visible/absent/composer_empty).")
    p_dom.add_argument("--conditions-json", help="Lista JSON de condições (para all_of/any_of).")
    p_dom.add_argument("--out", help="Arquivo de saída JSON (opcional; também imprime em stdout)")
    p_dom.set_defaults(func=cmd_dom_condition_snippet)

    p_s = sub.add_parser("sanitize", help="Scan conservador de padrões sensíveis + SHA256 (sem rede).")
    gs = p_s.add_mutually_exclusive_group(required=True)
    gs.add_argument("--text-file")
    gs.add_argument("--text")
    p_s.add_argument("--out", help="Arquivo de saída JSON (opcional; também imprime em stdout)")
    p_s.set_defaults(func=cmd_sanitize)

    p_es = sub.add_parser(
        "evidence-summary",
        help="Resumo read-only de JSONL de evidência (contagens/timestamps/invalid_lines; sem rede).",
    )
    p_es.add_argument("--file", required=True, help="Arquivo JSONL de evidência (append-only), lido em modo read-only")
    p_es.set_defaults(func=cmd_evidence_summary)

    p_cs = sub.add_parser(
        "capture-summary",
        help="Resumo read-only de captura local com sinais heurísticos de truncamento/risco (sem rede).",
    )
    p_cs.add_argument("--file", required=True, help="Arquivo de texto/JSON capturado localmente (read-only)")
    p_cs.set_defaults(func=cmd_capture_summary)

    p_cc = sub.add_parser(
        "clean-context",
        help="Limpeza local determinística de HTML/texto (stdlib, sem rede; não substitui read_page).",
    )
    gcc = p_cc.add_mutually_exclusive_group(required=True)
    gcc.add_argument("--file", help="Arquivo HTML/texto local (read-only)")
    gcc.add_argument("--text", help="Texto/HTML inline")
    p_cc.add_argument("--out", help="Arquivo de saída para texto limpo (opcional; não sobrescreve entrada)")
    p_cc.add_argument("--format", choices=["json", "text"], default="json", help="Formato de saída no stdout (default: json)")
    p_cc.set_defaults(func=cmd_clean_context)

    p_rpg = sub.add_parser(
        "read-page-guard",
        help="Avaliador puro de sequência de páginas/chunks read_page (sem rede/browser): detecta avanço real e decide captured/partial com stop_reason.",
    )
    grp = p_rpg.add_mutually_exclusive_group(required=False)
    grp.add_argument("--pages-file", help="Arquivo JSON/JSONL com páginas/observações (default: stdin)")
    grp.add_argument("--pages-json", help="JSON inline com lista/objeto de páginas/observações")
    p_rpg.add_argument("--max-pages", type=int, default=50, help="Máximo de páginas/observações a avaliar (default: 50)")
    p_rpg.add_argument("--out", help="Arquivo de saída JSON (opcional; também imprime em stdout)")
    p_rpg.set_defaults(func=cmd_read_page_guard)

    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
