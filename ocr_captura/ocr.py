"""Reconhecimento de texto com o Tesseract.

O Tesseract é acessado pelo `pytesseract`. O `MotorOcr` esconde os detalhes do
carregamento do executável e do pós-processamento e oferece um método simples
para o restante do app: `reconhecer(imagem)`.
"""

import os
import re
import shutil
import sys
from difflib import SequenceMatcher
from pathlib import Path
from types import ModuleType

from PIL import Image

from .caminhos import pasta_tesseract_embutido
from .configuracao import CAMINHO_TESSERACT, IDIOMAS_TESSERACT
from .imagens import extrair_regioes_texto_claro, preparar_para_ocr


class OcrIndisponivelError(RuntimeError):
    """Lançado quando o Tesseract não está disponível."""


def _candidatos_tesseract(plataforma: str | None = None) -> list[Path]:
    """Lista caminhos comuns do Tesseract para a plataforma informada.

    O parâmetro existe para testes. Em produção, a plataforma atual do Python
    é usada. O `shutil.which` continua sendo a primeira opção; estes caminhos
    cobrem instalações que não entram no PATH, como o Homebrew no macOS e o
    instalador oficial no Windows.
    """
    sistema = plataforma or sys.platform

    if sistema == "win32":
        raizes = [
            os.environ.get("ProgramFiles"),
            os.environ.get("ProgramFiles(x86)"),
            os.environ.get("LOCALAPPDATA"),
        ]
        return [
            Path(raiz) / "Tesseract-OCR" / "tesseract.exe"
            for raiz in raizes
            if raiz
        ]

    if sistema == "darwin":
        return [
            Path("/opt/homebrew/bin/tesseract"),
            Path("/usr/local/bin/tesseract"),
            Path("/Applications/Tesseract.app/Contents/MacOS/tesseract"),
        ]

    if sistema.startswith("linux"):
        return [
            Path("/usr/bin/tesseract"),
            Path("/usr/local/bin/tesseract"),
            Path("/snap/bin/tesseract"),
        ]

    return []


def _localizar_tesseract() -> str | None:
    """Devolve o caminho do executável do Tesseract, se ele existir."""
    # O executável empacotado inclui uma cópia portátil do Tesseract. Ela tem
    # prioridade para que a instalação não dependa do Tesseract do sistema.
    embutido = pasta_tesseract_embutido()
    if embutido is not None:
        return str(embutido)

    if CAMINHO_TESSERACT:
        return CAMINHO_TESSERACT

    # shutil.which procura o programa no PATH, como o prompt de comando faz.
    caminho = shutil.which("tesseract")
    if caminho:
        return caminho

    for candidato in _candidatos_tesseract():
        if candidato.is_file():
            return str(candidato)

    return None


class MotorOcr:
    """Fachada síncrona para o Tesseract.

    "Fachada" (facade) é um padrão de projeto: a classe esconde o
    carregamento do executável e o pós-processamento do texto e oferece uma
    interface pequena para o resto do app.
    """

    def __init__(self) -> None:
        self._tesseract, self._idiomas_tesseract = self._carregar_tesseract()

        if self._tesseract is None:
            raise OcrIndisponivelError(
                "O Tesseract não está disponível.\n"
                "Windows: instale o Tesseract-OCR (winget install "
                "UB-Mannheim.TesseractOCR).\n"
                "macOS: brew install tesseract.\n"
                "Linux: instale o pacote tesseract-ocr da sua distribuição.\n"
                "Confira também o pacote pytesseract, os idiomas configurados "
                "(veja o README) ou defina CAMINHO_TESSERACT em "
                "configuracao.py."
            )

        print(f"[OCR] Motor: Tesseract ({self._idiomas_tesseract})")

    @staticmethod
    def _carregar_tesseract() -> tuple[ModuleType | None, str]:
        """Importa o pytesseract e valida o executável e os idiomas.

        Devolve o módulo e a lista de idiomas realmente instalados. Se algo
        faltar, devolve `None`; o construtor então informa que o OCR está
        indisponível. A validação é feita uma vez, na inicialização, para não
        repetir o custo nem as mensagens de aviso a cada captura.
        """
        try:
            import pytesseract
        except ImportError:
            print(
                "[OCR] pytesseract não instalado. "
                "Instale com: pip install pytesseract"
            )
            return None, ""

        caminho = _localizar_tesseract()
        if caminho is None:
            print(
                "[OCR] Tesseract não encontrado. "
                "Instale o Tesseract (winget/brew/apt) ou defina "
                "CAMINHO_TESSERACT em configuracao.py."
            )
            return None, ""

        pytesseract.pytesseract.tesseract_cmd = caminho

        try:
            instalados = set(pytesseract.get_languages(config=""))
        except (pytesseract.TesseractError, OSError) as erro:
            print(
                f"[OCR] Não foi possível executar o Tesseract em {caminho}: "
                f"{erro}"
            )
            return None, ""

        desejados = [tag for tag in IDIOMAS_TESSERACT.split("+") if tag]
        disponiveis = [tag for tag in desejados if tag in instalados]

        if not disponiveis:
            print(
                "[OCR] Nenhum idioma de IDIOMAS_TESSERACT está instalado no "
                f"Tesseract ({IDIOMAS_TESSERACT}). "
                f"Instalados: {', '.join(sorted(instalados)) or 'nenhum'}."
            )
            return None, ""

        if len(disponiveis) < len(desejados):
            faltando = ", ".join(tag for tag in desejados if tag not in instalados)
            print(
                f"[OCR] Idiomas ausentes no Tesseract: {faltando}. "
                f"Usando apenas: {'+'.join(disponiveis)}"
            )

        return pytesseract, "+".join(disponiveis)

    def reconhecer(self, imagem: Image.Image) -> str:
        """Reconhece o texto da imagem com o Tesseract.

        Tenta a imagem preparada e a máscara de texto claro sobreposto e fica
        com o resultado mais completo.
        """
        preparada = preparar_para_ocr(imagem)

        texto_padrao = self._reconhecer_com_tesseract(preparada)
        texto_claro = self._reconhecer_texto_claro(imagem)
        texto, usou_mascara = self._escolher_texto(texto_padrao, texto_claro)

        if texto:
            detalhe = " (texto claro sobreposto)" if usou_mascara else ""
            print(f"[OCR] Texto recuperado pelo Tesseract{detalhe}.")
        else:
            print("[OCR] O Tesseract não encontrou texto.")

        return texto

    def _reconhecer_com_tesseract(self, imagem: Image.Image) -> str:
        """Executa o Tesseract e devolve o texto reconhecido."""
        tesseract = self._tesseract
        if tesseract is None:
            return ""

        try:
            texto = tesseract.image_to_string(
                imagem, lang=self._idiomas_tesseract
            )
        except tesseract.TesseractError as erro:
            print(
                f"[OCR] O Tesseract não conseguiu reconhecer a imagem: {erro}\n"
                "Verifique se os idiomas configurados estão instalados "
                f"(IDIOMAS_TESSERACT = {IDIOMAS_TESSERACT!r})."
            )
            return ""
        except OSError as erro:
            # Inclui TesseractNotFoundError, quando o executável some ou o
            # caminho configurado está errado.
            print(f"[OCR] Erro ao executar o Tesseract: {erro}")
            return ""

        return texto.strip()

    def _reconhecer_texto_claro(self, imagem: Image.Image) -> str:
        """Tenta ler títulos e legendas claros que o OCR direto perdeu."""
        tesseract = self._tesseract
        if tesseract is None:
            return ""

        linhas = []
        try:
            regioes = extrair_regioes_texto_claro(imagem)
            for regiao in regioes:
                texto = tesseract.image_to_string(
                    regiao,
                    lang=self._idiomas_tesseract,
                    config="--psm 7",
                ).strip()

                # Linhas com menos de duas letras/números costumam ser ruído.
                if len(re.sub(r"\W", "", texto)) >= 2:
                    linhas.append(texto)
        except (tesseract.TesseractError, OSError, ValueError) as erro:
            print(f"[OCR] Falha ao ler texto claro sobreposto: {erro}")
            return ""

        return "\n".join(linhas)

    @staticmethod
    def _escolher_texto(padrao: str, alternativo: str) -> tuple[str, bool]:
        """Escolhe a máscara quando ela completa o resultado padrão.

        Devolve `(texto, usou_alternativo)`. A máscara só vence quando
        contém as palavras do resultado padrão (ou versões parecidas) e
        acrescenta texto. Assim, um bom resultado não é trocado por ruído.
        """
        if not padrao:
            return alternativo, bool(alternativo)
        if not alternativo:
            return padrao, False

        palavras_padrao = re.findall(r"\w+", padrao.lower())
        palavras_alternativas = re.findall(r"\w+", alternativo.lower())
        if not palavras_padrao:
            return alternativo, True

        # Palavras de uma ou duas letras costumam ser ruído do OCR
        # ("MR ae", por exemplo). Se houver palavras maiores, compare só
        # com elas; senão, use a lista inteira.
        palavras_relevantes = [
            palavra for palavra in palavras_padrao if len(palavra) >= 3
        ] or palavras_padrao

        correspondentes = sum(
            1
            for palavra in palavras_relevantes
            if any(
                SequenceMatcher(None, palavra, outra).ratio() >= 0.6
                for outra in palavras_alternativas
            )
        )
        proporcao = correspondentes / len(palavras_relevantes)
        compacto_padrao = "".join(palavras_padrao)
        compacto_alternativo = "".join(palavras_alternativas)

        if compacto_padrao in compacto_alternativo or (
            proporcao >= 0.6
            and len(compacto_alternativo) > len(compacto_padrao)
        ):
            return alternativo, True
        return padrao, False
