"""Testes do fluxo de processamento sem clipboard ou OCR reais."""

from pathlib import Path

from PIL import Image

from ocr_captura import captura
from ocr_captura.captura import MonitorCapturas
from ocr_captura.preferencias import Preferencias


class AtalhosFake:
    """Backend mínimo para o construtor de MonitorCapturas."""

    def __init__(self, ao_armar, ao_abrir_painel) -> None:
        self.ao_armar = ao_armar
        self.ao_abrir_painel = ao_abrir_painel
        self.registrado = False
        self.parado = False

    def registrar(self) -> None:
        self.registrado = True

    def parar(self) -> None:
        self.parado = True


class MotorFake:
    def __init__(self) -> None:
        self.reconhecidas: list[Image.Image] = []

    def reconhecer(self, imagem: Image.Image) -> str:
        self.reconhecidas.append(imagem)
        return "texto reconhecido"


class AreaFake:
    def __init__(self) -> None:
        self.sequencias = 0
        self.copias: list[str] = []

    def sequencia(self) -> int:
        self.sequencias += 1
        return 0

    def ler_imagem(self):
        return None

    def copiar_texto(self, texto: str) -> bool:
        self.copias.append(texto)
        return True


class PreferenciasFake:
    def __init__(self, preferencias: Preferencias) -> None:
        self._preferencias = preferencias

    def atuais(self) -> Preferencias:
        return self._preferencias


def criar_monitor(
    preferencias: Preferencias,
    *,
    motor: MotorFake | None = None,
    area: AreaFake | None = None,
) -> tuple[MonitorCapturas, MotorFake, AreaFake]:
    motor = motor or MotorFake()
    area = area or AreaFake()
    monitor = MonitorCapturas(
        motor,
        area,  # type: ignore[arg-type]
        PreferenciasFake(preferencias),  # type: ignore[arg-type]
        lambda: None,
        criar_atalhos=AtalhosFake,
    )
    return monitor, motor, area


def test_armar_com_ocr_desligado_nao_le_clipboard() -> None:
    monitor, _, area = criar_monitor(
        Preferencias(ocr_ativo=False, copiar_texto=True, salvar_resultado=True)
    )

    monitor.armar("teste")

    assert area.sequencias == 0


def test_salvar_e_copiar_sao_independentes(
    monkeypatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(captura, "pasta_resultados", lambda: tmp_path)
    monitor, motor, area = criar_monitor(
        Preferencias(ocr_ativo=True, copiar_texto=False, salvar_resultado=True)
    )

    monitor._processar(Image.new("RGB", (2, 2)))

    arquivos = list(tmp_path.glob("*.txt"))
    assert len(arquivos) == 1
    assert arquivos[0].read_text(encoding="utf-8") == "texto reconhecido"
    assert area.copias == []
    assert len(motor.reconhecidas) == 1


def test_sem_salvar_nao_cria_arquivo(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(captura, "pasta_resultados", lambda: tmp_path)
    monitor, _, area = criar_monitor(
        Preferencias(ocr_ativo=True, copiar_texto=True, salvar_resultado=False)
    )

    monitor._processar(Image.new("RGB", (2, 2)))

    assert not list(tmp_path.glob("*.txt"))
    assert area.copias == ["texto reconhecido"]


def test_ocr_desligado_durante_captura_nao_chama_motor() -> None:
    monitor, motor, _ = criar_monitor(
        Preferencias(ocr_ativo=False, copiar_texto=True, salvar_resultado=True)
    )

    monitor._processar(Image.new("RGB", (2, 2)))

    assert motor.reconhecidas == []
