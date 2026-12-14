#!/usr/bin/env python3
"""Motor FSM mínimo F4 — transition-gates (S15/M2/V2-R4) + guardas checkable (S4/§4.3).

Consome `contracts/transition-gate-v1.json` como fonte da matriz de pré-condições
(mapeamento evento -> pré-condição publicado em V2-R4) e `contracts/fsm.v1.json`
para a flag `checkable` de cada guarda.

Modos:
  gate   — avalia a `precondition_observable` do evento contra o envelope de
           observação (estado atual + campos). Transição fora da matriz (evento
           desconhecido ou estado que não origina o par) => exit 2.
  guard  — executa APENAS guardas `checkable:true` (G-H3, G-H4, G-H7, G-H8,
           G-H9, G-H10). G-H1, G-H2, G-H5, G-H6 (`checkable:false`) são
           tratadas por protocolo/registro: o motor NÃO as executa como gate
           (solicitação de gate executável => exit 2, `handling=protocol_only`)
           — [LACUNA guardas não-executáveis] permanece.
  map    — publica a tabela evento -> pré-condição (V2-R4) direto da matriz.

Exit codes (M4): 0 = pass; 2 = blocked/violação; 3 = malformado/erro.

Semântica determinística da pré-condição (publicada no runbook F4):
  - expressão: termos separados por `;` são confluídos por AND; dentro do termo,
    AND liga mais forte que OR;
  - resolução de caminho: raiz do input primeiro; se qualquer segmento falhar no
    raiz, tenta-se o caminho inteiro dentro de `envelope`;
  - campo ausente => condição falsa (fail-closed) em qualquer comparação;
  - `present|exists|assigned|declared` => valor difere de None, "", False, [] e {};
  - `==`/`!=` exigem tipo idêntico ao literal; `<`/`>` exigem numérico.

Este motor NÃO é enforcement runtime: opera onde é invocado no caminho canônico
— [LACUNA runtime] permanece (bypass fora do wrapper não é impedido fisicamente).

Uso:
  python3 scripts/fsm-gate-motor-f4.py --mode gate --input caso.json [--log reg.jsonl]
  python3 scripts/fsm-gate-motor-f4.py --mode guard --input guarda.json [--log reg.jsonl]
  python3 scripts/fsm-gate-motor-f4.py --mode map
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MATRIX = ROOT / "contracts" / "transition-gate-v1.json"
DEFAULT_FSM = ROOT / "contracts" / "fsm.v1.json"
GUARDS_SCRIPT = ROOT / "scripts" / "validate-fsm-guards.py"

# Guardas com execução delegada ao validador F1 validate-fsm-guards.py
# (semântica alinhada; reuso sem alterar o F1). G-H7 é nativa do motor.
DELEGATED_GUARDS = {
    "G-H3": "G-H3",
    "G-H4": "G-H4",
    "G-H8": "D4",
    "G-H9": "R11",
    "G-H10": "G-H10",
}

TOKEN_RE = re.compile(
    r"""
      (?P<ws>\s+)
    | (?P<string>'[^']*'|"[^"]*")
    | (?P<list>\[[^\]]*\])
    | (?P<op><=|>=|==|!=|<|>)
    | (?P<kw>\b(?:AND|OR|in|present|exists|assigned|declared|true|false|null)\b)
    | (?P<num>-?\d+(?:\.\d+)?)
    | (?P<ident>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*)
    | (?P<punct>[(),;])
    """,
    re.VERBOSE,
)

ABSENT = object()


class ExprError(ValueError):
    """Expressão de pré-condição malformada (=> exit 3)."""


# --------------------------------------------------------------------------- #
# Avaliador determinístico de pré-condições (DSL da matriz S15)
# --------------------------------------------------------------------------- #

def tokenize(expr: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    while pos < len(expr):
        m = TOKEN_RE.match(expr, pos)
        if not m:
            raise ExprError(f"token inválido em {expr[pos:pos + 24]!r}")
        pos = m.end()
        kind = m.lastgroup or ""
        if kind == "ws":
            continue
        tokens.append((kind, m.group()))
    return tokens


def _parse_literal(tok: tuple[str, str]) -> Any:
    kind, val = tok
    if kind == "string":
        return val[1:-1]
    if kind == "num":
        return int(val) if re.fullmatch(r"-?\d+", val) else float(val)
    if kind == "kw" and val == "true":
        return True
    if kind == "kw" and val == "false":
        return False
    if kind == "kw" and val == "null":
        return None
    raise ExprError(f"literal inválido: {val!r}")


def _parse_list(raw: str) -> list[Any]:
    inner = raw[1:-1].strip()
    if not inner:
        return []
    out: list[Any] = []
    for piece in re.findall(r"'[^']*'|\"[^\"]*\"|-?\d+(?:\.\d+)?|true|false|null", inner):
        kind = "string" if piece[:1] in "'\"" else ("kw" if piece in ("true", "false", "null") else "num")
        out.append(_parse_literal((kind, piece)))
    # qualquer resto não consumido indica malformação
    residue = re.sub(r"'[^']*'|\"[^\"]*\"|-?\d+(?:\.\d+)?|true|false|null|\s*,\s*", "", inner)
    if residue.strip(", "):
        raise ExprError(f"lista malformada: {raw!r}")
    return out


class _Parser:
    def __init__(self, tokens: list[tuple[str, str]]) -> None:
        self.tokens = tokens
        self.i = 0

    def peek(self) -> tuple[str, str] | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def next(self) -> tuple[str, str]:
        tok = self.peek()
        if tok is None:
            raise ExprError("expressão truncada")
        self.i += 1
        return tok

    def parse(self) -> Any:
        node = self.parse_or()
        if self.peek() is not None:
            raise ExprError(f"token não consumido: {self.peek()!r}")
        return node

    def parse_or(self) -> Any:
        nodes = [self.parse_and()]
        while (tok := self.peek()) is not None and tok == ("kw", "OR"):
            self.next()
            nodes.append(self.parse_and())
        return nodes[0] if len(nodes) == 1 else ("or", nodes)

    def parse_and(self) -> Any:
        nodes = [self.parse_term()]
        while (tok := self.peek()) is not None and tok == ("kw", "AND"):
            self.next()
            nodes.append(self.parse_term())
        return nodes[0] if len(nodes) == 1 else ("and", nodes)

    def parse_term(self) -> Any:
        kind, val = self.next()
        if kind != "ident":
            raise ExprError(f"esperado campo, recebido {val!r}")
        path = val
        tok = self.peek()
        if tok is None:
            raise ExprError(f"campo {path!r} sem operador")
        if tok == ("kw", "present") or tok == ("kw", "exists") or tok == ("kw", "assigned") or tok == ("kw", "declared"):
            self.next()
            return ("exists", path)
        if tok[0] == "op":
            self.next()
            lit = _parse_literal(self.next())
            return ("cmp", path, tok[1], lit)
        if tok == ("kw", "in"):
            self.next()
            kind2, raw = self.next()
            if kind2 != "list":
                raise ExprError(f"esperado lista após 'in', recebido {raw!r}")
            return ("in", path, _parse_list(raw))
        raise ExprError(f"operador inválido após {path!r}: {tok!r}")


def parse_precondition(expr: str) -> Any:
    """Parseia a pré-condição: termos `;` confluídos por AND; AND > OR."""
    tokens = tokenize(expr)
    groups: list[Any] = []
    current: list[tuple[str, str]] = []
    for tok in tokens:
        if tok == ("punct", ";"):
            if not current:
                raise ExprError("termo vazio antes de ';'")
            groups.append(_Parser(current).parse())
            current = []
        else:
            current.append(tok)
    if not current and not groups:
        raise ExprError("pré-condição vazia")
    if current:
        groups.append(_Parser(current).parse())
    if len(groups) == 1:
        return groups[0]
    return ("and", groups)


def resolve_path(root: dict[str, Any], path: str) -> Any:
    segs = path.split(".")

    def walk(node: Any) -> Any:
        cur = node
        for seg in segs:
            if isinstance(cur, dict) and seg in cur:
                cur = cur[seg]
            else:
                return ABSENT
        return cur

    found = walk(root)
    if found is not ABSENT:
        return found
    env = root.get("envelope")
    if isinstance(env, dict):
        return walk(env)
    return ABSENT


def _present(v: Any) -> bool:
    return v is not None and v is not False and v not in ("", [], {})


def _same_type_equal(v: Any, lit: Any) -> bool:
    return type(v) is type(lit) and v == lit


def evaluate(node: Any, root: dict[str, Any]) -> bool:
    kind = node[0]
    if kind == "and":
        return all(evaluate(n, root) for n in node[1])
    if kind == "or":
        return any(evaluate(n, root) for n in node[1])
    if kind == "exists":
        return _present(resolve_path(root, node[1]))
    if kind == "in":
        v = resolve_path(root, node[1])
        if v is ABSENT:
            return False
        return any(_same_type_equal(v, lit) for lit in node[2])
    if kind == "cmp":
        v = resolve_path(root, node[1])
        op, lit = node[2], node[3]
        if v is ABSENT:
            return False  # fail-closed
        if op == "==":
            return _same_type_equal(v, lit)
        if op == "!=":
            return not _same_type_equal(v, lit)
        if op in ("<", ">", "<=", ">="):
            if isinstance(v, bool) or isinstance(lit, bool):
                return False
            if not isinstance(v, (int, float)) or not isinstance(lit, (int, float)):
                return False
            return {"<": v < lit, ">": v > lit, "<=": v <= lit, ">=": v >= lit}[op]
        raise ExprError(f"operador desconhecido: {op!r}")
    raise ExprError(f"nó desconhecido: {kind!r}")


# --------------------------------------------------------------------------- #
# Infra compartilhada
# --------------------------------------------------------------------------- #

def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def now_ts(explicit: str | None) -> str:
    if explicit:
        return explicit
    return datetime.now(timezone.utc).isoformat()


def canonical(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def emit(result: dict[str, Any], status: str, log_path: str | None, ts: str) -> int:
    exit_code = int(result.get("exit_code", 3))
    if log_path:
        lp = Path(log_path)
        if lp.parent and str(lp.parent) not in ("", "."):
            lp.parent.mkdir(parents=True, exist_ok=True)
        entry = dict(result)
        entry["ts"] = ts
        with lp.open("a", encoding="utf-8") as fh:
            fh.write(canonical(entry) + "\n")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    if exit_code == 0:
        print(f"OK fsm-gate-motor {status}")
    elif exit_code == 2:
        print(f"BLOCKED fsm-gate-motor {status}")
    else:
        print(f"ERROR fsm-gate-motor {status}")
    return exit_code


# --------------------------------------------------------------------------- #
# Modo gate — S15/M2/V2-R4
# --------------------------------------------------------------------------- #

def mode_gate(args: argparse.Namespace) -> int:
    try:
        payload = load_json(Path(args.input)) if args.input != "-" else json.loads(sys.stdin.read())
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler envelope: {e}", file=sys.stderr)
        return 3
    if not isinstance(payload, dict):
        print("ERROR: envelope deve ser objeto JSON", file=sys.stderr)
        return 3
    event = payload.get("event")
    state = payload.get("state")
    if not isinstance(event, str) or not event.strip():
        print("ERROR: envelope sem campo 'event' (string não vazia)", file=sys.stderr)
        return 3
    if not isinstance(state, str) or not state.strip():
        print("ERROR: envelope sem campo 'state' (string não vazia)", file=sys.stderr)
        return 3

    try:
        matrix = load_json(Path(args.matrix))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler matriz transition-gate: {e}", file=sys.stderr)
        return 3
    transitions = matrix.get("transitions") if isinstance(matrix, dict) else None
    if not isinstance(transitions, list):
        print("ERROR: matriz transition-gate sem lista 'transitions'", file=sys.stderr)
        return 3

    match = None
    for t in transitions:
        if isinstance(t, dict) and t.get("event") == event:
            match = t
            break
    if match is None:
        result = {
            "decision": "blocked",
            "event": event,
            "exit_code": 2,
            "reason_code": "outside_matrix",
            "state": state,
        }
        return emit(result, "gate outside_matrix", args.log, now_ts(args.now))
    for field in ("from", "to", "precondition_observable"):
        if not isinstance(match.get(field), str) or not match.get(field).strip():
            print(f"ERROR: transição {event!r} sem campo {field!r}", file=sys.stderr)
            return 3
    if match["from"] != state:
        result = {
            "decision": "blocked",
            "event": event,
            "exit_code": 2,
            "expected_from": match["from"],
            "reason_code": "state_not_in_matrix",
            "state": state,
        }
        return emit(result, "gate state_not_in_matrix", args.log, now_ts(args.now))

    expr = match["precondition_observable"]
    try:
        ast = parse_precondition(expr)
        ok = evaluate(ast, payload)
    except ExprError as e:
        print(f"ERROR: pré-condição malformada ({event}): {e}", file=sys.stderr)
        return 3

    result = {
        "decision": "allowed" if ok else "blocked",
        "event": event,
        "exit_code": 0 if ok else 2,
        "exit_on_block": match.get("exit_on_block"),
        "from": match["from"],
        "precondition": expr,
        "precondition_result": ok,
        "reason_code": "precondition_true" if ok else "precondition_false",
        "state": state,
        "to": match["to"] if ok else None,
    }
    return emit(result, "gate " + result["reason_code"], args.log, now_ts(args.now))


# --------------------------------------------------------------------------- #
# Modo guard — apenas checkable:true (S4/§4.3)
# --------------------------------------------------------------------------- #

def _delegate(guard: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Delega a evaluação ao validador F1 validate-fsm-guards.py (exit 0/1/2 -> 0/2/3)."""
    try:
        r = subprocess.run(
            [sys.executable, str(GUARDS_SCRIPT), "--input", "-"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao delegar {guard}: {e}", file=sys.stderr)
        return 3, {}
    res: dict[str, Any] = {}
    for line in reversed(r.stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                res = json.loads(line)
            except Exception:  # noqa: BLE001
                res = {}
            break
    if r.returncode == 0:
        return 0, res
    if r.returncode == 1:
        if res.get("decision") == "invalid_input":
            return 3, res
        return 2, res
    return 3, res


def _require(payload: dict[str, Any], field: str, types: tuple[type, ...], *, min_int: int | None = None) -> Any:
    v = payload.get(field)
    # bool é subclasse de int; excluído explicitamente quando não é tipo desejado
    if not isinstance(v, types) or (isinstance(v, bool) and bool not in types):
        raise ValueError(f"campo {field!r} inválido ou ausente")
    if min_int is not None and (not isinstance(v, int) or isinstance(v, bool) or v < min_int):
        raise ValueError(f"campo {field!r} deve ser inteiro >= {min_int}")
    if types == (str,) and not str(v).strip():
        raise ValueError(f"campo {field!r} vazio")
    return v


def mode_guard(args: argparse.Namespace) -> int:
    try:
        payload = load_json(Path(args.input)) if args.input != "-" else json.loads(sys.stdin.read())
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler entrada de guarda: {e}", file=sys.stderr)
        return 3
    if not isinstance(payload, dict):
        print("ERROR: entrada de guarda deve ser objeto JSON", file=sys.stderr)
        return 3
    guard = payload.get("guard")
    if not isinstance(guard, str) or not guard.strip():
        print("ERROR: entrada sem campo 'guard'", file=sys.stderr)
        return 3

    try:
        fsm = load_json(Path(args.fsm))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler contrato fsm: {e}", file=sys.stderr)
        return 3
    guards = fsm.get("guards") if isinstance(fsm, dict) else None
    if not isinstance(guards, dict):
        print("ERROR: contrato fsm sem mapa 'guards'", file=sys.stderr)
        return 3
    entry = guards.get(guard)
    if not isinstance(entry, dict):
        result = {
            "decision": "error",
            "exit_code": 3,
            "executed": False,
            "guard": guard,
            "reason_code": "unknown_guard",
        }
        return emit(result, "guard unknown_guard", args.log, now_ts(args.now))
    checkable = entry.get("checkable") is True

    if not checkable:
        # checkable:false => protocolo/registro; NÃO há gate executável
        # (não prometer enforcement — [LACUNA guardas não-executáveis]).
        result = {
            "checkable": False,
            "decision": "protocol_only_not_executable",
            "executed": False,
            "exit_code": 2,
            "guard": guard,
            "handling": "protocol_only",
            "reason_code": "guard_not_checkable_protocol_only",
            "registro": (
                f"{guard} e demais checkable:false (G-H1, G-H2, G-H5, G-H6) são tratados "
                "por protocolo/registro, nunca como gate executável "
                "[LACUNA guardas não-executáveis]"
            ),
            "sot_ref": entry.get("sot"),
        }
        return emit(result, "guard protocol_only", args.log, now_ts(args.now))

    # ---- execução das guardas checkable:true ----
    decision = ""
    findings: list[Any] = []
    via = "motor_native"
    result_extra: dict[str, Any] = {}
    try:
        if guard in DELEGATED_GUARDS:
            delegated = dict(payload)
            delegated["guard"] = DELEGATED_GUARDS[guard]
            if guard == "G-H8":
                episode_id = _require(payload, "episode_id", (str,))
                skill = _require(payload, "skill", (str,))
                activation_count = _require(payload, "activation_count", (int,), min_int=0)
                delegated = {
                    "guard": "D4",
                    "counter": "skill_ativacao",
                    "current": activation_count,
                    "same_episode": True,
                }
                result_extra = {"episode_id": episode_id, "skill": skill, "activation_count": activation_count}
            elif guard == "G-H9":
                summary_present = _require(payload, "summary_present", (bool,))
                summary_valid = _require(payload, "summary_valid", (bool,))
                redeleg = _require(payload, "redelegacao_resumo_invalido", (int,), min_int=0)
                delegated = {
                    "guard": "R11",
                    "summary_present": summary_present,
                    "summary_valid": summary_valid,
                    "redelegacao_resumo_invalido": redeleg,
                }
                result_extra = {"redelegacao_resumo_invalido": redeleg}
            else:
                result_extra = {}
            exit_code, res = _delegate(guard, delegated)
            decision = str(res.get("decision", ""))
            findings = res.get("findings", []) if isinstance(res.get("findings"), list) else []
            via = "validate-fsm-guards.py"
        elif guard == "G-H7":
            skill = _require(payload, "skill", (str,))
            activation_requested = _require(payload, "activation_requested", (bool,))
            trigger_verifiable = _require(payload, "trigger_verifiable", (bool,))
            blocked = activation_requested and not trigger_verifiable
            exit_code = 2 if blocked else 0
            decision = "block_no_verifiable_trigger" if blocked else "allow"
            findings = [
                {
                    "code": "G-H7-BLOCK" if blocked else "G-H7-OK",
                    "severity": "ERROR" if blocked else "INFO",
                    "message": (
                        f"skill {skill!r} sem gatilho verificável: ativação bloqueada"
                        if blocked
                        else f"skill {skill!r} com gatilho verificável"
                    ),
                }
            ]
            result_extra = {"skill": skill}
        else:  # pragma: no cover - contrato fsm pode crescer; tratar como não implementado
            print(f"ERROR: guarda checkable {guard!r} sem avaliador no motor F4", file=sys.stderr)
            return 3
    except ValueError as e:
        print(f"ERROR: entrada de guarda malformada ({guard}): {e}", file=sys.stderr)
        return 3

    result: dict[str, Any] = {
        "checkable": True,
        "decision": decision,
        "executed": True,
        "exit_code": exit_code,
        "findings": findings,
        "guard": guard,
        "handling": "executable_gate",
        "reason_code": "guard_allow" if exit_code == 0 else "guard_block",
        "sot_ref": entry.get("sot"),
        "via": via,
    }
    result.update(result_extra)
    return emit(result, "guard " + result["reason_code"], args.log, now_ts(args.now))


# --------------------------------------------------------------------------- #
# Modo map — tabela evento -> pré-condição publicada (V2-R4)
# --------------------------------------------------------------------------- #

def mode_map(args: argparse.Namespace) -> int:
    try:
        matrix = load_json(Path(args.matrix))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: falha ao ler matriz transition-gate: {e}", file=sys.stderr)
        return 3
    transitions = matrix.get("transitions") if isinstance(matrix, dict) else None
    if not isinstance(transitions, list):
        print("ERROR: matriz transition-gate sem lista 'transitions'", file=sys.stderr)
        return 3
    rows = []
    for i, t in enumerate(transitions):
        if not isinstance(t, dict):
            print(f"ERROR: transitions[{i}] não é objeto", file=sys.stderr)
            return 3
        rows.append(
            {
                "event": t.get("event"),
                "from": t.get("from"),
                "to": t.get("to"),
                "precondition_observable": t.get("precondition_observable"),
                "exit_on_block": t.get("exit_on_block"),
            }
        )
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True))
    print(f"OK fsm-gate-motor map events={len(rows)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Motor FSM mínimo F4 (transition-gates + guardas checkable).")
    ap.add_argument("--mode", choices=("gate", "guard", "map"), default="gate")
    ap.add_argument("--input", help="JSON de entrada ('-' para stdin); obrigatório em gate/guard")
    ap.add_argument("--matrix", default=str(DEFAULT_MATRIX), help="Matriz transition-gate v1 (fonte)")
    ap.add_argument("--fsm", default=str(DEFAULT_FSM), help="Contrato fsm v1 (flag checkable das guardas)")
    ap.add_argument("--log", help="Registro JSONL append-only da avaliação")
    ap.add_argument("--now", help="Timestamp fixo para o registro (determinismo/testes)")
    args = ap.parse_args(argv)

    if args.mode in ("gate", "guard") and not args.input:
        print("ERROR: modo gate/guard exige --input", file=sys.stderr)
        return 3
    if args.mode == "gate":
        return mode_gate(args)
    if args.mode == "guard":
        return mode_guard(args)
    return mode_map(args)


if __name__ == "__main__":
    raise SystemExit(main())
