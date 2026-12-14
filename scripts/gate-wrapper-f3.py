#!/usr/bin/env python3
"""Wrapper canônico F3 (M6/M8): avalia uma observação de gate e aplica o modo
registrado no control plane (contracts/control-plane-f3.json).

Exit codes (M4):
  0  pass  — report-only/disabled nunca bloqueiam (M8-c); decision=pass em block
  2  blocked — somente mode=block com decision=blocked (caminho canônico)
  3  erro/malformado — nunca é PASS; não autoriza side-effect

Efeitos colaterais: somente a trilha explícita solicitada pelo chamador
(--log JSONL e --metrics-out). O wrapper NÃO executa o gate alvo nem qualquer
comando arbitrário. Fora do wrapper o bypass permanece possível —
[LACUNA runtime] declarada; nada aqui afirma impedimento físico de bypass.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = REPO_ROOT / "contracts" / "control-plane-f3.json"
CATALOG_PATH = REPO_ROOT / "contracts" / "enforcement-points-f2.json"

DECISIONS = {"pass", "blocked", "error"}
DECISION_EXIT = {"pass": 0, "blocked": 2, "error": 3}
MODES = {"report-only", "block", "disabled"}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def now_ts(explicit: str | None) -> str:
    if explicit:
        return explicit
    return datetime.now(timezone.utc).isoformat()


def metrics_from_log(log_path: str | None, gate: str) -> dict[str, Any]:
    counts: dict[str, Any] = {
        "evaluations": 0,
        "pass": 0,
        "blocked": 0,
        "error": 0,
        "last_ts": None,
    }
    if not log_path:
        return counts
    p = Path(log_path)
    if not p.exists():
        return counts
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(ev, dict) or ev.get("gate") != gate:
            continue
        counts["evaluations"] += 1
        d = ev.get("decision")
        if d in ("pass", "blocked", "error"):
            counts[d] += 1
        if isinstance(ev.get("ts"), str):
            counts["last_ts"] = ev["ts"]
    return counts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="JSON com observação: gate, decision, reason_code")
    ap.add_argument("--contract", default=str(CONTRACT_PATH))
    ap.add_argument("--catalog", default=str(CATALOG_PATH))
    ap.add_argument("--log", help="Trilha JSONL append-only (audit trail explícito)")
    ap.add_argument("--metrics-out", help="Arquivo JSON de métricas do gate")
    ap.add_argument("--now", help="Timestamp fixo para replay/teste")
    args = ap.parse_args()

    try:
        obs = load_json(Path(args.input))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler observação: {e}", file=sys.stderr)
        return 3
    if not isinstance(obs, dict):
        print("ERROR: observação deve ser objeto JSON", file=sys.stderr)
        return 3

    gate = obs.get("gate")
    decision = obs.get("decision")
    reason = obs.get("reason_code")
    if not isinstance(gate, str) or not gate.strip():
        print("ERROR: observação sem gate", file=sys.stderr)
        return 3
    if decision not in DECISIONS:
        print(f"ERROR: decision inválida {decision!r} (esperado pass|blocked|error)", file=sys.stderr)
        return 3
    if not isinstance(reason, str) or not reason.strip():
        print("ERROR: observação sem reason_code", file=sys.stderr)
        return 3
    if "exit_code" in obs and obs["exit_code"] != DECISION_EXIT[decision]:
        print(
            f"ERROR: exit_code {obs['exit_code']!r} incompatível com decision {decision!r}",
            file=sys.stderr,
        )
        return 3

    try:
        contract = load_json(Path(args.contract))
        catalog = load_json(Path(args.catalog))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler contrato/catálogo: {e}", file=sys.stderr)
        return 3
    if not isinstance(contract, dict) or not isinstance(catalog, dict):
        print("ERROR: contrato e catálogo devem ser objetos JSON", file=sys.stderr)
        return 3

    entries = contract.get("entries")
    entry = None
    if isinstance(entries, list):
        for e in entries:
            if isinstance(e, dict) and e.get("gate") == gate:
                entry = e
                break
    if entry is None:
        print(f"ERROR: gate {gate!r} sem entrada no control plane F3", file=sys.stderr)
        return 3
    mode = entry.get("mode")
    if mode not in MODES:
        print(f"ERROR: mode inválido no control plane para {gate!r}: {mode!r}", file=sys.stderr)
        return 3

    cat_gates = catalog.get("gates")
    cat_entry = None
    if isinstance(cat_gates, list):
        for g in cat_gates:
            if isinstance(g, dict) and g.get("gate_name") == gate:
                cat_entry = g
                break
    if cat_entry is None:
        print(f"ERROR: gate {gate!r} sem enforcement_point registrado no catálogo F2", file=sys.stderr)
        return 3
    enforcement_point = cat_entry.get("enforcement_point")

    # Semântica de modo (M6/M8): report-only e disabled nunca bloqueiam;
    # error propaga exit 3 (nunca PASS) em qualquer modo.
    if decision == "error":
        exit_code = 3
    elif mode == "block":
        exit_code = DECISION_EXIT[decision]
    else:
        exit_code = 0

    ts = now_ts(args.now)
    event = {
        "event_id": uuid.uuid4().hex,
        "ts": ts,
        "gate": gate,
        "mode": mode,
        "decision": decision,
        "reason_code": reason,
        "exit_code": exit_code,
        "enforcement_point": enforcement_point,
        "blocking": exit_code == 2,
    }

    if args.log:
        log_path = Path(args.log)
        if log_path.parent and str(log_path.parent) not in ("", "."):
            log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")

    metrics = metrics_from_log(args.log, gate) if args.log else {
        "evaluations": 1,
        "pass": 1 if decision == "pass" else 0,
        "blocked": 1 if decision == "blocked" else 0,
        "error": 1 if decision == "error" else 0,
        "last_ts": ts,
    }

    if args.metrics_out:
        mpath = Path(args.metrics_out)
        if mpath.parent and str(mpath.parent) not in ("", "."):
            mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_text(
            json.dumps(
                {"gate": gate, "metrics": metrics, "updated_at": ts},
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )

    print(
        json.dumps(
            {
                "ok": exit_code == 0,
                "gate": gate,
                "mode": mode,
                "decision": decision,
                "reason_code": reason,
                "exit_code": exit_code,
                "blocking": exit_code == 2,
                "enforcement_point": enforcement_point,
                "side_effect": "none",
                "metrics": metrics,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    if exit_code == 2:
        print(
            f"VIOLATION: gate {gate} bloqueado (mode=block, decision=blocked, reason={reason})",
            file=sys.stderr,
        )
        print("BLOCKED gate-wrapper-f3")
        return 2
    if exit_code == 3:
        print(f"ERROR: gate {gate} em estado de erro (decision=error, reason={reason})", file=sys.stderr)
        print("ERROR gate-wrapper-f3")
        return 3
    print("OK gate-wrapper-f3")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
