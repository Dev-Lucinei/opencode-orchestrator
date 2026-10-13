#!/usr/bin/env python3
"""Linter somente-leitura dos prompts de agente do repo A.

Verifica a consistencia dos prompts .md de nivel superior contra o contrato
compartilhado, o mapa do SDLC, a politica de precedencia e o ledger de
premissas. Nao escreve em disco: apenas le. Somente biblioteca padrao.

Saida: uma linha por achado no formato "Rxx arquivo:linha [SEVERIDADE]
mensagem". Codigo de saida: 0 se nenhum ERRO, 1 se qualquer ERRO. AVISO nao
altera o codigo de saida.

As regras estao documentadas em
/home/lucinei/Projetos/.agents/standards/lint-prompts.md.

Uso:
    python3 scripts/lint_prompts.py [--root DIR] [--verbose]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CONTRATO = Path("/home/lucinei/Projetos/.agents/standards/contrato-compartilhado.md")
MAPA_SDLC = Path("/home/lucinei/Projetos/.agents/standards/mapa-sdlc.md")
LEDGER = Path("/home/lucinei/.agents/docs/premissas.json")

ERRO = "ERRO"
AVISO = "AVISO"

# R07 rebaixada de ERRO para AVISO por decisao humana de 2026-10-12: os 13
# prompts contem 33 emojis no corpo e a remocao deles e trabalho da Camada 9.
# A deteccao nao muda: a R07 continua contando e reportando todo emoji, apenas
# a classificacao do achado deixa de bloquear o commit.
R07_SEVERIDADE = AVISO

# (regra, prefixo do ponteiro, caminho canonico da linha literal).
PONTOS: tuple[tuple[str, str, str], ...] = (
    ("R01", "Precedencia de diretrizes: ver ",
     "/home/lucinei/Projetos/.agents/policies/precedencia.md"),
    ("R02", "Contrato compartilhado: ver ",
     "/home/lucinei/Projetos/.agents/standards/contrato-compartilhado.md"),
    ("R03", "Mapa do SDLC: ver ",
     "/home/lucinei/Projetos/.agents/standards/mapa-sdlc.md"),
)

# Fatos do ledger cujo valor nao pode ser copiado para um corpo de prompt.
# Subconjunto restrito de proposito: o ledger tambem mede booleanos de test -e
# (valores "0" e "1") que, copiados como numero solto, acusariam toda linha
# que os contenha sem relacao com o fato medido.
FATOS_PROIBIDOS = ("P-SEAL-01", "P-COV-01", "P-COV-02", "P-HARN-01",
                   "P-PRECOMMIT-01", "P-MYPY-01")

# Intervalos Unicode de emoji. Acentos do portugues (U+00C0-U+017F e
# U+1E00-U+1EFF), tracos, setas U+2190/U+2192 e desenho de caixa ficam fora.
EMOJI: tuple[tuple[int, int], ...] = (
    (0x2139, 0x2139),   # information source
    (0x2194, 0x21AA),   # setas com apresentacao de emoji
    (0x2600, 0x27BF),   # simbolos diversos e dingbats
    (0x2B00, 0x2BFF),   # simbolos e setas suplementares
    (0xFE0F, 0xFE0F),   # seletor de variacao-16
    (0x1F000, 0x1FAFF),  # pictogramas, emoticons, transporte
)

# Marcadores textuais de atribuicao de responsabilidade, usados por R09 e R10.
MARCADORES_DONO = ("dono", "owner", "respons", "delegar o commit", "propriet")

# Padroes que indicam regressao da correcao 2.4 da Camada 11: escalonamento na
# segunda falha, em conflito com o limite de tres tentativas, e contagem de
# colunas de backlog que nao existe no contrato. R12 e ERRO e bloqueia o commit.
# R12 adicionada na Camada 11 para cobrir regressao de retry (2.4) e formato de
# backlog; fonte: contrato-compartilhado.md, secoes 2 e 4.
REGRESSAO_24: tuple[str, ...] = (
    "2a vez", "2ª vez", "segunda vez", "9 colunas", "nove colunas",
)

ARQUIVO_LINHA = re.compile(
    r"[\w][\w./-]*\.(?:md|py|json|toml|sh|ya?ml|txt|cfg|ini):\d+")
ID_CANONICO = re.compile(r"TASK-\d{3}")
ID_NAO_CANONICO = re.compile(
    r"(?<![\w-])(T-\d+|TASK-\d+\.\d+|TASK-\d{1,2}\b|TASK-\d{4,})(?![\w-])")
NUMERO_SOLTO = re.compile(r"(?<![\w./-])\d+(?:\.\d+)?(?![\w./])")


class Relatorio:
    """Acumula achados e deriva deles o codigo de saida."""

    def __init__(self) -> None:
        self.itens: list[tuple[str, str, int, str, str]] = []
        self.erros = 0
        self.avisos = 0

    def erro(self, regra: str, arquivo: str, linha: int, msg: str) -> None:
        self.itens.append((regra, arquivo, linha, ERRO, msg))
        self.erros += 1

    def aviso(self, regra: str, arquivo: str, linha: int, msg: str) -> None:
        self.itens.append((regra, arquivo, linha, AVISO, msg))
        self.avisos += 1

    def achado(self, severidade: str, regra: str, arquivo: str, linha: int,
               msg: str) -> None:
        """Registra um achado com a severidade escolhida pela regra.

        Usado apenas por R07, cuja severidade foi rebaixada por decisao
        humana. erro() e aviso() permanecem inalterados para as demais regras.
        """
        if severidade == ERRO:
            self.erro(regra, arquivo, linha, msg)
        else:
            self.aviso(regra, arquivo, linha, msg)

    def imprime(self) -> None:
        for regra, arquivo, linha, severidade, msg in sorted(
                self.itens, key=lambda it: (it[0], it[1], it[2])):
            print(f"{regra} {arquivo}:{linha} [{severidade}] {msg}")


def fecha_frontmatter(linhas: list[str]) -> int | None:
    """Indice da linha que fecha o frontmatter, ou None se nao fechar."""
    for indice, linha in enumerate(linhas[1:], start=2):
        if linha.strip() == "---":
            return indice
    return None


def tem_emoji(texto: str) -> str:
    """Devolve o primeiro emoji de texto, ou cadeia vazia."""
    for char in texto:
        if any(lo <= ord(char) <= hi for lo, hi in EMOJI):
            return char
    return ""


def valores_proibidos() -> dict[str, tuple[str, ...]]:
    """Extrai do ledger os valores que nao podem ser copiados para um corpo."""
    proibidos: dict[str, tuple[str, ...]] = {}
    try:
        dados = json.loads(LEDGER.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERRO   ledger ilegivel: {LEDGER}: {exc}", file=sys.stderr)
        return proibidos
    for fato in dados.get("fatos", []):
        fid = fato.get("id")
        if fid in FATOS_PROIBIDOS:
            bruto = str(fato.get("valor", "")).strip().strip('"')
            variantes = [bruto]
            if " (" in bruto:
                variantes.append(bruto.split(" (", 1)[0])
            proibidos[fid] = tuple(v for v in variantes if v)
    return proibidos


def linhas_do_ledger() -> set[str]:
    """Linhas literais do ledger, para a excecao declarada da R06."""
    try:
        return {l.strip() for l in LEDGER.read_text(encoding="utf-8").splitlines()}
    except OSError:
        return set()


def valor_proibido(linha: str, proibidos: dict[str, tuple[str, ...]]) -> str | None:
    """Devolve o ID do fato cujo valor medido aparece na linha, ou None."""
    numeros = NUMERO_SOLTO.findall(linha)
    for fid, variantes in sorted(proibidos.items()):
        for variante in variantes:
            try:
                alvo = float(variante)
            except ValueError:
                if variante in linha:
                    return fid
                continue
            if any(float(numero) == alvo for numero in numeros):
                return fid
    return None


def dono_da_linha(linha: str, nomes: set[str]) -> str | None:
    """Devolve o agente ao qual a linha atribui responsabilidade, ou None."""
    if not any(m in linha.lower() for m in MARCADORES_DONO):
        return None
    return next((nome for nome in sorted(nomes) if nome in linha), None)


def checa_ponteiros(nome: str, linhas: list[str], rel: Relatorio) -> None:
    """Aplica R01, R02, R03 e R04 no prompt nome."""
    for regra, prefixo, canonico in PONTOS:
        if not any(l.strip() == f"{prefixo}{canonico}." for l in linhas):
            rel.erro(regra, nome, 1, f"linha literal ausente: {prefixo}{canonico}.")
        for numero, linha in enumerate(linhas, start=1):
            if linha.startswith(prefixo):
                alvo = linha[len(prefixo):].strip().rstrip(".")
                if not Path(alvo).exists():
                    rel.erro("R04", nome, numero, f"ponteiro inexistente: {alvo}")


def corpo_do_prompt(nome: str, linhas: list[str], rel: Relatorio) -> list[tuple[int, str]]:
    """Aplica R05 e devolve o corpo numerado do prompt."""
    if not linhas or linhas[0].strip() != "---":
        rel.erro("R05", nome, 1, "frontmatter nao abre na linha 1 com ---")
        return list(enumerate(linhas, start=1))
    fecha = fecha_frontmatter(linhas)
    if fecha is None:
        rel.erro("R05", nome, len(linhas), "frontmatter nao fecha com ---")
        return list(enumerate(linhas, start=1))
    return list(enumerate(linhas[fecha:], start=fecha + 1))


def main() -> int:
    ap = argparse.ArgumentParser(description="Linter somente-leitura dos prompts.")
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                    help="diretorio com os prompts (padrao: raiz do repo)")
    ap.add_argument("--verbose", action="store_true", help="imprime o resumo")
    args = ap.parse_args()

    root: Path = args.root
    if not root.is_dir():
        print(f"ERRO   raiz inexistente: {root}", file=sys.stderr)
        return 1

    rel = Relatorio()
    proibidos = valores_proibidos()
    literais_ledger = linhas_do_ledger()
    prompts = sorted(p for p in root.glob("*.md") if p.is_file())
    nomes = {p.stem for p in prompts}

    for fonte in (CONTRATO, MAPA_SDLC):
        if not fonte.is_file():
            rel.erro("R04", fonte.name, 1, f"fonte canonica ausente: {fonte}")
    contrato_texto = CONTRATO.read_text(encoding="utf-8") if CONTRATO.is_file() else ""
    if "`TASK-NNN`" not in contrato_texto:
        print(f"ERRO   contrato sem formato canonico de ID: {CONTRATO}", file=sys.stderr)
        return 1

    donos_commit: list[tuple[str, int, str]] = []
    citantes_seal: list[tuple[str, int, str | None]] = []

    for prompt in prompts:
        nome = prompt.name
        linhas = prompt.read_text(encoding="utf-8").splitlines()
        checa_ponteiros(nome, linhas, rel)

        for numero, linha in corpo_do_prompt(nome, linhas, rel):
            exempta = "(ver P-" in linha or linha.strip() in literais_ledger
            if not exempta:
                fid = valor_proibido(linha, proibidos)
                if fid is not None:
                    rel.erro("R06", nome, numero,
                             f"valor medido de {fid} copiado no corpo; use ponteiro")
            emoji = tem_emoji(linha)
            if emoji:
                rel.achado(R07_SEVERIDADE, "R07", nome, numero,
                           f"emoji no corpo (U+{ord(emoji):04X} {emoji})")
            achado = ID_NAO_CANONICO.search(linha)
            if achado:
                rel.aviso("R08", nome, numero,
                          f"ID fora do formato {ID_CANONICO.pattern}: {achado.group(1)}")
            if "commit" in linha.lower():
                dono = dono_da_linha(linha, nomes)
                if dono:
                    donos_commit.append((nome, numero, dono))
            if "--seal" in linha:
                citantes_seal.append((nome, numero, dono_da_linha(linha, nomes)))
            for ref in ARQUIVO_LINHA.findall(linha):
                rel.aviso("R11", nome, numero, f"referencia por linha: {ref}")
            baixa = linha.lower()
            for padrao in REGRESSAO_24:
                if padrao in baixa:
                    rel.erro("R12", nome, numero,
                             f"regressao da correcao 2.4: {padrao!r}")

    if len({dono for _, _, dono in donos_commit}) > 1:
        for nome, numero, dono in donos_commit:
            rel.aviso("R09", nome, numero, f"dono declarado da operacao commit: {dono}")
    if citantes_seal and all(dono is None for _, _, dono in citantes_seal):
        for nome, numero, _ in citantes_seal:
            rel.aviso("R10", nome, numero, "citante de --seal sem dono declarado")

    rel.imprime()
    if args.verbose:
        print(f"RESUMO prompts={len(prompts)} erros={rel.erros} avisos={rel.avisos} "
              f"fatos={','.join(sorted(proibidos)) or 'nenhum'}")
    return 1 if rel.erros else 0


if __name__ == "__main__":
    sys.exit(main())