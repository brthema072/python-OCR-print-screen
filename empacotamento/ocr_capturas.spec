# -*- mode: python ; coding: utf-8 -*-
"""Configuração do PyInstaller para Windows, macOS e Linux.

O script de build prepara `build/tesseract` antes de chamar este arquivo.
Copiamos o Tesseract inteiro como uma árvore de dados, fora do `Analysis`: ele
é um programa externo chamado pelo `pytesseract`, não uma biblioteca Python.
Se suas DLLs/dylibs passassem pelo `Analysis`, o PyInstaller as analisaria,
copiaria dependências duplicadas para a raiz do pacote (podendo trocar, por
exemplo, o `libffi` do Python) e, no macOS, reescreveria os caminhos que o
script de build já ajustou. Como dados puros, os arquivos chegam intactos ao
pacote e o BUNDLE os coloca em `Contents/Resources/tesseract`, com o link em
`Contents/Frameworks/tesseract`.
"""

import os
import sys
from pathlib import Path

RAIZ = Path(SPECPATH).resolve().parent
TESSERACT = RAIZ / "build" / "tesseract"
VERSAO_INFO = RAIZ / "build" / "version_info.txt"
SISTEMA = sys.platform
VERSAO = os.environ.get("OCR_CAPTURAS_VERSAO", "1.0.0")

EXECUTAVEL_TESSERACT = TESSERACT / (
    "tesseract.exe" if SISTEMA == "win32" else "tesseract"
)

if not EXECUTAVEL_TESSERACT.is_file():
    raise SystemExit(
        "Tesseract não preparado em build/tesseract. "
        "Execute o script de build da sua plataforma em vez de chamar o "
        "PyInstaller direto."
    )

if SISTEMA == "win32" and not VERSAO_INFO.is_file():
    raise SystemExit(
        "Versão não preparada em build/version_info.txt. "
        "Execute empacotamento/build.ps1 em vez de chamar o PyInstaller direto."
    )

if SISTEMA == "win32":
    hiddenimports = [
        "pynput.keyboard._win32",
        "pynput.mouse._win32",
        "pynput._util.win32",
    ]
    icone = RAIZ / "empacotamento" / "ocr_capturas.ico"
elif SISTEMA == "darwin":
    hiddenimports = [
        "pynput.keyboard._darwin",
        "pynput.mouse._darwin",
        "pynput._util.darwin",
    ]
    icone = RAIZ / "empacotamento" / "ocr_capturas.icns"
else:
    hiddenimports = [
        "pynput.keyboard._xorg",
        "pynput.mouse._xorg",
        "pynput._util.xorg",
    ]
    icone = RAIZ / "empacotamento" / "ocr_capturas.png"

a = Analysis(
    [str(RAIZ / "app.py")],
    pathex=[str(RAIZ)],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

tesseract = Tree(str(TESSERACT), prefix="tesseract")

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OCR-Capturas",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    contents_directory="_internal",
    icon=(
        str(icone)
        if SISTEMA in ("win32", "darwin") and icone.exists()
        else None
    ),
    version=str(VERSAO_INFO) if SISTEMA == "win32" else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    tesseract,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="OCR-Capturas",
)

if SISTEMA == "darwin":
    app = BUNDLE(
        coll,
        name="OCR-Capturas.app",
        icon=str(icone) if icone.exists() else None,
        bundle_identifier="com.ocrcapturas.app",
        info_plist={
            "CFBundleName": "OCR de Capturas",
            "CFBundleDisplayName": "OCR de Capturas",
            "CFBundleShortVersionString": VERSAO,
            "CFBundleVersion": VERSAO,
            "LSUIElement": True,
            "NSHighResolutionCapable": True,
            "NSHumanReadableCopyright": "OCR de Capturas",
            "NSInputMonitoringUsageDescription": (
                "O OCR de Capturas usa os atalhos globais para abrir o "
                "painel e iniciar a captura de tela."
            ),
        },
    )
