"""Garante que o aplicativo rode apenas uma vez por sessão.

No Windows, a primeira instância cria um mutex nomeado e a segunda recebe
`ERROR_ALREADY_EXISTS`. No macOS e no Linux, usamos um arquivo de trava com
`fcntl.flock`; assim o comportamento é equivalente sem depender de APIs do
Windows.

Quando outra cópia já está aberta, ela pode pedir à instância ativa que abra o
painel por um arquivo na pasta do usuário. Se não for possível gravar o
pedido, o aviso nativo ainda é usado como fallback: `MessageBoxW` no Windows,
`osascript` no macOS e `notify-send`/`zenity` no Linux, com uma mensagem no
console como último recurso.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path
from typing import Any

from .caminhos import pasta_dados_usuario

NOME_MUTEX = "OCR-Capturas-SingleInstance"
_ERROR_ALREADY_EXISTS = 183

# Intervalo de verificação do arquivo de pedido de reabertura do painel.
# O arquivo é minúsculo e fica na pasta de dados do usuário; 0,2 s mantém a
# resposta rápida sem custo perceptível.
INTERVALO_PEDIDO_SEGUNDOS = 0.2


class _InstanciaWindows:
    """Mantém um mutex nomeado enquanto o aplicativo estiver em execução."""

    def __init__(self, nome: str) -> None:
        self._nome = nome
        self._handle: int | None = None

    @staticmethod
    def _kernel32() -> ctypes.WinDLL:
        """Carrega a API do Windows com os tipos corretos para handles."""
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [
            wintypes.LPVOID,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        ]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        return kernel32

    def adquirir(self) -> bool:
        """Cria o mutex e devolve False se outra instância já estiver aberta.

        Se a criação falhar por um motivo externo (por exemplo, uma política
        de segurança), o app continua: permitir duas instâncias é melhor do
        que impedir o usuário de trabalhar.
        """
        kernel32 = self._kernel32()
        handle = kernel32.CreateMutexW(None, False, self._nome)
        if not handle:
            return True

        if ctypes.get_last_error() == _ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(handle)
            return False

        self._handle = handle
        return True

    def liberar(self) -> None:
        """Fecha o mutex; o Windows também o libera ao encerrar o processo."""
        if self._handle is None:
            return

        self._kernel32().CloseHandle(self._handle)
        self._handle = None


class _InstanciaPosix:
    """Mantém um arquivo de trava aberto no macOS e no Linux."""

    def __init__(self, nome: str) -> None:
        self._caminho = pasta_dados_usuario() / f".{nome}.lock"
        self._arquivo: Any | None = None

        # Importado aqui para que o módulo continue importável em sistemas
        # sem fcntl (Windows). No POSIX, `flock` é parte da biblioteca padrão.
        import fcntl

        self._fcntl = fcntl

    def adquirir(self) -> bool:
        """Tenta a trava sem bloquear; False indica outra instância aberta."""
        try:
            self._caminho.parent.mkdir(parents=True, exist_ok=True)
            self._arquivo = self._caminho.open("a+", encoding="utf-8")
            self._fcntl.flock(
                self._arquivo.fileno(),
                self._fcntl.LOCK_EX | self._fcntl.LOCK_NB,
            )
        except BlockingIOError:
            self._fechar()
            return False
        except OSError as erro:
            # Falha externa (permissão, sistema de arquivos somente leitura):
            # permitir o app é melhor do que impedir o usuário de trabalhar.
            print(f"[OCR] Não foi possível criar a trava de instância: {erro}")
            self._fechar()
            return True

        try:
            self._arquivo.seek(0)
            self._arquivo.truncate()
            self._arquivo.write(str(os.getpid()))
            self._arquivo.flush()
        except OSError:
            # O arquivo serve apenas como trava; falhar ao escrever o PID não
            # invalida a exclusão entre instâncias.
            pass

        return True

    def liberar(self) -> None:
        if self._arquivo is None:
            return

        try:
            self._fcntl.flock(self._arquivo.fileno(), self._fcntl.LOCK_UN)
        except OSError:
            pass
        finally:
            self._fechar()

    def _fechar(self) -> None:
        if self._arquivo is not None:
            self._arquivo.close()
            self._arquivo = None


class _InstanciaSemBloqueio:
    """Fallback para sistemas sem mutex nem fcntl (por exemplo, Android)."""

    def adquirir(self) -> bool:
        return True

    def liberar(self) -> None:
        return None


class _CanalPedido:
    """Arquivo usado por uma segunda cópia para pedir a abertura do painel.

    Não é possível tocar no Tkinter da primeira instância a partir de outro
    processo. Em vez de criar um servidor de socket, a segunda cópia grava um
    arquivo pequeno na pasta de dados do usuário e encerra. A primeira mantém
    uma thread daemon observando esse arquivo; ao encontrá-lo, remove-o e
    chama o callback recebido. `os.replace` torna a escrita atômica, então o
    observador nunca vê um arquivo pela metade.

    Um pedido que tenha sobrado de uma execução anterior é consumido uma única
    vez no próximo início. Isso evita apagar um pedido válido gravado enquanto
    a instância ativa ainda está inicializando; abrir o painel uma vez é
    inofensivo.
    """

    def __init__(
        self,
        caminho: Path,
        intervalo: float = INTERVALO_PEDIDO_SEGUNDOS,
    ) -> None:
        self._caminho = caminho
        self._intervalo = intervalo
        self._parar = threading.Event()
        self._thread: threading.Thread | None = None

    def solicitar(self) -> bool:
        """Grava o pedido de reabertura e devolve se conseguiu."""
        temporario = self._caminho.with_name(
            f"{self._caminho.name}.{os.getpid()}.tmp"
        )

        try:
            self._caminho.parent.mkdir(parents=True, exist_ok=True)
            temporario.write_text("abrir_painel", encoding="utf-8")
            os.replace(temporario, self._caminho)
        except OSError as erro:
            print(f"[OCR] Não foi possível pedir a abertura do painel: {erro}")
            try:
                temporario.unlink(missing_ok=True)
            except OSError:
                pass
            return False

        return True

    def iniciar(self, ao_receber: Callable[[], None]) -> None:
        """Inicia a thread daemon que observa o arquivo de pedido."""
        if self._thread is not None:
            return

        self._thread = threading.Thread(
            target=self._laco,
            args=(ao_receber,),
            daemon=True,
            name="pedidos-instancia",
        )
        self._thread.start()

    def parar(self) -> None:
        """Interrompe o observador e remove um pedido ainda não lido."""
        self._parar.set()
        thread = self._thread
        self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.0)

        try:
            self._caminho.unlink(missing_ok=True)
        except OSError as erro:
            print(f"[OCR] Não foi possível remover o pedido de reabertura: {erro}")

    def _laco(self, ao_receber: Callable[[], None]) -> None:
        while not self._parar.wait(self._intervalo):
            if not self._consumir():
                continue

            try:
                ao_receber()
            except Exception as erro:
                # O callback pertence à interface e roda fora da thread
                # principal do Tk; isolar a falha mantém o observador vivo.
                print(
                    "[OCR] Falha ao abrir o painel da instância ativa: "
                    f"{erro}"
                )
            else:
                print("[OCR] Pedido de abertura do painel atendido.")

    def _consumir(self) -> bool:
        try:
            self._caminho.unlink()
        except FileNotFoundError:
            return False
        except OSError as erro:
            print(f"[OCR] Não foi possível ler o pedido de reabertura: {erro}")
            return False

        return True


class InstanciaUnica:
    """Mantém a exclusão entre instâncias enquanto o app estiver aberto."""

    def __init__(self, nome: str = NOME_MUTEX) -> None:
        self._nome = nome
        self._canal_pedido = _CanalPedido(
            pasta_dados_usuario() / f".{nome}.abrir_painel"
        )
        self._adquirida = False
        if sys.platform == "win32":
            self._impl: Any = _InstanciaWindows(nome)
        else:
            try:
                self._impl = _InstanciaPosix(nome)
            except ImportError:
                self._impl = _InstanciaSemBloqueio()

    def adquirir(self) -> bool:
        self._adquirida = bool(self._impl.adquirir())
        return self._adquirida

    def solicitar_abertura_painel(self) -> bool:
        """Pede à instância que já está aberta para mostrar o painel."""
        return self._canal_pedido.solicitar()

    def iniciar_atendimento(
        self,
        ao_abrir_painel: Callable[[], None],
    ) -> None:
        """Observa pedidos de outras cópias enquanto este processo roda."""
        self._canal_pedido.iniciar(ao_abrir_painel)

    def liberar(self) -> None:
        if not self._adquirida:
            return

        self._canal_pedido.parar()
        self._impl.liberar()
        self._adquirida = False


def _mensagem_instancia_existente() -> str:
    """Texto único para os avisos de segunda cópia."""
    if sys.platform == "darwin":
        atalho = "Cmd+Shift+P"
    else:
        atalho = "Alt+P"

    return (
        "O OCR de Capturas já está em execução.\n\n"
        "Não foi possível abrir o painel automaticamente. "
        f"Use {atalho} para abri-lo."
    )


def _avisar_windows(mensagem: str) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.MessageBoxW.argtypes = [
        wintypes.HWND,
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        wintypes.UINT,
    ]
    user32.MessageBoxW.restype = ctypes.c_int
    user32.MessageBoxW(None, mensagem, "OCR de Capturas", 0x40)


def _avisar_macos(mensagem: str) -> None:
    # AppleScript não aceita quebras de linha literais em uma string comum;
    # usamos uma versão em uma linha para o diálogo nativo.
    texto = mensagem.replace("\n", " ")
    script = (
        f'display dialog "{texto}" buttons {{"OK"}} '
        'default button "OK" with icon note'
    )
    subprocess.run(
        ["osascript", "-e", script],
        check=False,
        timeout=5,
    )


def _avisar_linux(mensagem: str) -> None:
    if shutil.which("notify-send"):
        subprocess.run(
            ["notify-send", "OCR de Capturas", mensagem],
            check=False,
            timeout=3,
        )
        return

    if shutil.which("zenity"):
        subprocess.run(
            ["zenity", "--info", "--title=OCR de Capturas", f"--text={mensagem}"],
            check=False,
            timeout=5,
        )
        return

    print(f"[OCR] {mensagem}")


def avisar_instancia_existente() -> None:
    """Mostra um aviso curto quando o usuário abre uma segunda cópia."""
    mensagem = _mensagem_instancia_existente()

    try:
        if sys.platform == "win32":
            _avisar_windows(mensagem)
        elif sys.platform == "darwin":
            _avisar_macos(mensagem)
        elif sys.platform.startswith("linux"):
            _avisar_linux(mensagem)
        else:
            print(f"[OCR] {mensagem}")
    except (OSError, subprocess.SubprocessError):
        # Sem a API de interface, o terminal ou o log ainda registra o motivo.
        print(f"[OCR] {mensagem}")
