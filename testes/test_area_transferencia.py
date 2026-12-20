"""Testes das partes puras da área de transferência."""

from pathlib import Path

from PIL import Image

from ocr_captura import area_transferencia
from ocr_captura.area_transferencia import (
    AreaTransferencia,
    _BackendClipboard,
    _BackendIndisponivel,
    _BackendMac,
    _interpretar_uris,
)


def test_interpretar_uris_remove_codificacao_e_ignora_comentarios() -> None:
    dados = (
        b"file:///tmp/primeira.png\n"
        b"# comentario\n"
        b"file:///tmp/segunda%20imagem.jpg\n"
        b"\n"
    )

    assert _interpretar_uris(dados) == [
        "/tmp/primeira.png",
        "/tmp/segunda imagem.jpg",
    ]


def test_interpretar_uris_devolve_none_quando_nao_ha_arquivo() -> None:
    assert _interpretar_uris(b"# apenas comentario\n") is None


def test_ler_primeira_imagem_abre_arquivo_rgb(tmp_path: Path) -> None:
    caminho = tmp_path / "captura.png"
    Image.new("RGBA", (4, 4), (255, 0, 0, 128)).save(caminho)

    imagem = AreaTransferencia._ler_primeira_imagem(
        [str(tmp_path / "nao-existe.png"), str(caminho)]
    )

    assert imagem is not None
    assert imagem.mode == "RGB"
    assert imagem.size == (4, 4)


def test_backend_indisponivel_nao_quebra_o_contrato() -> None:
    backend = _BackendIndisponivel()

    assert backend.sequencia() == 0
    assert backend.obter_dados() is None


class _PasteboardQueFalha:
    """Simula uma chamada do PyObjC que lança `objc.error`."""

    @staticmethod
    def generalPasteboard():
        raise RuntimeError("objc.error simulado")


class _AppKitFalso:
    NSPasteboard = _PasteboardQueFalha


def test_backend_mac_isola_erro_do_pyobjc() -> None:
    backend = _BackendMac.__new__(_BackendMac)
    backend._appkit = _AppKitFalso
    backend._aviso_lido = False

    assert backend._obter_dados_uma_vez() is None


class _BackendComFalhaExterna(_BackendClipboard):
    def __init__(self) -> None:
        self.tentativas = 0

    def _obter_dados_uma_vez(self):
        self.tentativas += 1
        raise RuntimeError("falha externa simulada")


def test_obter_dados_tenta_de_novo_erro_externo(monkeypatch) -> None:
    monkeypatch.setattr(area_transferencia, "INTERVALO_TENTATIVA_SEGUNDOS", 0)
    backend = _BackendComFalhaExterna()

    assert backend.obter_dados() is None
    assert backend.tentativas == area_transferencia.TENTATIVAS_CLIPBOARD
