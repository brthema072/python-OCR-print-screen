"""Testes de persistência das opções do painel."""

import json
from pathlib import Path

from ocr_captura.preferencias import GerenciadorPreferencias


def test_preferencias_padrao_e_persistencia(tmp_path: Path) -> None:
    arquivo = tmp_path / "preferencias.json"
    gerenciador = GerenciadorPreferencias(arquivo)

    atual = gerenciador.definir_ocr_ativo(False)

    assert atual.ocr_ativo is False
    assert json.loads(arquivo.read_text(encoding="utf-8"))["ocr_ativo"] is False

    recarregado = GerenciadorPreferencias(arquivo)
    assert recarregado.atuais().ocr_ativo is False


def test_json_invalido_usa_padroes(tmp_path: Path) -> None:
    arquivo = tmp_path / "preferencias.json"
    arquivo.write_text("{nao e json", encoding="utf-8")

    gerenciador = GerenciadorPreferencias(arquivo)

    assert isinstance(gerenciador.atuais().ocr_ativo, bool)
