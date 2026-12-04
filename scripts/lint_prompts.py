#!/usr/bin/env python3
"""Linter somente-leitura dos prompts de agente do repo A.

Verifica o frontmatter e as referencias ao runtime OpenCode nos prompts .md
de nivel superior, e valida o manifesto das fontes de verdade (SoTs). Nao
escreve em disco: apenas le.

Saida: uma linha por achado no formato "Rxx arquivo:linha [SEVERIDADE]
mensagem". Codigo de saida: 0 se nenhum ERRO, 1 se qualquer ERRO. AVISO nao
altera o codigo de saida.

Uso:
    python3 scripts/lint_prompts.py [--root DIR] [--verbose] [--portable] [--sot-manifest PATH]
    python3 scripts/lint_prompts.py --root . --verbose --skip-r12 --skip-r13 --skip-sot
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

OPENCODE_HOME = Path(os.environ.get("OPENCODE_HOME", str(Path.home() / ".opencode")))
CONFIG_DIR = Path(os.environ.get("OPENCODE_CONFIG_DIR", str(Path.home() / ".config/opencode")))
RUNTIME_INSTRUCTIONS = CONFIG_DIR / "AGENTS.md"
RUNTIME_DIRECTIVE = "Diretrizes do runtime OpenCode: ~/.config/opencode/AGENTS.md"
SOT_VALIDATOR = Path(__file__).with_name("validate-sot-manifest.py")
ARCH_CONTRACT_VALIDATOR = Path(__file__).with_name("validate-architecture-contract.py")
SKILLS_VALIDATOR = Path(__file__).with_name("validate-skills.py")
ROOT_DOCS_DENYLIST = {"README.md", "CONTRIBUTING.md", "CHANGELOG.md", "AGENTS.md"}


def resolve_sot_manifest(root: Path) -> Path:
    """Resolve manifesto SoT: OPENCODE_HOME primeiro, fallback no repo."""
    candidate = OPENCODE_HOME / "references/sot-manifest.json"
    if candidate.is_file():
        return candidate
    return root / "references/sot-manifest.json"

ERRO = "ERRO"
AVISO = "AVISO"

# R07 is advisory: emojis are reported but do not block commits.
R07_SEVERIDADE = AVISO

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

ARQUIVO_LINHA = re.compile(
    r"[\w][\w./-]*\.(?:md|py|json|toml|sh|ya?ml|txt|cfg|ini):\d+")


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


def dono_da_linha(linha: str, nomes: set[str]) -> str | None:
    """Devolve o agente ao qual a linha atribui responsabilidade, ou None."""
    if not any(m in linha.lower() for m in MARCADORES_DONO):
        return None
    return next((nome for nome in sorted(nomes) if nome in linha), None)


def checa_fontes_canonicas(rel: Relatorio, root: Path, portable: bool = False,
                           sot_manifest: Path | None = None) -> Path:
    """Valida as fontes ativas do runtime e o manifesto de SoTs.

    Retorna o caminho do manifesto SoT resolvido para uso no resumo.
    """
    if sot_manifest is None:
        sot_manifest = resolve_sot_manifest(root)
    if not RUNTIME_INSTRUCTIONS.is_file():
        severidade = AVISO if portable else ERRO
        rel.achado(severidade, "R01", RUNTIME_INSTRUCTIONS.name, 1,
                   f"instrucoes canonicas ausentes: {RUNTIME_INSTRUCTIONS}")

    if not sot_manifest.is_file():
        rel.erro("R02", sot_manifest.name, 1,
                 f"manifesto SoT ausente: {sot_manifest}")
        return sot_manifest
    if not SOT_VALIDATOR.is_file():
        rel.erro("R02", sot_manifest.name, 1,
                 f"validador SoT ausente: {SOT_VALIDATOR}")
        return sot_manifest

    try:
        resultado = subprocess.run(
            [sys.executable, str(SOT_VALIDATOR), "--manifest", str(sot_manifest)],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        rel.erro("R02", sot_manifest.name, 1,
                 "validacao do manifesto SoT excedeu timeout de 60s")
        return sot_manifest
    except OSError as exc:
        rel.erro("R02", sot_manifest.name, 1,
                 f"nao foi possivel validar o manifesto SoT: {exc}")
        return sot_manifest
    if resultado.returncode != 0:
        detalhe = (resultado.stdout + resultado.stderr).strip().replace("\n", "; ")
        rel.erro("R02", sot_manifest.name, 1,
                 f"manifesto SoT invalido: {detalhe}")
    return sot_manifest


def checa_diretriz_runtime(nome: str, linhas: list[str], rel: Relatorio) -> None:
    if not any(l.strip().startswith(RUNTIME_DIRECTIVE) for l in linhas):
        rel.erro("R03", nome, 1,
                 f"referencia ausente às instrucoes canonicas: {RUNTIME_DIRECTIVE}")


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


def _carrega_validador_arquitetura():
    """Carrega validate-architecture-contract.py por caminho (nome com hífens)."""
    mod_name = "validate_architecture_contract"
    spec = importlib.util.spec_from_file_location(mod_name, ARCH_CONTRACT_VALIDATOR)
    if spec is None or spec.loader is None:
        raise ImportError(f"não foi possível carregar {ARCH_CONTRACT_VALIDATOR}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception:
        sys.modules.pop(mod_name, None)
        raise
    return mod


def checa_contrato_arquitetura(rel: Relatorio, root: Path) -> None:
    """Executa verificação estática de contrato de arquitetura (R12)."""
    if not ARCH_CONTRACT_VALIDATOR.is_file():
        rel.erro("R12", ARCH_CONTRACT_VALIDATOR.name, 1,
                 f"validador de contrato de arquitetura ausente: {ARCH_CONTRACT_VALIDATOR}")
        return
    try:
        mod = _carrega_validador_arquitetura()
        findings = mod.collect_architecture_findings(root)
    except Exception as exc:  # noqa: BLE001 - falha do validador deve ser reportada como ERRO
        rel.erro("R12", ARCH_CONTRACT_VALIDATOR.name, 1,
                 f"falha ao executar validador de contrato de arquitetura: {exc}")
        return
    for f in findings:
        rel.achado(f.severidade, f.rule, f.arquivo, f.linha, f.msg)


def _carrega_validador_skills():
    """Carrega validate-skills.py por caminho (nome com hífens)."""
    mod_name = "validate_skills"
    spec = importlib.util.spec_from_file_location(mod_name, SKILLS_VALIDATOR)
    if spec is None or spec.loader is None:
        raise ImportError(f"não foi possível carregar {SKILLS_VALIDATOR}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception:
        sys.modules.pop(mod_name, None)
        raise
    return mod


def checa_skills(rel: Relatorio, root: Path) -> None:
    """Executa verificação estática de skills empacotadas (R13)."""
    if not SKILLS_VALIDATOR.is_file():
        rel.erro("R13", SKILLS_VALIDATOR.name, 1,
                 f"validador de skills ausente: {SKILLS_VALIDATOR}")
        return
    try:
        mod = _carrega_validador_skills()
        findings = mod.collect_skill_findings(root)
    except Exception as exc:  # noqa: BLE001 - falha do validador deve ser reportada como ERRO
        rel.erro("R13", SKILLS_VALIDATOR.name, 1,
                 f"falha ao executar validador de skills: {exc}")
        return
    for f in findings:
        rel.achado(f.severidade, f.rule, f.arquivo, f.linha, f.msg)


DP4_SAIDA = "Contrato de Saída (DP-4"
DP4_VALIDACAO = "Contrato de Validação"
DP4_SOT_REF = "contrato-resumo-subagentes.md"
ORCHESTRATOR_NAME = "orchestrator-agent.md"


def checa_dp4_contrato(nome: str, linhas: list[str], rel: Relatorio) -> None:
    """R14: valida presença mecânica do contrato DP-4 em prompts de agente."""
    texto = "\n".join(linhas)
    has_saida = DP4_SAIDA in texto
    has_validacao = DP4_VALIDACAO in texto
    has_sot = DP4_SOT_REF in texto

    if nome == ORCHESTRATOR_NAME:
        if not has_validacao:
            rel.erro("R14", nome, 1,
                     "orchestrator-agent deve conter seção 'Contrato de Validação' DP-4 (F_SYN != DP-4)")
        if not has_sot:
            rel.erro("R14", nome, 1,
                     f"orchestrator-agent deve referenciar SoT {DP4_SOT_REF}")
        if has_saida:
            rel.aviso("R14", nome, 1,
                      "orchestrator-agent usa Contrato de Validação; não deve declarar Contrato de Saída DP-4 como se fosse F_SYN")
        return

    if not has_saida:
        rel.erro("R14", nome, 1,
                 f"subagente sem seção 'Contrato de Saída (DP-4...)' canônica")
        return
    if not has_sot:
        rel.erro("R14", nome, 1,
                 f"seção DP-4 sem referência ao SoT {DP4_SOT_REF}")


PROPOSAL_BANNER = "Status: proposal-quarantined"
NORMATIVE_PROPOSAL_TERMS = ("sot", "fonte da verdade", "fonte canônica", "fonte canonica")
NON_NORMATIVE_CITATION_TERMS = (
    "não normativo", "nao normativo", "não-normativo", "nao-normativo",
    "proposta", "rascunho", "draft", "stale", "histórico", "historico",
    "não é fonte", "nao e fonte", "não usar como", "nao usar como",
    "não canônico", "nao canonico", "não-canônico", "nao-canonico",
)


def _linha_referencia_normativa_proposal(linha: str) -> bool:
    """Heurística binária R15: referência a docs/proposals com sinal normativo/SoT."""
    lower = linha.lower()
    if "docs/proposals/" not in lower:
        return False
    if any(term in lower for term in NON_NORMATIVE_CITATION_TERMS):
        return False
    if any(term in lower for term in NORMATIVE_PROPOSAL_TERMS):
        return True
    if "normativo" in lower and "não normativo" not in lower and "nao normativo" not in lower:
        return True
    return False


def checa_quarentena_proposals(rel: Relatorio, root: Path, prompts: list[Path]) -> None:
    """R15: quarentena anti-ingestão de docs/proposals/."""
    proposal_dir = root / "docs" / "proposals"
    if proposal_dir.is_dir():
        for p in sorted(proposal_dir.glob("*.md")):
            try:
                texto = p.read_text(encoding="utf-8")
            except OSError as exc:
                rel.erro("R15", str(p.relative_to(root)), 1,
                         f"não foi possível ler proposal: {exc}")
                continue
            if PROPOSAL_BANNER not in texto:
                rel.erro("R15", str(p.relative_to(root)), 1,
                         f"proposal sem banner de quarentena obrigatório: '{PROPOSAL_BANNER}'")

    arquivos_alvo: list[Path] = list(prompts)
    refs_dir = root / "references"
    if refs_dir.is_dir():
        arquivos_alvo.extend(sorted(p for p in refs_dir.rglob("*.md") if p.is_file()))

    for arquivo in arquivos_alvo:
        try:
            linhas = arquivo.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            rel.erro("R15", str(arquivo.relative_to(root)), 1,
                     f"não foi possível ler arquivo para verificação R15: {exc}")
            continue
        rel_path = str(arquivo.relative_to(root))
        for i, linha in enumerate(linhas, start=1):
            if _linha_referencia_normativa_proposal(linha):
                rel.erro("R15", rel_path, i,
                         "referência normativa/SoT a docs/proposals/ (quarentena anti-ingestão)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Linter somente-leitura dos prompts.")
    ap.add_argument("--root", type=Path, default=Path.cwd(),
                    help="diretorio com os prompts (padrao: diretorio atual)")
    ap.add_argument("--verbose", action="store_true", help="imprime o resumo")
    ap.add_argument("--portable", action="store_true",
                    help="modo portavel: R01 vira AVISO quando instrucoes canonicas "
                         "de runtime estiverem ausentes; demais regras inalteradas")
    ap.add_argument("--sot-manifest", type=Path, default=None,
                    help="caminho do manifesto SoT; se omitido, resolve em "
                         "OPENCODE_HOME/references/sot-manifest.json com fallback "
                         "em <root>/references/sot-manifest.json")
    ap.add_argument("--skip-r12", action="store_true",
                    help="pula checa_contrato_arquitetura (R12); útil quando o validador "
                         "roda como gate nomeado separado para evitar duplicação")
    ap.add_argument("--skip-r13", action="store_true",
                    help="pula checa_skills (R13); útil quando o validador roda como gate "
                         "nomeado separado para evitar duplicação")
    ap.add_argument("--skip-sot", action="store_true",
                    help="pula checa_fontes_canonicas/validação SoT (R01/R02); útil quando "
                         "validate-sot-manifest roda como gate nomeado separado")
    args = ap.parse_args()

    root: Path = args.root
    if not root.is_dir():
        print(f"ERRO   raiz inexistente: {root}", file=sys.stderr)
        return 1

    rel = Relatorio()
    sot_manifest = args.sot_manifest or resolve_sot_manifest(root)
    if not args.skip_sot:
        sot_manifest = checa_fontes_canonicas(rel, root=root, portable=args.portable,
                                              sot_manifest=args.sot_manifest)
    prompts = sorted(
        p for p in root.glob("*.md")
        if p.is_file() and p.name not in ROOT_DOCS_DENYLIST
    )
    nomes = {p.stem for p in prompts}

    donos_commit: list[tuple[str, int, str]] = []
    citantes_seal: list[tuple[str, int, str | None]] = []

    for prompt in prompts:
        nome = prompt.name
        linhas = prompt.read_text(encoding="utf-8").splitlines()
        checa_diretriz_runtime(nome, linhas, rel)
        checa_dp4_contrato(nome, linhas, rel)

        for numero, linha in corpo_do_prompt(nome, linhas, rel):
            emoji = tem_emoji(linha)
            if emoji:
                rel.achado(R07_SEVERIDADE, "R07", nome, numero,
                           f"emoji no corpo (U+{ord(emoji):04X} {emoji})")
            if "commit" in linha.lower():
                dono = dono_da_linha(linha, nomes)
                if dono:
                    donos_commit.append((nome, numero, dono))
            if "--seal" in linha:
                citantes_seal.append((nome, numero, dono_da_linha(linha, nomes)))
            for ref in ARQUIVO_LINHA.findall(linha):
                rel.aviso("R11", nome, numero, f"referencia por linha: {ref}")

    if len({dono for _, _, dono in donos_commit}) > 1:
        for nome, numero, dono in donos_commit:
            rel.aviso("R09", nome, numero, f"dono declarado da operacao commit: {dono}")
    if citantes_seal and all(dono is None for _, _, dono in citantes_seal):
        for nome, numero, _ in citantes_seal:
            rel.aviso("R10", nome, numero, "citante de --seal sem dono declarado")

    if not args.skip_r12:
        checa_contrato_arquitetura(rel, root=root)
    if not args.skip_r13:
        checa_skills(rel, root=root)
    checa_quarentena_proposals(rel, root=root, prompts=prompts)

    rel.imprime()
    if args.verbose:
        print(f"RESUMO prompts={len(prompts)} erros={rel.erros} avisos={rel.avisos} "
              f"sots={sot_manifest}")
    return 1 if rel.erros else 0


if __name__ == "__main__":
    sys.exit(main())