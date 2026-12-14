#!/usr/bin/env python3
"""Counter Store F4 — S14/V2-R6: append-only JSONL, replay com hash, exaustão.

Consome `contracts/counter-store-v1.json` como fonte (schema de evento,
serialização canônica e `declared_actions`).

Modos:
  record     — valida o evento e acrescenta UMA linha canônica ao store
               (chaves lexicográficas, separators [",",":"], utf-8).
  replay     — reconstrói o estado a partir do store e calcula o hash de estado
               SHA-256; `--expected-hash` compara (ferramenta F1
               `validate-counter-store-v1.py --store ... --expected-hash ...`
               prove a identidade do replay).
  exhaustion — cruza a contagem por chave com `declared_actions`; exaustão
               => imprime a ação declarada e exit 2 (bloqueio acionável).

Semântica (S14): incremento só em evento contado; `exit 3`/erro interno NÃO
conta como sucesso e NÃO reseta o contador; replay determinístico reproduz o
mesmo state hash com os mesmos inputs.

Durabilidade/concorrência (P1-1): `record` serializa ler–verificar–anexar com
lock exclusivo `<store>.lock` (irmão do store, artefato de runtime, fora do
repo); lock não obtido => exit 3 e **nada é gravado**. `fsync` após cada append
(+ fsync do diretório na criação do arquivo). Cauda corrompida/linha parcial é
malformada (exit 3 indicando a linha) e **nunca** é truncada/consertada:
recuperação é decisão do operador.

Erros esperados (P1-2): JSON malformado, contrato inválido, store
ilegível/corrompido, falha de escrita (mkdir/append/fsync) e lock indisponível
=> UMA linha JSON em stdout com exit 3 (malformado/infra) ou 2 (bloqueio) —
nunca traceback com exit 1.

Exit codes (M4): 0 = pass; 2 = blocked/violação; 3 = malformado/erro.

Uso:
  python3 scripts/counter-store-f4.py record --store s.jsonl --input evento.json
  python3 scripts/counter-store-f4.py replay --store s.jsonl [--now X]
      [--expected-hash SHA] [--print-state]
  python3 scripts/counter-store-f4.py exhaustion --store s.jsonl
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONTRACT = ROOT / "contracts" / "counter-store-v1.json"


class StoreLockUnavailable(Exception):
    """Lock irmão do store não obtido (em uso) ou não criável ⇒ exit 3, nada gravado."""


class StoreUnreadable(Exception):
    """Store existente mas ilegível (PermissionError etc.) ⇒ exit 3 (infra)."""


def emit_error(reason_code: str, message: str, exit_code: int = 3, **extra: Any) -> int:
    """Erro/bloqueio esperado => UMA linha JSON em stdout + linha humana em stderr.

    P1-2: nenhum caso esperado vaza traceback com exit 1 — sempre `3`
    (malformado/infra) ou `2` (bloqueio/violação), conforme M4.
    """
    out: dict[str, Any] = {
        "decision": "error" if exit_code == 3 else "blocked",
        "error": message,
        "exit_code": exit_code,
        "reason_code": reason_code,
        "tool": "counter-store-f4",
    }
    out.update(extra)
    print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    label = "ERROR" if exit_code == 3 else "VIOLATION"
    print(f"{label} counter-store-f4 {reason_code}: {message}", file=sys.stderr)
    return exit_code


@contextmanager
def store_lock(store: Path):
    """Lock exclusivo irmão do store (`<store>.lock`) serializando ler–verificar–anexar.

    - lock em uso por outra gravação (ou não criável) ⇒ `StoreLockUnavailable`
      (exit 3, **nada é gravado** — recuperação/retry é decisão do chamador);
    - o `.lock` é artefato de **runtime**, criado ao lado do store (fora do repo,
      não entra em commit);
    - `flock` é liberado pelo SO quando o processo termina: sem lock obsoleto.
    """
    lock_path = store.parent / (store.name + ".lock")
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)
    except OSError as e:
        # sem lock não há gravação segura; se o próprio store é ilegível, reporta isso
        if store.exists():
            try:
                store.read_text(encoding="utf-8")
            except OSError as read_err:
                raise StoreUnreadable(f"counter-store ilegível: {read_err}") from read_err
        raise StoreLockUnavailable(f"lock não pôde ser criado ({lock_path}): {e}") from e
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise StoreLockUnavailable(f"lock em uso por outra gravação ({lock_path}): {e}") from e
        try:
            yield lock_path
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
    finally:
        os.close(fd)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical(obj: Any) -> str:
    """Serialização canônica do contrato: chaves lexicográficas, [",",":"], utf-8."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def read_events(store: Path) -> list[dict[str, Any]]:
    """Lê o JSONL do store.

    - `OSError` (PermissionError, IsADirectoryError...) **propaga**: o tratador
      converte em JSON + exit 3 (P1-2), nunca traceback;
    - cauda corrompida/linha parcial (arquivo sem newline final) é malformada:
      **nunca** é truncada/consertada aqui — recuperação é decisão do operador.
    """
    text = store.read_text(encoding="utf-8")
    if text and not text.endswith("\n"):
        n_lines = len(text.splitlines())
        raise ValueError(
            f"cauda corrompida: linha {n_lines} sem quebra final (linha parcial — "
            "nada foi truncado; recuperação é decisão do operador)"
        )
    events: list[dict[str, Any]] = []
    for idx, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception as e:  # noqa: BLE001
            raise ValueError(f"JSONL malformado na linha {idx}: {e}") from e
        if not isinstance(obj, dict):
            raise ValueError(f"linha {idx} não é objeto JSON")
        events.append(obj)
    return events


def state_key(obj: dict[str, Any]) -> str:
    """Chave de estado do replay (idêntica ao validador F1 — hash compatível)."""
    return "|".join(
        [
            str(obj.get("episode_id", "")),
            str(obj.get("scope_key", "")),
            str(obj.get("counter_name", "")),
            str(obj.get("dispatch_id", "")),
        ]
    )


def counted_delta(obj: dict[str, Any]) -> int:
    """Delta aplicado ao count (eventos contados). Assume evento já validado.

    Regra S14: exit 3/outcome=error não conta; op=observe não conta; increment
    conta `value_delta` (default 1 quando ausente). Bool/não-inteiro é erro —
    nunca tratado como 0/1 silenciosamente.
    """
    if obj.get("exit_code") == 3 or obj.get("outcome") == "error":
        return 0
    if obj.get("op") != "increment" or obj.get("outcome") not in ("success", "failure"):
        return 0
    delta = obj.get("value_delta", 1)
    if isinstance(delta, bool) or not isinstance(delta, int):
        raise ValueError(f"value_delta inválido (bool/não-inteiro): {delta!r}")
    return delta


def build_state(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Replay idêntico ao validador F1 validate-counter-store-v1.py (hash compatível)."""
    state: dict[str, dict[str, Any]] = {}
    for obj in events:
        key = state_key(obj)
        rec = state.setdefault(
            key,
            {
                "episode_id": obj.get("episode_id"),
                "scope_key": obj.get("scope_key"),
                "counter_name": obj.get("counter_name"),
                "dispatch_id": obj.get("dispatch_id", ""),
                "count": 0,
                "errors": 0,
                "last_event_id": None,
            },
        )
        if obj.get("exit_code") == 3 or obj.get("outcome") == "error":
            rec["errors"] += 1  # sem incremento e sem reset (S14)
        else:
            rec["count"] += counted_delta(obj)
        rec["last_event_id"] = obj.get("event_id")
    return [state[k] for k in sorted(state.keys())]


def schema_issues(payload: dict[str, Any], contract: dict[str, Any]) -> list[str]:
    """Regras do `event_schema` (required/unknown/field_rules). Bool não é inteiro."""
    schema = contract.get("event_schema", {})
    required = schema.get("required_fields", [])
    optional = schema.get("optional_fields", [])
    rules = schema.get("field_rules", {})
    allowed = set(required) | set(optional)
    issues: list[str] = []
    for f in required:
        if f not in payload or payload[f] in (None, ""):
            issues.append(f"campo obrigatório ausente: {f}")
    unknown = sorted(set(payload.keys()) - allowed)
    if unknown:
        issues.append(f"campos desconhecidos: {unknown}")
    for f, rule in rules.items():
        if f not in payload:
            continue
        v = payload[f]
        if "const" in rule and v != rule["const"]:
            issues.append(f"{f} != {rule['const']!r}")
        if "enum" in rule and v not in rule["enum"]:
            issues.append(f"{f} fora do enum {rule['enum']}")
        t = rule.get("type")
        if t == "string" and not isinstance(v, str):
            issues.append(f"{f} deve ser string")
        if t == "integer" and (not isinstance(v, int) or isinstance(v, bool)):
            issues.append(f"{f} deve ser inteiro (bool rejeitado)")
        if isinstance(v, str) and "minLength" in rule and len(v) < rule["minLength"]:
            issues.append(f"{f} menor que minLength")
    return issues


def semantic_issues(payload: dict[str, Any]) -> list[str]:
    """Regras semânticas S14 (violação => exit 2, nada é gravado)."""
    exit_code = payload.get("exit_code")
    outcome = payload.get("outcome")
    op = payload.get("op")
    delta = payload.get("value_delta", 1 if op == "increment" else 0)
    issues: list[str] = []
    if exit_code == 3:
        if outcome != "error":
            issues.append("exit 3 exige outcome=error (S14: nunca conta como sucesso)")
        if op == "increment" and delta != 0:
            issues.append("exit 3 não pode incrementar (S14)")
    if outcome == "error" and delta not in (0, None):
        issues.append("outcome=error não pode incrementar (S14)")
    if op == "observe" and delta not in (0, None):
        issues.append("op=observe não pode incrementar (S14)")
    return issues


def dedupe_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Idempotência por event_id: 1ª ocorrência vence.

    Duplicata idêntica é ignorada (nunca conta duas vezes); mesmo event_id com
    conteúdo divergente ⇒ conflito (ValueError => exit 3).
    """
    seen: dict[str, str] = {}
    out: list[dict[str, Any]] = []
    for obj in events:
        eid = obj.get("event_id")
        if not isinstance(eid, str) or not eid.strip():
            raise ValueError("evento sem event_id válido (idempotência indefinida)")
        line = canonical(obj)
        if eid in seen:
            if seen[eid] != line:
                raise ValueError(f"conflito de idempotência: event_id={eid!r} com conteúdo diferente")
            continue
        seen[eid] = line
        out.append(obj)
    return out


def validate_events(
    events: list[dict[str, Any]], contract: dict[str, Any]
) -> tuple[list[str], list[str], list[dict[str, Any]]]:
    """Valida eventos contra o contrato (P0-4).

    Retorna `(malformed, violations, clean)`:
      - `malformed` (schema, idempotência, counter não declarado, max ausente/
        inválido) => exit 3 — dado malformado;
      - `violations` (semântica S14) => exit 2;
      - `clean` = eventos deduplicados por event_id.
    """
    declared = contract.get("declared_actions", {})
    malformed: list[str] = []
    violations: list[str] = []
    if not isinstance(declared, dict):
        return (["contrato sem 'declared_actions'"], [], events)
    for idx, obj in enumerate(events, 1):
        for issue in schema_issues(obj, contract):
            malformed.append(f"line_{idx}:{issue}")
        if "value_delta" in obj:
            dv = obj["value_delta"]
            if isinstance(dv, bool) or not isinstance(dv, int) or dv < 0:
                malformed.append(f"line_{idx}:value_delta inválido (bool/não-inteiro/negativo): {dv!r}")
        for issue in semantic_issues(obj):
            violations.append(f"line_{idx}:{issue}")
        counter = str(obj.get("counter_name", ""))
        decl = declared.get(counter)
        if not isinstance(decl, dict):
            malformed.append(f"line_{idx}:counter não declarado: {counter!r}")
            continue
        try:
            if max_of(decl) is None:
                malformed.append(f"line_{idx}:counter {counter!r} sem max declarado")
        except ValueError as e:
            malformed.append(f"line_{idx}:{e}")
    try:
        clean = dedupe_events(events)
    except ValueError as e:
        malformed.append(str(e))
        clean = events
    return (malformed, violations, clean)


def state_hash(state: list[dict[str, Any]], now: str | None) -> str:
    replay_obj = {"schema_version": "counter-store.v1", "now": now, "state": state}
    return sha256_text(canonical(replay_obj))


def max_of(decl: dict[str, Any]) -> int | None:
    """Máximo declarado do counter.

    Ausente => None (sem teto declarável); valor bool/não-inteiro/negativo =>
    ValueError (nunca coerção silenciosa — chamador trata como exit 3).
    Corrige o bug do `0 or ...`: `max_total=0` não pode ser ignorado.
    """
    for key in ("max_total", "max_per_episode", "max", "max_before_psio", "max_cycles"):
        raw = decl.get(key)
        if raw is None:
            continue
        if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
            raise ValueError(f"max inválido em {key!r}: {raw!r} (deve ser inteiro >= 0)")
        return raw
    return None


# --------------------------------------------------------------------------- #
# record
# --------------------------------------------------------------------------- #

def mode_record(args: argparse.Namespace) -> int:
    try:
        contract = load_json(Path(args.contract))
    except Exception as e:  # noqa: BLE001
        return emit_error("contrato_malformado", f"falha ao ler contrato counter-store: {e}")
    if not isinstance(contract, dict):
        return emit_error("contrato_malformado", "contrato counter-store não é objeto JSON")
    try:
        payload = load_json(Path(args.input)) if args.input != "-" else json.loads(sys.stdin.read())
    except Exception as e:  # noqa: BLE001
        return emit_error("entrada_malformada", f"falha ao ler evento: {e}")
    if not isinstance(payload, dict):
        return emit_error("entrada_malformada", "evento deve ser objeto JSON")

    try:
        schema = contract.get("event_schema", {})
        required = list(schema.get("required_fields", []))
        optional = list(schema.get("optional_fields", []))
        rules = dict(schema.get("field_rules", {}))
        allowed = set(required) | set(optional)
    except (AttributeError, TypeError, ValueError) as e:
        return emit_error("contrato_malformado", f"contrato counter-store estruturalmente inválido: {e}")

    for f in required:
        if f not in payload or payload[f] in (None, ""):
            return emit_error("evento_malformado", f"campo obrigatório ausente: {f}")
    unknown = sorted(set(payload.keys()) - allowed)
    if unknown:
        return emit_error("evento_malformado", f"campos desconhecidos: {unknown}")
    for f, rule in rules.items():
        if f not in payload:
            continue
        v = payload[f]
        if "const" in rule and v != rule["const"]:
            return emit_error("evento_malformado", f"{f} != {rule['const']!r}")
        if "enum" in rule and v not in rule["enum"]:
            return emit_error("evento_malformado", f"{f} fora do enum {rule['enum']}")
        t = rule.get("type")
        if t == "string" and not isinstance(v, str):
            return emit_error("evento_malformado", f"{f} deve ser string")
        if t == "integer" and (not isinstance(v, int) or isinstance(v, bool)):
            return emit_error("evento_malformado", f"{f} deve ser inteiro")
        if isinstance(v, str) and "minLength" in rule and len(v) < rule["minLength"]:
            return emit_error("evento_malformado", f"{f} menor que minLength")

    # P0-6: value_delta bool/não-inteiro/negativo é malformado — rejeitado
    # ANTES do append (nunca gravado, nunca coerido para 0/1 silenciosamente).
    op = payload.get("op")
    delta = payload.get("value_delta", 1 if op == "increment" else 0)
    if delta is not None and (isinstance(delta, bool) or not isinstance(delta, int) or delta < 0):
        return emit_error("evento_malformado", f"value_delta inválido (bool/não-inteiro/negativo): {delta!r}")

    # regras semânticas S14 (violação => exit 2; nada é gravado)
    exit_code = payload.get("exit_code")
    outcome = payload.get("outcome")
    if exit_code == 3:
        if outcome != "error":
            return emit_error("violacao_s14", "exit 3 exige outcome=error (S14: nunca conta como sucesso)", exit_code=2)
        if op == "increment" and delta != 0:
            return emit_error("violacao_s14", "exit 3 não pode incrementar (S14)", exit_code=2)
    if outcome == "error" and delta not in (0, None):
        return emit_error("violacao_s14", "outcome=error não pode incrementar (S14)", exit_code=2)
    if op == "observe" and delta not in (0, None):
        return emit_error("violacao_s14", "op=observe não pode incrementar (S14)", exit_code=2)

    line = canonical(payload)
    store = Path(args.store)
    if store.parent and str(store.parent) not in ("", "."):
        try:
            store.parent.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            return emit_error("falha_escrita", f"não foi possível criar o diretório do store ({store.parent}): {e}")

    try:
        # ---- P1-1: ler–verificar–anexar serializados pelo lock exclusivo ----
        with store_lock(store):
            # estado atual do store (para idempotência e teto); malformado => exit 3
            existing: list[dict[str, Any]] = []
            if store.exists():
                try:
                    existing = read_events(store)
                except FileNotFoundError as e:
                    return emit_error("store_inexistente", f"store desapareceu entre exists e leitura: {e}")
                except OSError as e:
                    return emit_error("store_ilegivel", f"counter-store ilegível: {e}")
                except ValueError as e:
                    return emit_error("store_corrompido", str(e))

            # ---- P0-5: idempotência por event_id (antes de qualquer append) ----
            event_id = payload.get("event_id")
            for obj in existing:
                if obj.get("event_id") != event_id:
                    continue
                if canonical(obj) == line:
                    print(
                        json.dumps(
                            {
                                "appended": False,
                                "counter_name": payload.get("counter_name"),
                                "duplicate": True,
                                "episode_id": payload.get("episode_id"),
                                "exit_code": 0,
                                "op": op,
                                "outcome": outcome,
                                "store": str(store),
                            },
                            ensure_ascii=False,
                            sort_keys=True,
                        )
                    )
                    print("OK counter-store-f4 record duplicate")
                    return 0
                return emit_error(
                    "conflito_idempotencia",
                    f"event_id={event_id!r} já gravado com conteúdo diferente (nada anexado)",
                )

            # ---- P0-6: counter declarado + max válidos ANTES do append ----
            declared = contract.get("declared_actions", {})
            counter = str(payload.get("counter_name"))
            decl = declared.get(counter) if isinstance(declared, dict) else None
            if not isinstance(decl, dict):
                return emit_error("counter_nao_declarado", f"counter não declarado no contrato: {counter!r}")
            try:
                maxv = max_of(decl)
            except ValueError as e:
                return emit_error("contrato_malformado", str(e))
            if maxv is None:
                return emit_error("teto_indefinido", f"counter {counter!r} sem max declarado (teto indefinido)")

            # ---- P0-6: teto validado ANTES do append (exceder => exit 2, nada gravado) ----
            if op == "increment" and outcome in ("success", "failure") and exit_code != 3:
                try:
                    state = build_state(existing)
                except ValueError as e:
                    return emit_error("store_corrompido", str(e))
                key = state_key(payload)
                current = 0
                for rec in state:
                    if state_key(rec) == key:
                        current = int(rec.get("count", 0))
                        break
                if current + int(delta) > maxv:
                    return emit_error(
                        "teto_excedido",
                        f"teto excedido — counter={counter} count={current} + delta={delta} > max={maxv} (nada gravado)",
                        exit_code=2,
                    )

            # ---- P1-1: append + fsync (arquivo) + fsync (diretório na criação) ----
            created = not store.exists()
            try:
                with store.open("a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
                    fh.flush()
                    os.fsync(fh.fileno())
            except OSError as e:
                return emit_error("falha_escrita", f"falha ao anexar/fsync no counter-store: {e}")
            if created:
                dir_fd = -1
                try:
                    parent = str(store.parent) if str(store.parent) not in ("", ".") else "."
                    dir_fd = os.open(parent, os.O_RDONLY)
                    os.fsync(dir_fd)
                except OSError as e:
                    return emit_error("falha_escrita", f"fsync do diretório do store falhou: {e}")
                finally:
                    if dir_fd >= 0:
                        os.close(dir_fd)
    except StoreLockUnavailable as e:
        return emit_error("lock_indisponivel", str(e))
    except StoreUnreadable as e:
        return emit_error("store_ilegivel", str(e))

    print(
        json.dumps(
            {
                "appended": True,
                "counter_name": payload.get("counter_name"),
                "duplicate": False,
                "episode_id": payload.get("episode_id"),
                "exit_code": 0,
                "op": op,
                "outcome": outcome,
                "store": str(store),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    print("OK counter-store-f4 record")
    return 0


# --------------------------------------------------------------------------- #
# replay
# --------------------------------------------------------------------------- #

def mode_replay(args: argparse.Namespace) -> int:
    try:
        contract = load_json(Path(args.contract))
    except Exception as e:  # noqa: BLE001
        return emit_error("contrato_malformado", f"falha ao ler contrato counter-store: {e}")
    if not isinstance(contract, dict):
        return emit_error("contrato_malformado", "contrato counter-store não é objeto JSON")
    if not isinstance(contract.get("declared_actions"), dict):
        return emit_error("contrato_malformado", "contrato sem 'declared_actions'")
    try:
        events = read_events(Path(args.store))
    except FileNotFoundError as e:
        return emit_error("store_inexistente", f"store inexistente: {e}")
    except OSError as e:
        return emit_error("store_ilegivel", f"falha ao ler store: {e}")
    except ValueError as e:
        # JSONL malformado / cauda corrompida (linha parcial indicada na mensagem)
        return emit_error("store_corrompido", str(e))

    # P0-4: eventos validados contra o contrato ANTES do replay.
    # malformed (schema/idempotência/counter/max) => exit 3; violações S14 => exit 2.
    malformed, violations, clean = validate_events(events, contract)
    if malformed:
        return emit_error(
            "evento_malformado",
            f"{len(malformed)} evento(s) malformado(s) no store",
            issues=malformed,
        )
    if violations:
        return emit_error(
            "violacao_s14",
            f"{len(violations)} violação(ões) S14 no store",
            exit_code=2,
            issues=violations,
        )

    try:
        state = build_state(clean)
    except ValueError as e:
        return emit_error("store_corrompido", str(e))
    h = state_hash(state, args.now)
    if args.print_state:
        print(canonical({"schema_version": "counter-store.v1", "now": args.now, "state": state}))
    print(f"REPLAY_HASH {h}")
    if args.expected_hash and args.expected_hash != h:
        return emit_error(
            "hash_mismatch",
            f"hash_mismatch:expected={args.expected_hash}:actual={h}",
            exit_code=2,
            expected=args.expected_hash,
            actual=h,
        )
    print(f"OK counter-store-f4 replay events={len(clean)} keys={len(state)}")
    return 0


# --------------------------------------------------------------------------- #
# exhaustion
# --------------------------------------------------------------------------- #

def mode_exhaustion(args: argparse.Namespace) -> int:
    try:
        contract = load_json(Path(args.contract))
    except Exception as e:  # noqa: BLE001
        return emit_error("contrato_malformado", f"falha ao ler contrato counter-store: {e}")
    if not isinstance(contract, dict):
        return emit_error("contrato_malformado", "contrato counter-store não é objeto JSON")
    try:
        events = read_events(Path(args.store))
    except FileNotFoundError as e:
        return emit_error("store_inexistente", f"store inexistente: {e}")
    except OSError as e:
        return emit_error("store_ilegivel", f"falha ao ler store: {e}")
    except ValueError as e:
        # JSONL malformado / cauda corrompida (linha parcial indicada na mensagem)
        return emit_error("store_corrompido", str(e))

    declared = contract.get("declared_actions", {})
    if not isinstance(declared, dict):
        return emit_error("contrato_malformado", "contrato sem 'declared_actions'")

    # P0-4: validação fail-closed contra o contrato (counter/max/delta) antes
    # de avaliar exaustão; counter desconhecido nunca é fail-open.
    malformed, violations, clean = validate_events(events, contract)
    if malformed:
        return emit_error(
            "evento_malformado",
            f"{len(malformed)} evento(s) malformado(s) no store",
            issues=malformed,
        )
    if violations:
        return emit_error(
            "violacao_s14",
            f"{len(violations)} violação(ões) S14 no store",
            exit_code=2,
            issues=violations,
        )

    try:
        state = build_state(clean)
    except ValueError as e:
        return emit_error("store_corrompido", str(e))
    exhausted: list[dict[str, Any]] = []
    for rec in state:
        name = rec.get("counter_name")
        decl = declared.get(str(name))
        if not isinstance(decl, dict):
            # defesa em profundidade (validate_events já cobriu): nunca fail-open
            return emit_error("counter_nao_declarado", f"counter não declarado no contrato: {name!r}")
        try:
            maxv = max_of(decl)
        except ValueError as e:
            return emit_error("contrato_malformado", str(e))
        if maxv is None:
            return emit_error("teto_indefinido", f"counter {name!r} sem max declarado (exaustão indefinida)")
        if int(rec.get("count", 0)) >= maxv:
            exhausted.append(
                {
                    "action": decl.get("on_exhaustion"),
                    "counter": name,
                    "count": rec.get("count"),
                    "dispatch_id": rec.get("dispatch_id"),
                    "episode_id": rec.get("episode_id"),
                    "max": maxv,
                    "scope_key": rec.get("scope_key"),
                }
            )
    if exhausted:
        for e in exhausted:
            print(
                f"EXHAUSTED counter={e['counter']} episode={e['episode_id']} scope={e['scope_key']} "
                f"dispatch={e['dispatch_id']} count={e['count']} max={e['max']} action={e['action']}"
            )
        print(f"BLOCKED counter-store-f4 exhausted={len(exhausted)}")
        return emit_error(
            "exaustao_atingida",
            f"{len(exhausted)} counter(s) no teto declarado",
            exit_code=2,
            exhausted=exhausted,
        )
    print(f"OK counter-store-f4 exhaustion none events={len(events)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Counter Store F4 (S14): record/replay/exhaustion.")
    ap.add_argument("mode", choices=("record", "replay", "exhaustion"))
    ap.add_argument("--store", required=True, help="JSONL append-only")
    ap.add_argument("--input", help="Evento JSON ('-' para stdin); obrigatório em record")
    ap.add_argument("--contract", default=str(DEFAULT_CONTRACT))
    ap.add_argument("--now", help="Timestamp fixo para replay determinístico")
    ap.add_argument("--expected-hash", help="Hash SHA-256 esperado do estado replayado")
    ap.add_argument("--print-state", action="store_true", help="Imprime o estado replayado (canônico)")
    args = ap.parse_args(argv)

    if args.mode == "record" and not args.input:
        return emit_error("entrada_malformada", "modo record exige --input")
    if args.mode == "record":
        return mode_record(args)
    if args.mode == "replay":
        return mode_replay(args)
    return mode_exhaustion(args)


if __name__ == "__main__":
    raise SystemExit(main())
