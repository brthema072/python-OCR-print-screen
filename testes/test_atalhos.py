"""Testes das descrições de atalho mostradas no painel."""

import sys

from ocr_captura.atalhos import Atalhos, descricoes_atalhos


def test_descricoes_macos(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")

    descricoes = dict(descricoes_atalhos())

    assert descricoes["Abrir ou fechar este painel"] == "Cmd + Shift + P"
    assert "Ctrl + Cmd + Shift + 4" in descricoes.values()


def test_descricoes_linux(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    descricoes = dict(descricoes_atalhos())

    assert descricoes["Abrir ou fechar este painel"] == "Alt + P"
    assert descricoes["Recortar pelo app"] == "Ctrl + Alt + S"


def test_descricoes_windows(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "win32")

    descricoes = dict(descricoes_atalhos())

    assert descricoes["Recortar"] == "Win + Shift + S"
    assert descricoes["Recortar pelo app"] == "Ctrl + Win + S"


class _TeclaFake:
    """Simula o KeyCode do pynput sem depender do backend de teclado."""

    def __init__(self, caractere: str) -> None:
        self.char = caractere

    @classmethod
    def from_char(cls, caractere: str) -> "_TeclaFake":
        return cls(caractere)


def test_simbolo_de_shift_volta_ao_caractere_base() -> None:
    tecla = _TeclaFake("$")

    normalizada = Atalhos._normalizar_caractere(tecla)

    assert normalizada.char == "4"
