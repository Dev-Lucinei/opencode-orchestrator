#!/usr/bin/env python3
"""Cross-check M8-b do limiar F0 (baseline p95 + tolerância).

Compara medições atuais (actual) contra `workspace/baseline-f0.json` (F0) usando
a regra: p95_atual <= p95_baseline * (1 + x_percent/100). Regressão => exit 2.

Não presume PASS: exit 0 só quando TODAS as comparações passam com evidência.

Exit codes (M4): 0 ok | 2 regressão/violação | 3 malformado/uso/erro.
Exit 3 nunca significa PASS.

Uso:
  python3 scripts/validate-baseline-f0-m8b.py --actual atual.json [--baseline workspace/baseline-f0.json] [--profile-match same|skip] [--json]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASELINE = ROOT / "workspace" / "baseline-f0.json"


def emit(reason_code: str, message: str, *, exit_code: int, ok: bool = False, **extra: Any) -> int:
    out: dict[str, Any] = {
        "ok": ok,
        "error": reason_code,
        "message": message,
        "exit_code": exit_code,
        "reason_code": reason_code,
        "tool": "validate-baseline-f0-m8b",
    }
    out.update(extra)
    print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    label = "ERROR" if exit_code == 3 else ("VIOLATION" if exit_code == 2 else "OK")
    print(f"{label} validate-baseline-f0-m8b {reason_code}: {message}", file=sys.stderr)
    return exit_code


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def get_p95(measurement: dict[str, Any]) -> float | None:
    lat = measurement.get("latency_ms")
    if not isinstance(lat, dict):
        return None
    p95 = lat.get("p95")
    if not is_number(p95):
        return None
    val = float(p95)
    # p95 deve ser finito e positivo (> 0); negativo/zero/NaN/inf => inválido (fail-closed)
    if not math.isfinite(val) or val <= 0:
        return None
    return val


def validate_baseline_shape(b: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(b, dict):
        return ["baseline_not_object"]
    if b.get("schema_version") != "baseline-f0.v1":
        errs.append("baseline_schema_version_invalid")
    tol = b.get("tolerance")
    if not isinstance(tol, dict):
        errs.append("baseline_tolerance_missing")
    else:
        xp = tol.get("x_percent")
        if not is_number(xp) or float(xp) <= 0:
            errs.append("baseline_tolerance_x_percent_invalid")
        rule = tol.get("rule")
        if not isinstance(rule, str) or not rule.strip():
            errs.append("baseline_tolerance_rule_missing")
    meas = b.get("measurements")
    if not isinstance(meas, list) or not meas:
        errs.append("baseline_measurements_missing")
    else:
        for i, m in enumerate(meas):
            if not isinstance(m, dict):
                errs.append(f"baseline_measurement_not_object:{i}")
                continue
            name = m.get("name")
            if not isinstance(name, str) or not name.strip():
                errs.append(f"baseline_measurement_name_invalid:{i}")
            if get_p95(m) is None:
                errs.append(f"baseline_measurement_p95_invalid:{i}")
    return errs


def validate_actual_shape(a: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(a, dict):
        return ["actual_not_object"]
    meas = a.get("measurements")
    if not isinstance(meas, list):
        errs.append("actual_measurements_missing")
    elif len(meas) == 0:
        errs.append("actual_measurements_empty")
    else:
        for i, m in enumerate(meas):
            if not isinstance(m, dict):
                errs.append(f"actual_measurement_not_object:{i}")
                continue
            name = m.get("name")
            if not isinstance(name, str) or not name.strip():
                errs.append(f"actual_measurement_name_invalid:{i}")
            if get_p95(m) is None:
                errs.append(f"actual_measurement_p95_invalid:{i}")
    return errs


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # noqa: A003
        raise ValueError(f"usage:{message}")


def main(argv: list[str] | None = None) -> int:
    ap = _Parser(prog="validate-baseline-f0-m8b.py")
    ap.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    ap.add_argument("--actual", required=True, help="JSON com medições atuais")
    ap.add_argument("--profile-match", choices=["same", "skip"], default="same")
    ap.add_argument("--json", action="store_true")
    try:
        args = ap.parse_args(argv)
    except ValueError as e:
        return emit("usage_error", str(e), exit_code=3)

    try:
        baseline = load_json(Path(args.baseline))
    except Exception as e:  # noqa: BLE001
        return emit("baseline_read_error", f"falha ao ler baseline: {e}", exit_code=3)
    b_errs = validate_baseline_shape(baseline)
    if b_errs:
        return emit("baseline_invalid", ";".join(b_errs), exit_code=3, baseline_ref=str(args.baseline))

    try:
        actual = load_json(Path(args.actual))
    except Exception as e:  # noqa: BLE001
        return emit("actual_read_error", f"falha ao ler actual: {e}", exit_code=3)
    a_errs = validate_actual_shape(actual)
    if a_errs:
        # vazio/malformado => exit 3
        return emit("actual_invalid", ";".join(a_errs), exit_code=3, baseline_ref=str(args.baseline))

    tol = baseline["tolerance"]
    x_percent = float(tol["x_percent"])
    tol_rule = tol.get("rule")

    # profile check (honesto/prático, fail-closed para PASS)
    profile_match = args.profile_match
    profile_note = "skip_requested" if profile_match == "skip" else "same_profile_assumed_no_conflict_detected"
    if profile_match == "same":
        b_commit = baseline.get("commit_sha")
        a_commit = actual.get("commit_sha") if isinstance(actual, dict) else None
        b_fp = baseline.get("environment_fingerprint")
        a_fp = actual.get("environment_fingerprint") if isinstance(actual, dict) else None
        # Regra determinística: profile-match=same exige fingerprint no actual (dict) verificado.
        # Sem fingerprint no actual => NÃO PASS (exit 2). Comparação mínima: os+python.
        if not isinstance(a_fp, dict):
            return emit(
                "profile_unverified",
                "profile-match=same exige environment_fingerprint (objeto) no actual; fingerprint ausente/inválido => NÃO PASS",
                exit_code=2,
                baseline_ref=str(args.baseline),
                profile_match=profile_match,
            )
        if not isinstance(b_fp, dict):
            return emit(
                "profile_unverified",
                "profile-match=same exige environment_fingerprint (objeto) no baseline para verificação; ausente/inválido => NÃO PASS",
                exit_code=2,
                baseline_ref=str(args.baseline),
                profile_match=profile_match,
            )
        compared_keys: list[str] = []
        for k in ("os", "python"):
            bv = b_fp.get(k)
            av = a_fp.get(k)
            if not isinstance(bv, str) or not isinstance(av, str):
                return emit(
                    "profile_unverified",
                    f"profile-match=same exige chave {k!r} (string) em baseline e actual para verificação; ausente/inválida => NÃO PASS",
                    exit_code=2,
                    baseline_ref=str(args.baseline),
                    profile_match=profile_match,
                    missing_key=k,
                )
            if bv != av:
                return emit(
                    "profile_mismatch",
                    f"profile mismatch em {k}: baseline={bv!r} actual={av!r}",
                    exit_code=2,
                    baseline_ref=str(args.baseline),
                    profile_match=profile_match,
                )
            compared_keys.append(k)
        profile_note = f"same_profile_verified_keys={','.join(compared_keys)}"
        if isinstance(a_commit, str) and isinstance(b_commit, str) and a_commit != b_commit:
            # mesma "profile class" é o critério; commit diferente não é automaticamente mismatch,
            # mas reportamos honestamente. Não bloquear só por commit.
            profile_note += f";commit_differs(baseline={b_commit[:12]},actual={a_commit[:12]})"

    baseline_by_name: dict[str, dict[str, Any]] = {}
    for m in baseline["measurements"]:
        if isinstance(m, dict) and isinstance(m.get("name"), str):
            baseline_by_name[m["name"]] = m
    actual_by_name: dict[str, dict[str, Any]] = {}
    for m in actual["measurements"]:
        if isinstance(m, dict) and isinstance(m.get("name"), str):
            actual_by_name[m["name"]] = m

    results: list[dict[str, Any]] = []
    regressions: list[str] = []
    missing: list[str] = []  # actual presente mas sem comando no baseline
    missing_in_actual: list[str] = []  # baseline exige, mas actual não trouxe (cobertura incompleta)

    # Cobertura total: TODAS as medições do baseline devem estar presentes no actual.
    for name, b in baseline_by_name.items():
        if name not in actual_by_name:
            missing_in_actual.append(name)
            baseline_p95 = get_p95(b)
            results.append({
                "name": name,
                "actual_p95_ms": None,
                "baseline_p95_ms": baseline_p95,
                "limit_p95_ms": (baseline_p95 * (1.0 + x_percent / 100.0)) if baseline_p95 is not None else None,
                "status": "missing_in_actual",
            })

    for m in actual["measurements"]:
        name = m["name"]
        actual_p95 = get_p95(m)
        assert actual_p95 is not None  # já validado
        b = baseline_by_name.get(name)
        if b is None:
            missing.append(name)
            results.append({
                "name": name,
                "actual_p95_ms": actual_p95,
                "baseline_p95_ms": None,
                "limit_p95_ms": None,
                "status": "missing_baseline_command",
            })
            continue
        baseline_p95 = get_p95(b)
        assert baseline_p95 is not None
        limit = baseline_p95 * (1.0 + x_percent / 100.0)
        ok = actual_p95 <= limit
        status = "pass" if ok else "regression"
        if not ok:
            regressions.append(name)
        results.append({
            "name": name,
            "actual_p95_ms": actual_p95,
            "baseline_p95_ms": baseline_p95,
            "limit_p95_ms": limit,
            "delta_ms": actual_p95 - baseline_p95,
            "delta_pct": ((actual_p95 / baseline_p95) - 1.0) * 100.0 if baseline_p95 else None,
            "status": status,
        })

    verdict = "pass" if (not regressions and not missing and not missing_in_actual) else "blocked"
    exit_code = 0 if verdict == "pass" else 2
    if verdict == "pass":
        reason = "ok"
    elif missing_in_actual:
        reason = "missing_baseline_measurements_in_actual"
    elif missing:
        reason = "missing_baseline_command"
    else:
        reason = "regression"

    out = {
        "ok": verdict == "pass",
        "gate": "baseline-f0-m8b",
        "verdict": verdict,
        "reason_code": reason,
        "exit_code": exit_code,
        "baseline_ref": str(args.baseline),
        "baseline_schema_version": baseline.get("schema_version"),
        "tolerance": {"x_percent": x_percent, "rule": tol_rule},
        "profile_match": profile_match,
        "profile_note": profile_note,
        "comparisons": results,
        "missing_baseline_commands": missing,
        "missing_in_actual": missing_in_actual,
        "regressions": regressions,
    }
    print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    if exit_code == 0:
        print("OK baseline-f0-m8b")
    else:
        print(f"VIOLATION baseline-f0-m8b {reason}: missing={missing} regressions={regressions}", file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": "internal_error", "message": str(e), "exit_code": 3, "reason_code": "internal_error", "tool": "validate-baseline-f0-m8b"}, ensure_ascii=False, sort_keys=True))
        print(f"ERROR validate-baseline-f0-m8b internal_error: {e}", file=sys.stderr)
        raise SystemExit(3)
