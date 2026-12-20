"""Caminhos de recursos e de dados do aplicativo.

O código-fonte roda a partir do projeto, mas o executável gerado pelo
PyInstaller roda a partir de outra pasta e pode estar instalado em um diretório
somente leitura. Este módulo centraliza essas diferenças para que os outros
módulos não precisem conhecer `sys.frozen`, `sys._MEIPASS`, `APPDATA` ou
`XDG_DATA_HOME`.

No Windows, as pastas continuam iguais às versões anteriores. No macOS e no
Linux, `platformdirs` escolhe os diretórios nativos de dados e de log.
"""

import os
import sys
from pathlib import Path

import platformdirs

from .configuracao import PASTA_PREFERENCIAS, PASTA_RESULTADOS


def esta_empacotado() -> bool:
    """Indica se o código está rodando dentro de um executável PyInstaller."""
    return bool(getattr(sys, "frozen", False))


def pasta_recursos() -> Path:
    """Pasta dos arquivos somente leitura incluídos no pacote.

    No código-fonte é a pasta do pacote `ocr_captura/`. No executável é a
    pasta `_internal` criada pelo PyInstaller (ou a pasta temporária, no modo
    `--onefile`).
    """
    if esta_empacotado():
        base = getattr(sys, "_MEIPASS", None)
        if base is not None:
            return Path(base)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _nome_executavel_tesseract() -> str:
    """Nome do binário do Tesseract no sistema atual."""
    return "tesseract.exe" if sys.platform == "win32" else "tesseract"


def pasta_tesseract_embutido() -> Path | None:
    """Devolve o executável do Tesseract incluído no pacote, se existir.

    Também aponta `TESSDATA_PREFIX` para a pasta `tessdata` embutida. O
    Tesseract aceita a pasta pai ou a própria pasta `tessdata`, mas apontar
    para a própria pasta evita que `--list-langs` devolva nomes como
    `tessdata/eng`, que não batem com `IDIOMAS_TESSERACT`.
    """
    if not esta_empacotado():
        return None

    base = pasta_recursos() / "tesseract"
    executavel = base / _nome_executavel_tesseract()
    if not executavel.is_file():
        return None

    if sys.platform != "win32" and not os.access(executavel, os.X_OK):
        print(
            "[OCR] O Tesseract embutido não tem permissão de execução: "
            f"{executavel}"
        )
        return None

    tessdata = base / "tessdata"
    if tessdata.is_dir():
        os.environ["TESSDATA_PREFIX"] = str(tessdata)

    # No macOS e no Linux, o binário do Tesseract pode depender de
    # bibliotecas compartilhadas copiadas ao lado dele pelo script de build.
    # O Windows encontra DLLs na pasta do executável automaticamente, mas
    # POSIX usa o loader do sistema.
    if sys.platform != "win32":
        variavel = (
            "DYLD_LIBRARY_PATH"
            if sys.platform == "darwin"
            else "LD_LIBRARY_PATH"
        )
        diretorio = str(base)
        atual = os.environ.get(variavel, "")
        partes = [
            parte
            for parte in atual.split(os.pathsep)
            if parte and parte != diretorio
        ]
        os.environ[variavel] = os.pathsep.join([diretorio, *partes])

    return executavel


def pasta_dados_usuario() -> Path:
    """Pasta de dados do usuário, fora da pasta de instalação.

    No Windows continua sendo `%APPDATA%\\OCR Capturas`. No macOS,
    `platformdirs` devolve `~/Library/Application Support/OCR Capturas`; no
    Linux, `$XDG_DATA_HOME/OCR Capturas` (normalmente
    `~/.local/share/OCR Capturas`).
    """
    try:
        base = platformdirs.user_data_dir(
            PASTA_PREFERENCIAS,
            appauthor=False,
            roaming=True,
        )
    except OSError:
        # Ambiente mínimo, sem variáveis de perfil: o fallback antigo mantém
        # o aplicativo utilizável em vez de impedir a inicialização.
        base = str(Path.home() / ".ocr_capturas")

    return Path(base)


def pasta_resultados() -> Path:
    """Pasta onde o histórico de OCR é gravado.

    No código-fonte fica na raiz do projeto, independentemente do diretório
    de onde `python app.py` foi chamado. No executável fica na pasta de dados
    do usuário, porque a pasta de instalação pode ser somente leitura.
    """
    if not esta_empacotado():
        return Path(__file__).resolve().parent.parent / PASTA_RESULTADOS
    return pasta_dados_usuario() / PASTA_RESULTADOS


def arquivo_log() -> Path:
    """Arquivo de log usado quando o executável não tem console.

    No Windows preserva `%LOCALAPPDATA%\\OCR Capturas\\ocr.log`. No macOS e
    no Linux usa o diretório de log nativo indicado pelo `platformdirs`.
    """
    if sys.platform == "win32":
        base_local = os.environ.get("LOCALAPPDATA")
        if base_local:
            return Path(base_local) / PASTA_PREFERENCIAS / "ocr.log"

    try:
        base = platformdirs.user_log_dir(PASTA_PREFERENCIAS, appauthor=False)
    except OSError:
        base = str(pasta_dados_usuario())

    return Path(base) / "ocr.log"
