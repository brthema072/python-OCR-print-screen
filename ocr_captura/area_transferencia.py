"""Leitura e escrita na área de transferência em Windows, macOS e Linux.

O Windows expõe uma API própria para o clipboard e para detectar mudanças
(`GetClipboardSequenceNumber`). macOS usa o `NSPasteboard` e o comando
`pbcopy`; Linux usa o `Pillow` com `xclip`/`wl-paste` e `xclip`/`wl-copy` para
escrever texto. O restante do aplicativo continua usando a mesma fachada
`AreaTransferencia`, sem saber qual backend está ativo.

No Linux, o suporte a imagens depende de `xclip` (X11) ou `wl-clipboard`
(Wayland). Quando a ferramenta não existe, a leitura devolve `None` e o app
avisa uma vez, em vez de derrubar a thread do monitor.
"""

import io
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
from typing import Any

from PIL import Image, ImageGrab

from .configuracao import (
    INTERVALO_TENTATIVA_SEGUNDOS,
    TEMPO_MAXIMO_COMANDO_CLIPBOARD_SEGUNDOS,
    TENTATIVAS_CLIPBOARD,
)
from .imagens import converter_para_rgb


class _BackendClipboard:
    """Contrato interno de um backend de área de transferência."""

    nome = "indisponível"

    def sequencia(self) -> int:
        """Número que muda quando o conteúdo do clipboard pode ter mudado."""
        raise NotImplementedError

    def obter_dados(self) -> Image.Image | list[str] | None:
        """Lê a imagem ou a lista de arquivos, com novas tentativas."""
        for tentativa in range(1, TENTATIVAS_CLIPBOARD + 1):
            try:
                return self._obter_dados_uma_vez()
            except Exception:
                # O clipboard pode estar temporariamente ocupado. As APIs
                # externas (pywin32, PyObjC, Pillow, xclip/wl-paste) lançam
                # tipos diferentes; a estratégia aqui é explicitamente
                # tentar de novo. A falta de uma ferramenta no Linux também
                # cai neste caminho e é avisada pelo backend.
                if tentativa < TENTATIVAS_CLIPBOARD:
                    time.sleep(INTERVALO_TENTATIVA_SEGUNDOS)

        return None

    def _obter_dados_uma_vez(self) -> Image.Image | list[str] | None:
        raise NotImplementedError

    def copiar_texto_uma_vez(self, texto: str) -> None:
        """Uma tentativa de escrita; erros são tratados pela fachada."""
        raise NotImplementedError


class _BackendWindows(_BackendClipboard):
    """Backend do Windows usando pywin32 e a API nativa do clipboard."""

    nome = "Windows (pywin32)"

    def __init__(self) -> None:
        try:
            import win32clipboard
            import win32con
        except ImportError:
            # O pywin32 é uma dependência do Windows, mas o app continua
            # conseguindo ler imagens pelo Pillow e detectar mudanças por hash
            # se o pacote estiver ausente.
            print(
                "[OCR] pywin32 não instalado; a cópia de texto para o "
                "clipboard ficará indisponível."
            )
            self._clipboard = None
            self._constantes = None
        else:
            self._clipboard = win32clipboard
            self._constantes = win32con

    def sequencia(self) -> int:
        if self._clipboard is None:
            return _hash_dados(self.obter_dados())

        try:
            return int(self._clipboard.GetClipboardSequenceNumber())
        except Exception:
            # `pywin32` lança `pywintypes.error`, que não herda de OSError.
            # Uma falha temporária do clipboard não deve encerrar o monitor.
            return 0

    def _obter_dados_uma_vez(self) -> Image.Image | list[str] | None:
        return ImageGrab.grabclipboard()

    def copiar_texto_uma_vez(self, texto: str) -> None:
        if self._clipboard is None or self._constantes is None:
            raise RuntimeError("pywin32 não está instalado")

        self._clipboard.OpenClipboard()
        try:
            self._clipboard.EmptyClipboard()
            self._clipboard.SetClipboardText(
                texto,
                self._constantes.CF_UNICODETEXT,
            )
        finally:
            # O finally executa mesmo se EmptyClipboard ou SetClipboardText
            # falhar. Sem CloseClipboard, o clipboard ficaria travado.
            self._clipboard.CloseClipboard()


class _BackendMac(_BackendClipboard):
    """Backend do macOS usando NSPasteboard e o comando pbcopy."""

    nome = "macOS (NSPasteboard/pbcopy)"

    def __init__(self) -> None:
        try:
            import AppKit
        except ImportError:
            print(
                "[OCR] pyobjc não instalado; a detecção de mudanças no "
                "clipboard usará uma alternativa mais lenta."
            )
            self._appkit: Any | None = None
        else:
            self._appkit = AppKit
        self._aviso_lido = False

    def sequencia(self) -> int:
        if self._appkit is not None:
            try:
                pasteboard = self._appkit.NSPasteboard.generalPasteboard()
                return int(pasteboard.changeCount())
            except Exception as erro:
                # Isola uma falha da API externa do macOS. O hash abaixo
                # mantém o app funcional, ainda que mais caro.
                self._avisar_erro(erro)

        return _hash_dados(self.obter_dados())

    def _obter_dados_uma_vez(self) -> Image.Image | list[str] | None:
        if self._appkit is not None:
            try:
                imagem = self._ler_imagem_nspasteboard()
                if imagem is not None:
                    return imagem
            except Exception as erro:
                # Dados de clipboard podem estar truncados, em um formato
                # inesperado ou provocar um `objc.error` dentro do PyObjC.
                # O recurso é opcional; seguimos para a lista de arquivos e
                # para o fallback do Pillow em vez de derrubar o monitor.
                self._avisar_erro(erro)

            return self._ler_arquivos()

        # Sem PyObjC, o Pillow ainda pode ler pelo osascript. Não usamos esse
        # caminho quando o NSPasteboard está disponível: ele abriria um
        # processo por polling e poderia pedir permissões desnecessárias.
        try:
            return ImageGrab.grabclipboard()
        except (OSError, NotImplementedError, ValueError) as erro:
            self._avisar_erro(erro)
            return None

    def _ler_imagem_nspasteboard(self) -> Image.Image | None:
        """Lê PNG/TIFF direto do NSPasteboard, sem depender do osascript."""
        pasteboard = self._appkit.NSPasteboard.generalPasteboard()
        for nome_tipo in (
            "NSPasteboardTypePNG",
            "NSPasteboardTypeTIFF",
            "NSPasteboardTypeJPEG",
        ):
            tipo = getattr(self._appkit, nome_tipo, None)
            if tipo is None:
                continue

            dados = pasteboard.dataForType_(tipo)
            if dados is None:
                continue

            with Image.open(io.BytesIO(bytes(dados))) as imagem:
                return converter_para_rgb(imagem).copy()

        return None

    def _ler_arquivos(self) -> list[str] | None:
        if self._appkit is None:
            return None

        try:
            pasteboard = self._appkit.NSPasteboard.generalPasteboard()
            urls = pasteboard.readObjectsForClasses_options_(
                [self._appkit.NSURL],
                None,
            )
        except Exception as erro:
            # Chamadas do PyObjC podem lançar `objc.error`; como o recurso é
            # opcional (lista de arquivos), basta registrar uma vez e seguir.
            self._avisar_erro(erro)
            return None

        caminhos = [
            str(url.path())
            for url in urls or []
            if getattr(url, "isFileURL", lambda: False)()
        ]
        return caminhos or None

    def copiar_texto_uma_vez(self, texto: str) -> None:
        subprocess.run(
            ["pbcopy"],
            input=texto.encode("utf-8"),
            check=True,
            timeout=TEMPO_MAXIMO_COMANDO_CLIPBOARD_SEGUNDOS,
        )

    def _avisar_erro(self, erro: BaseException) -> None:
        if self._aviso_lido:
            return
        self._aviso_lido = True
        print(f"[OCR] Não foi possível ler o clipboard do macOS: {erro}")


class _BackendLinux(_BackendClipboard):
    """Backend do Linux para X11 e Wayland."""

    def __init__(self) -> None:
        self._wayland = bool(
            sys.platform.startswith("linux")
            and (
                "WAYLAND_DISPLAY" in os.environ
                or os.environ.get("XDG_SESSION_TYPE") == "wayland"
            )
        )
        self._aviso_lido = False
        self.nome = "Linux/Wayland" if self._wayland else "Linux/X11"
        self._verificar_dependencias()

    def sequencia(self) -> int:
        # No Linux não há um contador portátil equivalente ao do Windows ou
        # ao changeCount do macOS. O hash é calculado somente enquanto uma
        # captura está armada (o laço do monitor não consulta o clipboard
        # ocioso), então o custo fica limitado à janela de espera.
        return _hash_dados(self.obter_dados())

    def _obter_dados_uma_vez(self) -> Image.Image | list[str] | None:
        try:
            dados = ImageGrab.grabclipboard()
        except (OSError, NotImplementedError) as erro:
            self._avisar_erro(erro)
            dados = None

        if dados is not None:
            return dados

        return self._ler_arquivos()

    def _ler_arquivos(self) -> list[str] | None:
        comando = self._comando_uri_list()
        if comando is None:
            return None

        resultado = self._executar(comando)
        if resultado is None:
            return None

        return _interpretar_uris(resultado)

    def _comando_uri_list(self) -> list[str] | None:
        if self._wayland and shutil.which("wl-paste"):
            return [
                "wl-paste",
                "--type",
                "text/uri-list",
                "--no-newline",
            ]
        if shutil.which("xclip"):
            return [
                "xclip",
                "-selection",
                "clipboard",
                "-t",
                "text/uri-list",
                "-o",
            ]
        return None

    def copiar_texto_uma_vez(self, texto: str) -> None:
        if self._wayland and shutil.which("wl-copy"):
            comando = ["wl-copy"]
        elif shutil.which("xclip"):
            comando = ["xclip", "-selection", "clipboard"]
        elif shutil.which("xsel"):
            comando = ["xsel", "--clipboard", "--input"]
        else:
            raise RuntimeError(
                "instale wl-clipboard (Wayland) ou xclip/xsel (X11)"
            )

        try:
            subprocess.run(
                comando,
                input=texto.encode("utf-8"),
                check=True,
                timeout=TEMPO_MAXIMO_COMANDO_CLIPBOARD_SEGUNDOS,
            )
        except (OSError, subprocess.SubprocessError) as erro:
            raise RuntimeError(
                f"falha ao copiar texto com {comando[0]}: {erro}"
            ) from erro

    def _executar(
        self,
        comando: list[str],
        *,
        entrada: bytes | None = None,
    ) -> bytes | None:
        try:
            resultado = subprocess.run(
                comando,
                input=entrada,
                capture_output=True,
                check=True,
                timeout=TEMPO_MAXIMO_COMANDO_CLIPBOARD_SEGUNDOS,
            )
        except (
            OSError,
            subprocess.SubprocessError,
            subprocess.TimeoutExpired,
        ):
            return None

        return resultado.stdout

    def _verificar_dependencias(self) -> None:
        if self._wayland:
            faltando = [
                nome
                for nome in ("wl-paste", "wl-copy")
                if shutil.which(nome) is None
            ]
            if faltando:
                print(
                    "[OCR] Para usar o clipboard no Wayland, instale "
                    f"wl-clipboard (faltando: {', '.join(faltando)})."
                )
            return

        if shutil.which("xclip") is None:
            if shutil.which("xsel") is None:
                print(
                    "[OCR] Para usar imagens no clipboard Linux/X11, instale "
                    "xclip; xsel só permite copiar texto."
                )
            else:
                print(
                    "[OCR] xsel só copia texto. Para ler imagens do clipboard "
                    "Linux/X11, instale xclip."
                )

    def _avisar_erro(self, erro: BaseException) -> None:
        if self._aviso_lido:
            return
        self._aviso_lido = True
        print(f"[OCR] Não foi possível ler o clipboard do Linux: {erro}")


class _BackendIndisponivel(_BackendClipboard):
    """Fallback para sistemas ainda não suportados (por exemplo, Android)."""

    nome = "indisponível neste sistema"

    def sequencia(self) -> int:
        return 0

    def _obter_dados_uma_vez(self) -> Image.Image | list[str] | None:
        return None

    def copiar_texto_uma_vez(self, texto: str) -> None:
        raise RuntimeError("clipboard não implementado neste sistema")


class AreaTransferencia:
    """Operações na área de transferência com novas tentativas.

    A fachada escolhe o backend no construtor. O restante do app continua
    chamando `sequencia()`, `ler_imagem()` e `copiar_texto()`, como antes.
    """

    def __init__(self) -> None:
        self._backend = _criar_backend()
        print(f"[OCR] Área de transferência: {self._backend.nome}.")

    def sequencia(self) -> int:
        """Número que muda quando o conteúdo do clipboard pode ter mudado."""
        return self._backend.sequencia()

    def ler_imagem(self) -> Image.Image | None:
        """Lê a área de transferência e devolve uma imagem, se houver.

        Aceita uma imagem copiada diretamente ou um ou mais arquivos de
        imagem. A lista de arquivos é suportada nativamente no Windows; no
        macOS e no Linux ela é lida de `text/uri-list` quando disponível.
        """
        dados = self._obter_dados()

        if isinstance(dados, Image.Image):
            return converter_para_rgb(dados)

        if isinstance(dados, list):
            return self._ler_primeira_imagem(dados)

        return None

    def _obter_dados(self) -> Image.Image | list[str] | None:
        return self._backend.obter_dados()

    @staticmethod
    def _ler_primeira_imagem(caminhos: list[str]) -> Image.Image | None:
        """Abre o primeiro caminho que realmente for um arquivo de imagem."""
        for caminho in caminhos:
            try:
                with Image.open(caminho) as imagem:
                    # Image.open é preguiçoso: os pixels podem ser lidos do
                    # arquivo sob demanda. O copy() carrega os dados em
                    # memória antes de o `with` fechar o arquivo.
                    return converter_para_rgb(imagem).copy()
            except (OSError, ValueError):
                # Caminho inválido ou arquivo que não é imagem: tenta o próximo.
                continue

        return None

    def copiar_texto(self, texto: str) -> bool:
        """Copia texto para a área de transferência e informa se funcionou."""
        for tentativa in range(1, TENTATIVAS_CLIPBOARD + 1):
            try:
                self._backend.copiar_texto_uma_vez(texto)
                return True
            except Exception:
                # O backend externo (pywin32, pbcopy, xclip, wl-copy) pode
                # lançar tipos diferentes conforme a falha. Para o usuário, o
                # importante é tentar de novo algumas vezes.
                if tentativa < TENTATIVAS_CLIPBOARD:
                    time.sleep(INTERVALO_TENTATIVA_SEGUNDOS)

        return False


def _criar_backend() -> _BackendClipboard:
    """Escolhe o backend conforme o sistema operacional."""
    if sys.platform == "win32":
        return _BackendWindows()
    if sys.platform == "darwin":
        return _BackendMac()
    if sys.platform.startswith("linux"):
        return _BackendLinux()
    return _BackendIndisponivel()


def _hash_dados(dados: Image.Image | list[str] | None) -> int:
    """Gera uma sequência estável para o conteúdo lido do clipboard."""
    if isinstance(dados, Image.Image):
        return hash((dados.mode, dados.size, dados.tobytes()))
    if isinstance(dados, list):
        return hash(tuple(dados))
    return 0


def _interpretar_uris(dados: bytes) -> list[str] | None:
    """Converte um `text/uri-list` em caminhos locais de arquivos."""
    texto = dados.decode("utf-8", errors="replace")
    caminhos: list[str] = []

    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue

        # Alguns aplicativos colocam comentários ou espaços depois da URI.
        uri = linha.split(maxsplit=1)[0]
        partes = urllib.parse.urlparse(uri)
        if partes.scheme == "file":
            caminho = urllib.parse.unquote(partes.path)
            if caminho:
                caminhos.append(caminho)
        elif partes.scheme == "":
            caminhos.append(uri)

    return caminhos or None
