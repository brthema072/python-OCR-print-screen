"""Testes do canal de pedido usado para reabrir o painel."""

import threading
from pathlib import Path

from ocr_captura.instancia import _CanalPedido


def test_solicitar_grava_pedido_atomico(tmp_path: Path) -> None:
    caminho = tmp_path / "dados" / "pedido"
    canal = _CanalPedido(caminho)

    assert canal.solicitar() is True
    assert caminho.read_text(encoding="utf-8") == "abrir_painel"

    canal.parar()

    assert not caminho.exists()
    assert not list(caminho.parent.glob("*.tmp"))


def test_canal_avisa_quando_recebe_pedido(tmp_path: Path) -> None:
    caminho = tmp_path / "pedido"
    canal = _CanalPedido(caminho, intervalo=0.01)
    recebido = threading.Event()

    canal.iniciar(recebido.set)
    try:
        assert canal.solicitar() is True
        assert recebido.wait(2.0)
        assert not caminho.exists()
    finally:
        canal.parar()


def test_parar_remove_pedido_que_ainda_nao_foi_lido(tmp_path: Path) -> None:
    caminho = tmp_path / "pedido"
    # Intervalo alto: o pedido deve continuar no disco até `parar()`.
    canal = _CanalPedido(caminho, intervalo=10.0)

    canal.iniciar(lambda: None)
    assert canal.solicitar() is True

    canal.parar()

    assert not caminho.exists()
