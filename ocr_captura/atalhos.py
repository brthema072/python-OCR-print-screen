"""Atalhos globais de teclado e abertura da ferramenta de recorte.

O backend é o `pynput`, que funciona no Windows, no macOS e no Linux com X11.
No Wayland não existe um hook global portátil; nesse caso o app avisa e abre o
painel, onde o usuário pode encerrar o aplicativo ou continuar usando os
atalhos do próprio ambiente.

O macOS exige permissão de Acessibilidade/Monitoramento de Entrada para que o
`pynput` receba teclas globais. A mensagem de inicialização lembra o usuário
disso.
"""

import os
import sys
import threading
import time
from collections.abc import Callable
from typing import Any

from .captura_tela import CapturaTela

# Depois de Ctrl+Cmd+S (ou Ctrl+Win+S), esperamos o usuário soltar as teclas
# antes de abrir a ferramenta nativa.
PAUSA_INICIAL_SEGUNDOS = 0.5
TEMPO_MAXIMO_ESPERA_SEGUNDOS = 3.0
TEMPO_MAXIMO_LIBERACAO_PAINEL_SEGUNDOS = 3.0
INTERVALO_VERIFICACAO_TECLAS_SEGUNDOS = 0.05
PAUSA_ANTES_DE_ABRIR_SEGUNDOS = 0.1

# Teclas que o evento entrega como símbolo quando Shift está pressionado.
# O HotKey do pynput é montado com o caractere base; no macOS, por exemplo,
# Ctrl+Cmd+Shift+4 chega como `$` no evento. Normalizamos de volta para `4`.
CARACTERES_COM_SHIFT = {
    "!": "1",
    "@": "2",
    "#": "3",
    "$": "4",
    "%": "5",
    "^": "6",
    "&": "7",
    "*": "8",
    "(": "9",
    ")": "0",
    "_": "-",
    "+": "=",
    "{": "[",
    "}": "]",
    "|": "\\",
    ":": ";",
    '"': "'",
    "<": ",",
    ">": ".",
    "?": "/",
    "~": "`",
}


def descricoes_atalhos() -> tuple[tuple[str, str], ...]:
    """Descrições exibidas no painel, de acordo com o sistema atual."""
    if sys.platform == "darwin":
        return (
            ("Abrir ou fechar este painel", "Cmd + Shift + P"),
            ("Capturar para o clipboard", "Ctrl + Cmd + Shift + 4"),
            ("Recortar pelo app", "Ctrl + Cmd + S"),
        )

    if sys.platform.startswith("linux"):
        return (
            ("Abrir ou fechar este painel", "Alt + P"),
            ("Capturar", "Print Screen"),
            ("Recortar pelo app", "Ctrl + Alt + S"),
        )

    return (
        ("Abrir ou fechar este painel", "Alt + P"),
        ("Capturar", "Print Screen"),
        ("Recortar", "Win + Shift + S"),
        ("Recortar pelo app", "Ctrl + Win + S"),
    )


class Atalhos:
    """Registra os atalhos globais e avisa quando uma captura começa.

    `ao_armar` e `ao_abrir_painel` são funções recebidas no construtor (os
    callbacks). Assim, esta classe não precisa conhecer o `MonitorCapturas`
    nem o painel: ela apenas avisa "um atalho foi pressionado".

    No macOS, o painel usa Cmd+Shift+P em vez de Alt+P porque Option+P pode
    produzir o caractere "π" e impedir a comparação do atalho.
    """

    def __init__(
        self,
        ao_armar: Callable[[str], None],
        ao_abrir_painel: Callable[[], None],
    ) -> None:
        self._ao_armar = ao_armar
        self._ao_abrir_painel = ao_abrir_painel
        self._captura_tela = CapturaTela()
        self._painel_disparado = False

        self._keyboard: Any | None = None
        self._listener: Any | None = None
        self._hotkeys: list[Any] = []
        self._pressionadas: set[Any] = set()
        self._lock_pressionadas = threading.Lock()

    def registrar(self) -> None:
        """Registra os atalhos globais e inicia o listener do pynput."""
        try:
            from pynput import keyboard
        except ImportError as erro:
            print(
                "[OCR] pynput não instalado; os atalhos globais ficarão "
                f"indisponíveis: {erro}"
            )
            self._ao_abrir_painel()
            return

        self._keyboard = keyboard
        try:
            self._hotkeys = self._criar_hotkeys(keyboard)
            self._listener = keyboard.Listener(
                on_press=self._ao_pressionar,
                on_release=self._ao_soltar,
                suppress=False,
            )
            self._listener.start()
        except Exception as erro:
            # Isola a falha do backend externo. Sem atalhos, o painel ainda
            # permite encerrar o app e alterar as preferências.
            print(f"[OCR] Não foi possível registrar os atalhos globais: {erro}")
            self._ao_abrir_painel()
            self.parar()
            return

        if sys.platform == "darwin":
            print(
                "[OCR] No macOS, autorize o app em Acessibilidade e "
                "Monitoramento de Entrada para os atalhos globais funcionarem."
            )

        if sys.platform.startswith("linux") and self._wayland():
            print(
                "[OCR] Wayland detectado: atalhos globais podem não funcionar. "
                "Use o atalho do seu ambiente ou o painel aberto agora."
            )
            self._ao_abrir_painel()

    def parar(self) -> None:
        """Encerra o listener; chamado quando o aplicativo termina."""
        listener = self._listener
        self._listener = None
        if listener is None:
            return

        try:
            listener.stop()
        except Exception as erro:
            # O listener é externo; uma falha ao parar não deve impedir o
            # encerramento do processo.
            print(f"[OCR] Falha ao encerrar o listener de atalhos: {erro}")

    def _criar_hotkeys(self, keyboard: Any) -> list[Any]:
        """Monta os atalhos específicos de cada sistema."""
        if sys.platform == "darwin":
            return [
                keyboard.HotKey(
                    keyboard.HotKey.parse("<ctrl>+<cmd>+<shift>+4"),
                    lambda: self._ao_armar("Ctrl+Cmd+Shift+4"),
                ),
                keyboard.HotKey(
                    keyboard.HotKey.parse("<ctrl>+<cmd>+s"),
                    lambda: self._recortar_pelo_app("Ctrl+Cmd+S"),
                ),
                keyboard.HotKey(
                    keyboard.HotKey.parse("<cmd>+<shift>+p"),
                    self._abrir_painel,
                ),
            ]

        if sys.platform.startswith("linux"):
            return [
                keyboard.HotKey(
                    [keyboard.Key.print_screen],
                    lambda: self._ao_armar("Print Screen"),
                ),
                keyboard.HotKey(
                    keyboard.HotKey.parse("<ctrl>+<alt>+s"),
                    lambda: self._recortar_pelo_app("Ctrl+Alt+S"),
                ),
                keyboard.HotKey(
                    keyboard.HotKey.parse("<alt>+p"),
                    self._abrir_painel,
                ),
            ]

        return [
            keyboard.HotKey(
                [keyboard.Key.print_screen],
                lambda: self._ao_armar("Print Screen"),
            ),
            keyboard.HotKey(
                keyboard.HotKey.parse("<cmd>+<shift>+s"),
                lambda: self._ao_armar("Win+Shift+S"),
            ),
            keyboard.HotKey(
                keyboard.HotKey.parse("<ctrl>+<cmd>+s"),
                lambda: self._recortar_pelo_app("Ctrl+Win+S"),
            ),
            keyboard.HotKey(
                keyboard.HotKey.parse("<alt>+p"),
                self._abrir_painel,
            ),
        ]

    def _ao_pressionar(self, tecla: Any) -> None:
        with self._lock_pressionadas:
            self._pressionadas.add(tecla)

        normalizada = self._normalizar_tecla(tecla)
        for atalho in self._hotkeys:
            atalho.press(normalizada)

    def _ao_soltar(self, tecla: Any) -> None:
        normalizada = self._normalizar_tecla(tecla)
        for atalho in self._hotkeys:
            atalho.release(normalizada)

        with self._lock_pressionadas:
            self._pressionadas.discard(tecla)

    def _normalizar_tecla(self, tecla: Any) -> Any:
        """Usa a forma canônica do listener (minúsculas e modificadores).

        O `HotKey.parse` cria `Key.alt`/`Key.ctrl`, mas o listener entrega
        `Key.alt_l`/`Key.ctrl_l`. Também converte Shift+S em `S` e Shift+4
        em `$`; o `Listener.canonical` desfaz essas diferenças. Print Screen
        é preservado porque o pynput o representa como uma tecla especial.
        """
        if self._keyboard is None:
            return tecla

        print_screen = getattr(self._keyboard.Key, "print_screen", None)
        if print_screen is not None and tecla == print_screen:
            return tecla

        if self._listener is not None:
            try:
                return self._normalizar_caractere(
                    self._listener.canonical(tecla)
                )
            except (AttributeError, ValueError):
                pass

        return self._normalizar_caractere(tecla)

    @staticmethod
    def _normalizar_caractere(tecla: Any) -> Any:
        """Converte símbolos de Shift no caractere base usado pelo HotKey."""
        caractere = getattr(tecla, "char", None)
        if not caractere or caractere not in CARACTERES_COM_SHIFT:
            return tecla

        classe = getattr(tecla, "__class__", None)
        if classe is not None and hasattr(classe, "from_char"):
            return classe.from_char(CARACTERES_COM_SHIFT[caractere])
        return tecla

    def _abrir_painel(self) -> None:
        """Abre o painel uma vez por pressão, sem repetir ao segurar a tecla."""
        if self._painel_disparado:
            return

        self._painel_disparado = True
        self._ao_abrir_painel()

        threading.Thread(
            target=self._liberar_painel,
            daemon=True,
            name="liberar-atalho-painel",
        ).start()

    def _liberar_painel(self) -> None:
        """Libera o atalho do painel somente depois que as teclas forem soltas."""
        limite = time.monotonic() + TEMPO_MAXIMO_LIBERACAO_PAINEL_SEGUNDOS
        try:
            while time.monotonic() < limite:
                if not self._modificador_pressionado():
                    break
                time.sleep(INTERVALO_VERIFICACAO_TECLAS_SEGUNDOS)
        finally:
            self._painel_disparado = False

    def _recortar_pelo_app(self, origem: str) -> None:
        self._ao_armar(origem)

        # O callback do teclado deve terminar rápido. A espera pela soltura
        # das teclas e a ferramenta interativa rodam em outra thread.
        threading.Thread(
            target=self._abrir_ferramenta_recorte,
            daemon=True,
            name="abrir-ferramenta-recorte",
        ).start()

    def _abrir_ferramenta_recorte(self) -> None:
        """Abre a ferramenta nativa depois que o usuário solta as teclas."""
        time.sleep(PAUSA_INICIAL_SEGUNDOS)

        limite = time.monotonic() + TEMPO_MAXIMO_ESPERA_SEGUNDOS
        while time.monotonic() < limite:
            if not self._modificador_pressionado():
                break
            time.sleep(INTERVALO_VERIFICACAO_TECLAS_SEGUNDOS)

        time.sleep(PAUSA_ANTES_DE_ABRIR_SEGUNDOS)
        try:
            self._captura_tela.abrir_ferramenta_recorte()
        except Exception as erro:
            # Isola falhas de ferramentas externas de captura; a captura já
            # está armada e o usuário ainda pode usar o recorte do sistema.
            print(f"[OCR] Não foi possível abrir a ferramenta de recorte: {erro}")

    def _modificador_pressionado(self) -> bool:
        """Indica se alguma tecla modificadora ainda está pressionada."""
        nomes = {
            "alt",
            "alt_l",
            "alt_r",
            "ctrl",
            "ctrl_l",
            "ctrl_r",
            "cmd",
            "cmd_l",
            "cmd_r",
            "shift",
            "shift_l",
            "shift_r",
        }
        with self._lock_pressionadas:
            teclas = tuple(self._pressionadas)

        return any(getattr(tecla, "name", None) in nomes for tecla in teclas)

    @staticmethod
    def _wayland() -> bool:
        return bool(
            "WAYLAND_DISPLAY" in os.environ
            or os.environ.get("XDG_SESSION_TYPE") == "wayland"
        )
