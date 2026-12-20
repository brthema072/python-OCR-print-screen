"""Testes da descoberta do Tesseract por plataforma."""

from pathlib import Path

from ocr_captura.ocr import _candidatos_tesseract


def test_candidatos_macos_incluem_homebrew() -> None:
    caminhos = _candidatos_tesseract("darwin")

    assert Path("/opt/homebrew/bin/tesseract") in caminhos
    assert Path("/usr/local/bin/tesseract") in caminhos
    assert all(caminho.name == "tesseract" for caminho in caminhos)


def test_candidatos_linux_incluem_usr_bin() -> None:
    caminhos = _candidatos_tesseract("linux")

    assert Path("/usr/bin/tesseract") in caminhos
    assert all(caminho.name == "tesseract" for caminho in caminhos)


def test_candidatos_windows_usam_program_files(monkeypatch) -> None:
    monkeypatch.setenv("ProgramFiles", r"C:\Program Files")
    monkeypatch.setenv("ProgramFiles(x86)", r"C:\Program Files (x86)")
    monkeypatch.delenv("LOCALAPPDATA", raising=False)

    caminhos = _candidatos_tesseract("win32")

    assert caminhos == [
        Path(r"C:\Program Files") / "Tesseract-OCR" / "tesseract.exe",
        Path(r"C:\Program Files (x86)") / "Tesseract-OCR" / "tesseract.exe",
    ]
