"""Testes das decisões de caminho por plataforma."""

import os
from pathlib import Path

import platformdirs

from ocr_captura import caminhos
from ocr_captura.configuracao import PASTA_PREFERENCIAS, PASTA_RESULTADOS


def test_resultados_do_codigo_fonte_ficam_na_raiz_do_projeto() -> None:
    raiz = Path(caminhos.__file__).resolve().parent.parent

    assert caminhos.pasta_resultados() == raiz / PASTA_RESULTADOS


def test_dados_do_usuario_usam_platformdirs(monkeypatch, tmp_path: Path) -> None:
    destino = tmp_path / "dados"

    def falso_user_data_dir(*args, **kwargs):
        assert args[0] == PASTA_PREFERENCIAS
        assert kwargs["roaming"] is True
        return str(destino)

    monkeypatch.setattr(platformdirs, "user_data_dir", falso_user_data_dir)

    assert caminhos.pasta_dados_usuario() == destino


def test_log_windows_preserva_localappdata(monkeypatch, tmp_path: Path) -> None:
    if os.name != "nt":
        return

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    assert caminhos.arquivo_log() == (
        tmp_path / PASTA_PREFERENCIAS / "ocr.log"
    )


def test_tesseract_embutido_usa_nome_da_plataforma(
    monkeypatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(caminhos, "esta_empacotado", lambda: True)
    monkeypatch.setattr(caminhos, "pasta_recursos", lambda: tmp_path)

    pasta = tmp_path / "tesseract"
    pasta.mkdir()
    (pasta / "tessdata").mkdir()
    binario = pasta / caminhos._nome_executavel_tesseract()
    binario.write_bytes(b"")
    monkeypatch.setattr(caminhos.os, "access", lambda *args: True)

    resultado = caminhos.pasta_tesseract_embutido()

    assert resultado == binario
    assert os.environ["TESSDATA_PREFIX"] == str(pasta / "tessdata")
