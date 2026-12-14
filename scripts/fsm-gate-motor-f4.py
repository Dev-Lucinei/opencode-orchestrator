#!/usr/bin/env python3
"""Motor FSM mínimo F4 — transition-gates (S15/M2/V2-R4) + guardas checkable (S4/§4.3).

Consome `contracts/transition-gate-v1.json` como fonte da matriz de pré-condições
(mapeamento evento -> pré-condição publicado em V2-R4) e `contracts/fsm.v1.json`
para a flag `checkable` de cada guarda.

Modos:
  gate   — avalia a `precondition_observable` do evento contra o envelope de
           observação (estado atual + campos). Transição fora da matriz (evento
           desconhecido ou estado que não origina o par) => exit 2.
  guard  — executa APENAS guardas `checkable:true` com fonte externa conferível
           (apenas G-H8, derivada do counter-store via `--store`). G-H3, G-H4,
           G-H7, G-H9, G-H10 têm entrada decisiva autorreportada pelo chamador e
           sem fonte externa conferível ⇒ rebaixadas para `protocol_only`
           (exit 2, `executed:false`; [LACUNA fonte externa]). G-H1, G-H2, G-H5,
           G-H6 (`checkable:false`) permanecem por protocolo/registro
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
  python3 scripts/fsm-gate-motor-f4.py --mode guard --input guarda.json --store s.jsonl [--log reg.jsonl]
  python3 scripts/fsm-gate-motor-f4.py --mode map
"""
from __future__ import annotations

import argparse
import json
import os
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

# Guarda com execução delegada ao validador F1 validate-fsm-guards.py
# (semântica alinhada; reuso sem alterar o F1). G-H8 deriva do counter-store.
DELEGATED_GUARDS = {
    "G-H8": "D4",
}

# P0-3 (inventário de fontes de verdade): guardas cuja entrada decisiva é
# autorreportada pelo chamador, sem fonte externa conferível ⇒ rebaixadas para
# protocol_only (checkable:false, executed:false, exit 2). O contrato
# fsm.v1.json continua marcando checkable:true — a divergência é declarada no
# inventário do runbook F4. [LACUNA fonte externa G-H3/G-H4/G-H7/G-H9/G-H10]
DOWNGRADED_GUARDS: dict[str, dict[str, Any]] = {
    "G-H3": {"lacuna": "fonte externa G-H3", "campos": ["evidence_status", "proposed_work_status"]},
    "G-H4": {
        "lacuna": "fonte externa G-H4",
        "campos": ["conflicting_sources", "proposed_work_status", "silent_choice", "conflict_owner", "action_binary"],
    },
    # P0-2: sem infra de segredos fora do controle do chamador; expected_token no
    # payload é ignorado como fonte e nunca impresso.
    "G-H7": {
        "lacuna": "fonte token G-H7",
        "campos": ["activation_requested", "trigger_verifiable", "expected_token"],
    },
    "G-H9": {
        "lacuna": "fonte externa G-H9",
        "campos": ["summary_present", "summary_valid", "redelegacao_resumo_invalido"],
    },
    "G-H10": {
        "lacuna": "fonte externa G-H10",
        "campos": [
            "classe_autonomia",
            "irreversible_action",
            "gate_confirmed",
            "options",
            "impact",
            "rollback",
            "evidence",
        ],
    },
}


class StoreUnavailable(Exception):
    """Sem `--store`, arquivo inexistente ou ilegível ⇒ fail-closed exit 2."""


class StoreUnreadable(Exception):
    """Store existe mas não pôde ser lido (PermissionError, IsADirectoryError...)
    ⇒ exit 3 (infra/malformado), JSON em stdout sem traceback (P1-2)."""


class StoreMalformed(Exception):
    """Counter-store não legível como JSONL de objetos ⇒ exit 3 (malformado)."""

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
        try:
            if lp.parent and str(lp.parent) not in ("", "."):
                lp.parent.mkdir(parents=True, exist_ok=True)
            entry = dict(result)
            entry["ts"] = ts
            with lp.open("a", encoding="utf-8") as fh:
                fh.write(canonical(entry) + "\n")
        except OSError as e:
            # P1-2: falha de escrita do registro => infra (exit 3), nunca traceback.
            # Fail-closed: a avaliação não é publicada como resultado de gate.
            err = {
                "decision": "error",
                "error": f"falha ao gravar registro --log: {e}",
                "exit_code": 3,
                "reason_code": "log_write_failed",
                "tool": "fsm-gate-motor",
            }
            print(json.dumps(err, ensure_ascii=False, sort_keys=True))
            print(f"ERROR fsm-gate-motor log_write_failed: {e}", file=sys.stderr)
            return 3
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    if exit_code == 0:
        print(f"OK fsm-gate-motor {status}")
    elif exit_code == 2:
        print(f"BLOCKED fsm-gate-motor {status}")
    else:
        # P1-2: linha humana do erro em stderr (JSON já saiu em stdout).
        print(f"ERROR fsm-gate-motor {status}", file=sys.stderr)
    return exit_code


def emit_error(reason_code: str, message: str, status: str, log_path: str | None, ts: str, **extra: Any) -> int:
    """Erro esperado => UMA linha JSON em stdout + exit 3, nunca traceback (P1-2)."""
    result: dict[str, Any] = {
        "decision": "error",
        "error": message,
        "exit_code": 3,
        "reason_code": reason_code,
        "tool": "fsm-gate-motor",
    }
    result.update(extra)
    return emit(result, status, log_path, ts)


def matrix_issues(matrix: Any) -> list[str]:
    """Validação estrutural da matriz na carga (P1-2): campos, tipos, exit_on_block e duplicatas.

    Escolha documentada (P1-2): o motor casa transição **apenas por `event`**;
    portanto um `event` duplicado (mesmo evento a partir de estados distintos)
    seria resolvido silenciosamente por ordem de leitura ⇒ o contrato duplicado é
    rejeitado como **malformado (exit 3)** na carga, em `gate` e em `map`.
    """
    if not isinstance(matrix, dict):
        return ["matriz transition-gate não é objeto JSON"]
    transitions = matrix.get("transitions")
    if not isinstance(transitions, list):
        return ["matriz transition-gate sem lista 'transitions'"]
    issues: list[str] = []
    seen: set[str] = set()
    for i, t in enumerate(transitions):
        if not isinstance(t, dict):
            issues.append(f"transitions[{i}] não é objeto JSON")
            continue
        ev = t.get("event")
        if not isinstance(ev, str) or not ev.strip():
            issues.append(f"transitions[{i}] sem campo 'event' (string não vazia)")
            ev_label = f"#{i}"
        else:
            ev_label = repr(ev)
            if ev in seen:
                issues.append(
                    f"transição duplicada para o evento {ev} (o motor casa por 'event'; "
                    "contrato duplicado é malformado, não resolvido por ordem)"
                )
            seen.add(ev)
        for field in ("from", "to", "precondition_observable"):
            v = t.get(field)
            if not isinstance(v, str) or not v.strip():
                issues.append(f"transição {ev_label} sem campo {field!r} válido (string não vazia)")
        eob = t.get("exit_on_block")
        if isinstance(eob, bool) or not isinstance(eob, int) or eob != 2:
            issues.append(f"transição {ev_label} com exit_on_block inválido: {eob!r} (M4 exige 2)")
    return issues


# --------------------------------------------------------------------------- #
# Modo gate — S15/M2/V2-R4
# --------------------------------------------------------------------------- #

def mode_gate(args: argparse.Namespace) -> int:
    try:
        payload = load_json(Path(args.input)) if args.input != "-" else json.loads(sys.stdin.read())
    except Exception as e:  # noqa: BLE001
        return emit_error(
            "entrada_malformada", f"falha ao ler envelope: {e}",
            "gate entrada_malformada", args.log, now_ts(args.now),
        )
    if not isinstance(payload, dict):
        return emit_error(
            "entrada_malformada", "envelope deve ser objeto JSON",
            "gate entrada_malformada", args.log, now_ts(args.now),
        )
    event = payload.get("event")
    state = payload.get("state")
    if not isinstance(event, str) or not event.strip():
        return emit_error(
            "entrada_malformada", "envelope sem campo 'event' (string não vazia)",
            "gate entrada_malformada", args.log, now_ts(args.now),
        )
    if not isinstance(state, str) or not state.strip():
        return emit_error(
            "entrada_malformada", "envelope sem campo 'state' (string não vazia)",
            "gate entrada_malformada", args.log, now_ts(args.now),
        )

    try:
        matrix = load_json(Path(args.matrix))
    except Exception as e:  # noqa: BLE001
        return emit_error(
            "matriz_malformada", f"falha ao ler matriz transition-gate: {e}",
            "gate matriz_malformada", args.log, now_ts(args.now),
        )
    issues = matrix_issues(matrix)
    if issues:
        return emit_error(
            "matriz_malformada", f"{len(issues)} problema(s) estrutural(is) na matriz transition-gate",
            "gate matriz_malformada", args.log, now_ts(args.now), issues=issues,
        )
    transitions = matrix["transitions"]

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
        return emit_error(
            "precondition_malformada", f"pré-condição malformada ({event}): {e}",
            "gate precondition_malformada", args.log, now_ts(args.now),
        )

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

class DelegateFailed(Exception):
    """Falha ao delegar ao validador F1 (script ausente, timeout, crash)
    ⇒ exit 3, JSON sem traceback, nunca allow (P1-2)."""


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
        raise DelegateFailed(f"falha ao delegar {guard} para {GUARDS_SCRIPT}: {e}") from e
    res: dict[str, Any] = {}
    for line in reversed(r.stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                res = json.loads(line)
            except Exception:  # noqa: BLE001
                res = {}
            break
    if not isinstance(res, dict) or not ({"decision", "error", "ok"} & set(res)):
        # Sem contrato reconhecível do validador (script ausente/crash/saída vazia)
        # => falha da delegação, nunca allow nem guard_block fingido.
        raise DelegateFailed(
            f"saída inválida do validador delegado para {guard} (exit={r.returncode}): "
            f"{(r.stderr or r.stdout).strip()[:200]!r}"
        )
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


# --------------------------------------------------------------------------- #
# P0-1 — counter-store como fonte autoritativa de G-H8
# --------------------------------------------------------------------------- #

def read_store_events(store_arg: str | None) -> list[dict[str, Any]]:
    """Lê o counter-store pelo caminho explícito da invocação (`--store`).

    O caminho NUNCA vem do payload avaliado (anti-autoatestação). Sem caminho,
    inexistente ou ilegível ⇒ `StoreUnavailable` (fail-closed exit 2); JSONL não
    legível ⇒ `StoreMalformed` (exit 3).
    """
    if not store_arg:
        raise StoreUnavailable("--store não informado (caminho do store não é campo do payload)")
    try:
        text = Path(store_arg).read_text(encoding="utf-8")
    except FileNotFoundError as e:
        raise StoreUnavailable(f"counter-store indisponível: {e}") from e
    except OSError as e:
        # P1-2: existe mas ilegível (PermissionError/IsADirectoryError/...) =>
        # infra malformada exit 3 (JSON sem traceback), não fail-closed exit 2.
        raise StoreUnreadable(f"counter-store ilegível: {e}") from e
    # P1-1: cauda sem newline final = linha parcial/corrompida — paridade com o
    # counter-store (`cauda corrompida: linha N`); nunca truncar/consertar.
    if text and not text.endswith("\n"):
        raise StoreMalformed(
            f"cauda corrompida: linha {text.count(chr(10)) + 1} sem newline final (store nunca é truncado)"
        )
    events: list[dict[str, Any]] = []
    for idx, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception as e:  # noqa: BLE001
            raise StoreMalformed(f"JSONL malformado na linha {idx}: {e}") from e
        if not isinstance(obj, dict):
            raise StoreMalformed(f"linha {idx} não é objeto JSON")
        events.append(obj)
    return events


def derive_g_h8(events: list[dict[str, Any]], episode_id: str) -> tuple[bool, int]:
    """Deriva `(episode_known, activation_count)` do estado gravado no store.

    Regra de contagem idêntica ao replay do counter-store: evento contado é
    `op=increment` com `outcome` success/failure e sem exit 3/outcome=error;
    `value_delta` deve ser inteiro não-bool >= 0 (senão malformado).
    `same_episode` deriva da presença do `episode_id` no store (episódio
    desconhecido => o chamador trata como fail-closed, não é aqui).
    """
    known = False
    count = 0
    for ev in events:
        ev_episode = ev.get("episode_id")
        if not isinstance(ev_episode, str) or not ev_episode.strip():
            raise StoreMalformed("evento sem episode_id válido (estado insuficiente para derivação)")
        if ev_episode != episode_id:
            continue
        known = True
        if ev.get("counter_name") != "skill_ativacao":
            continue
        if ev.get("exit_code") == 3 or ev.get("outcome") == "error":
            continue
        if ev.get("op") != "increment" or ev.get("outcome") not in ("success", "failure"):
            continue
        delta = ev.get("value_delta", 1)
        if isinstance(delta, bool) or not isinstance(delta, int) or delta < 0:
            raise StoreMalformed(f"value_delta inválido no counter-store: {delta!r}")
        count += delta
    return known, count


def _guard_blocked(
    guard: str,
    reason_code: str,
    exit_code: int,
    executed: bool,
    sot_ref: Any,
    **extra: Any,
) -> dict[str, Any]:
    """Resultado JSON fail-closed do modo guard (nunca traceback, nunca allow)."""
    out: dict[str, Any] = {
        "checkable": True,
        "decision": "blocked" if exit_code == 2 else "error",
        "executed": executed,
        "exit_code": exit_code,
        "guard": guard,
        "handling": "executable_gate",
        "reason_code": reason_code,
        "sot_ref": sot_ref,
    }
    out.update(extra)
    return out


def mode_guard(args: argparse.Namespace) -> int:
    try:
        payload = load_json(Path(args.input)) if args.input != "-" else json.loads(sys.stdin.read())
    except Exception as e:  # noqa: BLE001
        return emit_error(
            "entrada_malformada", f"falha ao ler entrada de guarda: {e}",
            "guard entrada_malformada", args.log, now_ts(args.now),
        )
    if not isinstance(payload, dict):
        return emit_error(
            "entrada_malformada", "entrada de guarda deve ser objeto JSON",
            "guard entrada_malformada", args.log, now_ts(args.now),
        )
    guard = payload.get("guard")
    if not isinstance(guard, str) or not guard.strip():
        return emit_error(
            "entrada_malformada", "entrada sem campo 'guard'",
            "guard entrada_malformada", args.log, now_ts(args.now),
        )

    try:
        fsm = load_json(Path(args.fsm))
    except Exception as e:  # noqa: BLE001
        return emit_error(
            "contrato_malformado", f"falha ao ler contrato fsm: {e}",
            "guard contrato_malformado", args.log, now_ts(args.now),
        )
    guards = fsm.get("guards") if isinstance(fsm, dict) else None
    if not isinstance(guards, dict):
        return emit_error(
            "contrato_malformado", "contrato fsm sem mapa 'guards'",
            "guard contrato_malformado", args.log, now_ts(args.now),
        )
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

    if guard in DOWNGRADED_GUARDS and checkable:
        # P0-2/P0-3: entrada decisiva autorreportada e sem fonte externa
        # conferível ⇒ protocol_only (não prometer enforcement fingido).
        # [LACUNA fonte externa ...] — ver inventário do runbook F4.
        spec = DOWNGRADED_GUARDS[guard]
        ignored = [f for f in spec["campos"] if f in payload]
        result = {
            "checkable": False,
            "contract_checkable": True,
            "decision": "protocol_only_not_executable",
            "executed": False,
            "exit_code": 2,
            "guard": guard,
            "handling": "protocol_only",
            "ignored_self_asserted_fields": ignored,
            "reason_code": "guard_no_trusted_source_protocol_only",
            "registro": (
                f"{guard}: entradas decisivas autorreportadas pelo chamador, sem fonte externa "
                f"conferível — rebaixada para protocol_only (checkable:false, executed:false) "
                f"[LACUNA {spec['lacuna']}]"
            ),
            "sot_ref": entry.get("sot"),
        }
        return emit(result, "guard protocol_only", args.log, now_ts(args.now))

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

    # ---- execução das guardas checkable:true (apenas G-H8; ver DOWNGRADED_GUARDS) ----
    decision = ""
    findings: list[Any] = []
    via = "motor_native"
    result_extra: dict[str, Any] = {}
    try:
        if guard == "G-H8":
            # P0-1: activation_count e same_episode derivam do counter-store; o
            # payload do chamador não é fonte de verdade (divergência => exit 2).
            episode_id = _require(payload, "episode_id", (str,))
            # skill NÃO é autoritativo: o store não grava skill (apenas identifica
            # o finding). [LACUNA skill não gravado no store]
            skill = _require(payload, "skill", (str,))
            payload_count: Any = payload.get("activation_count", ABSENT)
            if payload_count is not ABSENT:
                payload_count = _require(payload, "activation_count", (int,), min_int=0)
            payload_same: Any = payload.get("same_episode", ABSENT)
            if payload_same is not ABSENT:
                payload_same = _require(payload, "same_episode", (bool,))
            try:
                events = read_store_events(args.store)
                known, activation_count = derive_g_h8(events, episode_id)
            except StoreMalformed as e:
                return emit(
                    _guard_blocked(
                        guard, "store_malformed", 3, False, entry.get("sot"), detail=str(e)
                    ),
                    "guard store_malformed",
                    args.log,
                    now_ts(args.now),
                )
            except StoreUnavailable as e:
                return emit(
                    _guard_blocked(
                        guard, "store_unavailable", 2, False, entry.get("sot"), detail=str(e)
                    ),
                    "guard store_unavailable",
                    args.log,
                    now_ts(args.now),
                )
            if not known:
                return emit(
                    _guard_blocked(
                        guard,
                        "episode_unknown",
                        2,
                        False,
                        entry.get("sot"),
                        detail=f"episode_id {episode_id!r} não consta no counter-store",
                        episode_id=episode_id,
                    ),
                    "guard episode_unknown",
                    args.log,
                    now_ts(args.now),
                )
            same_episode = True  # derivado: o episódio está gravado no store
            if payload_count is not ABSENT and payload_count != activation_count:
                return emit(
                    _guard_blocked(
                        guard,
                        "store_divergence",
                        2,
                        True,
                        entry.get("sot"),
                        detail="activation_count do payload diverge do counter-store (store é fonte)",
                        payload_activation_count=payload_count,
                        store_activation_count=activation_count,
                    ),
                    "guard store_divergence",
                    args.log,
                    now_ts(args.now),
                )
            if payload_same is not ABSENT and payload_same != same_episode:
                return emit(
                    _guard_blocked(
                        guard,
                        "store_divergence",
                        2,
                        True,
                        entry.get("sot"),
                        detail="same_episode do payload diverge do estado derivado do counter-store",
                        payload_same_episode=payload_same,
                        store_same_episode=same_episode,
                    ),
                    "guard store_divergence",
                    args.log,
                    now_ts(args.now),
                )
            delegated = {
                "guard": "D4",
                "counter": "skill_ativacao",
                "current": activation_count,
                "same_episode": same_episode,
            }
            exit_code, res = _delegate(guard, delegated)
            decision = str(res.get("decision", ""))
            findings = res.get("findings", []) if isinstance(res.get("findings"), list) else []
            via = "validate-fsm-guards.py"
            result_extra = {
                "activation_count": activation_count,
                "episode_id": episode_id,
                "same_episode": same_episode,
                "skill": skill,
                "skill_fonte": "payload_nao_autoritativo",
                "store": str(args.store),
            }
        else:  # pragma: no cover - contrato fsm pode crescer; tratar como não implementado
            return emit_error(
                "guard_sem_avaliador",
                f"guarda checkable {guard!r} sem avaliador no motor F4",
                "guard guard_sem_avaliador",
                args.log,
                now_ts(args.now),
                executed=False,
                guard=guard,
            )
    except DelegateFailed as e:
        # P1-2: falha/timeout da delegação => exit 3 JSON, nunca allow, nunca traceback.
        return emit(
            _guard_blocked(guard, "delegate_failed", 3, False, entry.get("sot"), detail=str(e)),
            "guard delegate_failed",
            args.log,
            now_ts(args.now),
        )
    except StoreUnreadable as e:
        return emit(
            _guard_blocked(guard, "store_unreadable", 3, False, entry.get("sot"), detail=str(e)),
            "guard store_unreadable",
            args.log,
            now_ts(args.now),
        )
    except ValueError as e:
        return emit_error(
            "entrada_malformada",
            f"entrada de guarda malformada ({guard}): {e}",
            "guard entrada_malformada",
            args.log,
            now_ts(args.now),
            executed=False,
            guard=guard,
        )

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
        return emit_error(
            "matriz_malformada", f"falha ao ler matriz transition-gate: {e}",
            "map matriz_malformada", args.log, now_ts(args.now),
        )
    issues = matrix_issues(matrix)
    if issues:
        return emit_error(
            "matriz_malformada", f"{len(issues)} problema(s) estrutural(is) na matriz transition-gate",
            "map matriz_malformada", args.log, now_ts(args.now), issues=issues,
        )
    rows = []
    for t in matrix["transitions"]:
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
    ap.add_argument(
        "--store",
        help="Caminho do counter-store JSONL (fonte autoritativa de G-H8); nunca campo do payload",
    )
    ap.add_argument("--log", help="Registro JSONL append-only da avaliação")
    ap.add_argument("--now", help="Timestamp fixo para o registro (determinismo/testes)")
    args = ap.parse_args(argv)

    if args.mode in ("gate", "guard") and not args.input:
        return emit_error(
            "entrada_malformada", "modo gate/guard exige --input",
            f"{args.mode} entrada_malformada", args.log, now_ts(args.now),
        )
    if args.mode == "gate":
        return mode_gate(args)
    if args.mode == "guard":
        return mode_guard(args)
    return mode_map(args)


if __name__ == "__main__":
    raise SystemExit(main())
