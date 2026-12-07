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

Não executa comandos arbitrários, não faz rede, não altera estado do daemon.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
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

    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
