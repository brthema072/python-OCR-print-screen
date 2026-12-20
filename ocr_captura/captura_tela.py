"""Abertura da ferramenta nativa de recorte em cada sistema.

O Windows usa `pynput` para enviar Win+Shift+S. O macOS usa o comando
`screencapture -i -c`, que já copia a seleção para o clipboard. No Linux,
tentamos ferramentas comuns do ambiente (GNOME, KDE, Xfce, wlroots e X11) e
avisamos quando nenhuma está instalada.

A função pode bloquear enquanto o usuário escolhe a área. Por isso ela é
chamada em uma thread daemon por `Atalhos`, nunca no callback do teclado.
"""

import os
import shutil
import subprocess
import sys


class CapturaTela:
    """Abre a ferramenta de recorte apropriada para o sistema atual."""

    def abrir_ferramenta_recorte(self) -> None:
        """Abre a interface de recorte; levanta RuntimeError se não for possível."""
        if sys.platform == "win32":
            self._windows()
            return
        if sys.platform == "darwin":
            self._macos()
            return
        if sys.platform.startswith("linux"):
            self._linux()
            return

        raise RuntimeError("recorte de tela não implementado neste sistema")

    @staticmethod
    def _windows() -> None:
        """Envia Win+Shift+S usando o controlador do pynput."""
        try:
            from pynput.keyboard import Controller, Key
        except ImportError as erro:
            raise RuntimeError(
                "pynput não está instalado; não é possível abrir o recorte"
            ) from erro

        controlador = Controller()
        try:
            controlador.press(Key.cmd)
            controlador.press(Key.shift)
            controlador.press("s")
        finally:
            controlador.release("s")
            controlador.release(Key.shift)
            controlador.release(Key.cmd)

    @staticmethod
    def _macos() -> None:
        """Abre o recorte interativo do macOS já copiando para o clipboard."""
        try:
            subprocess.run(
                ["screencapture", "-i", "-c"],
                check=False,
            )
        except OSError as erro:
            raise RuntimeError(
                f"não foi possível executar screencapture: {erro}"
            ) from erro

    def _linux(self) -> None:
        """Tenta as ferramentas de recorte mais comuns do Linux."""
        if self._wayland() and self._tem_comandos(
            "grim",
            "slurp",
            "wl-copy",
        ):
            self._grim_wl_copy()
            return

        candidatos = [
            ("gnome-screenshot", ["gnome-screenshot", "-a", "-c"]),
            ("spectacle", ["spectacle", "-r", "-c"]),
            ("xfce4-screenshooter", ["xfce4-screenshooter", "-r", "-c"]),
        ]
        for nome, comando in candidatos:
            if shutil.which(nome):
                self._executar_interativo(comando)
                return

        if shutil.which("maim") and shutil.which("xclip"):
            self._maim_xclip()
            return

        if self._tem_comandos("grim", "slurp", "wl-copy"):
            self._grim_wl_copy()
            return

        raise RuntimeError(
            "nenhuma ferramenta de recorte encontrada. Instale "
            "gnome-screenshot, spectacle, xfce4-screenshooter, maim+xclip "
            "ou grim+slurp+wl-clipboard."
        )

    @staticmethod
    def _wayland() -> bool:
        return bool(
            "WAYLAND_DISPLAY" in os.environ
            or os.environ.get("XDG_SESSION_TYPE") == "wayland"
        )

    @staticmethod
    def _tem_comandos(*nomes: str) -> bool:
        return all(shutil.which(nome) for nome in nomes)

    @staticmethod
    def _executar_interativo(comando: list[str]) -> None:
        try:
            subprocess.run(comando, check=False)
        except OSError as erro:
            raise RuntimeError(
                f"não foi possível executar {comando[0]}: {erro}"
            ) from erro

    @staticmethod
    def _grim_wl_copy() -> None:
        try:
            geometria = subprocess.run(
                ["slurp"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            if not geometria:
                return

            imagem = subprocess.run(
                ["grim", "-g", geometria, "-"],
                capture_output=True,
                check=True,
            ).stdout
            subprocess.run(
                ["wl-copy", "--type", "image/png"],
                input=imagem,
                check=True,
            )
        except (OSError, subprocess.SubprocessError) as erro:
            raise RuntimeError(
                f"não foi possível capturar com grim/slurp: {erro}"
            ) from erro

    @staticmethod
    def _maim_xclip() -> None:
        try:
            imagem = subprocess.run(
                ["maim", "-s", "-u"],
                capture_output=True,
                check=True,
            ).stdout
            subprocess.run(
                ["xclip", "-selection", "clipboard", "-t", "image/png"],
                input=imagem,
                check=True,
            )
        except (OSError, subprocess.SubprocessError) as erro:
            raise RuntimeError(
                f"não foi possível capturar com maim/xclip: {erro}"
            ) from erro
