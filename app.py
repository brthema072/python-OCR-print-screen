"""OCR de capturas de tela para Windows, macOS e Linux.

Atalhos (variam por sistema):

    Windows: Print Screen, Win+Shift+S, Ctrl+Win+S, Alt+P
    macOS:   Ctrl+Cmd+Shift+4, Ctrl+Cmd+S, Cmd+Shift+P
    Linux:   Print Screen, Ctrl+Alt+S, Alt+P

Depois que a imagem chega à área de transferência, o texto é reconhecido
pelo Tesseract, exibido no console (ou no arquivo de log do executável) e
publicado conforme as preferências do painel.

Uso:
    python app.py            # inicia em segundo plano
    python app.py --painel   # abre o painel ao iniciar

Se o aplicativo já estiver aberto, executá-lo novamente pede à instância
ativa que mostre o painel, em vez de iniciar uma segunda cópia.

Este arquivo é só o ponto de entrada. A implementação está no pacote
`ocr_captura/`; veja `GUIA_PYTHON.md` para um passeio pelo código.
"""

import os
import sys
import threading

from ocr_captura.area_transferencia import AreaTransferencia
from ocr_captura.caminhos import arquivo_log, esta_empacotado
from ocr_captura.captura import MonitorCapturas
from ocr_captura.instancia import InstanciaUnica, avisar_instancia_existente
from ocr_captura.ocr import MotorOcr, OcrIndisponivelError
from ocr_captura.preferencias import GerenciadorPreferencias


class _SaidaDupla:
    """Escreve ao mesmo tempo no stream original e no arquivo de log."""

    def __init__(self, original: object, log: object) -> None:
        self._original = original
        self._log = log

    def write(self, texto: str) -> int:
        try:
            self._original.write(texto)  # type: ignore[attr-defined]
        except (OSError, ValueError):
            pass
        try:
            return self._log.write(texto)  # type: ignore[attr-defined,no-any-return]
        except (OSError, ValueError):
            # O arquivo de log pode ficar indisponível (disco cheio, permissão
            # removida). O app continua; perder uma linha de diagnóstico não
            # deve encerrar o processo.
            return len(texto)

    def flush(self) -> None:
        for stream in (self._original, self._log):
            try:
                stream.flush()  # type: ignore[attr-defined]
            except (OSError, ValueError):
                pass

    def __getattr__(self, nome: str) -> object:
        return getattr(self._original, nome)


def _configurar_saida() -> None:
    """Garante um destino para `print` no executável sem console.

    O PyInstaller com `--windowed` não cria console e deixa `sys.stdout` e
    `sys.stderr` como `None`. No macOS e no Linux, eles podem existir, mas
    apontar para um terminal que não está visível. Por isso, no executável,
    duplicamos a saída para o log quando os streams existem e substituímos
    os que estiverem ausentes. Se o log não puder ser criado, descartamos a
    saída em vez de derrubar o aplicativo.
    """
    precisa_log = esta_empacotado() or sys.stdout is None or sys.stderr is None
    if not precisa_log:
        return

    try:
        caminho = arquivo_log()
        caminho.parent.mkdir(parents=True, exist_ok=True)
        saida = caminho.open("a", encoding="utf-8", buffering=1)
    except OSError:
        # Falha externa (permissão, disco cheio): o app deve continuar sem
        # console em vez de morrer no primeiro print.
        saida = open(os.devnull, "w", encoding="utf-8")

    if sys.stdout is None:
        sys.stdout = saida
    elif esta_empacotado():
        sys.stdout = _SaidaDupla(sys.stdout, saida)  # type: ignore[assignment]

    if sys.stderr is None:
        sys.stderr = saida
    elif esta_empacotado():
        sys.stderr = _SaidaDupla(sys.stderr, saida)  # type: ignore[assignment]


def _executar(instancia: InstanciaUnica) -> int:
    """Monta as peças do app e roda a interface até o encerramento."""
    try:
        import tkinter as tk

        from ocr_captura.painel import PainelLateral
    except ImportError as erro:
        print(
            "[OCR] Tkinter não está disponível. No Linux, instale python3-tk; "
            "no macOS, use o Python da python.org ou instale python-tk. "
            f"Detalhe: {erro}",
            file=sys.stderr,
        )
        return 1

    try:
        motor = MotorOcr()
    except OcrIndisponivelError as erro:
        print(f"[OCR] {erro}", file=sys.stderr)
        return 1

    area = AreaTransferencia()
    preferencias = GerenciadorPreferencias()
    painel = PainelLateral(preferencias)

    # Uma segunda execução do app grava um pedido na pasta do usuário. A
    # instância ativa observa esse pedido e mostra o painel, sem que o outro
    # processo toque no Tkinter.
    instancia.iniciar_atendimento(painel.abrir)

    monitor = MonitorCapturas(motor, area, preferencias, painel.alternar)

    # O Tkinter precisa rodar na thread principal. O monitor de capturas fica
    # em uma thread daemon e o painel recebe os pedidos por uma fila.
    thread_monitor = threading.Thread(
        target=monitor.executar,
        daemon=True,
        name="monitor-capturas",
    )
    thread_monitor.start()

    # O atalho do menu Iniciar usa --painel para que o usuário veja que o app
    # abriu. O início automático usa o modo silencioso.
    if "--painel" in sys.argv[1:]:
        painel.alternar()

    try:
        painel.executar()
    except KeyboardInterrupt:
        print("\n[OCR] Encerrando...")
    except tk.TclError as erro:
        print(
            "[OCR] Não foi possível abrir a interface gráfica. "
            f"Verifique o display e o Tkinter: {erro}",
            file=sys.stderr,
        )
        return 1
    finally:
        monitor.parar()
        thread_monitor.join(timeout=1.0)

    print("[OCR] Aplicativo encerrado.")
    return 0


def main() -> int:
    """Inicia o aplicativo e devolve o código de saída do processo."""
    _configurar_saida()

    instancia = InstanciaUnica()
    if not instancia.adquirir():
        if instancia.solicitar_abertura_painel():
            print("[OCR] Painel da instância em execução solicitado.")
        else:
            avisar_instancia_existente()
        return 0

    try:
        return _executar(instancia)
    finally:
        instancia.liberar()


if __name__ == "__main__":
    raise SystemExit(main())
