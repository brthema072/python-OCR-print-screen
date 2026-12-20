#!/usr/bin/env bash
# Gera a pasta do executável e o AppImage do OCR de Capturas no Linux.
#
# Uso:
#   bash empacotamento/build_linux.sh [versao]
#
# Requisitos: Python 3.10+, Tesseract com os idiomas de IDIOMAS_TESSERACT,
# ldd e appimagetool. O appimagetool pode ser definido em APPIMAGETOOL ou
# colocado em build/appimagetool.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"

VERSAO="${1:-1.0.0}"
if [[ ! "$VERSAO" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Versao invalida '$VERSAO'. Use MAJOR.MINOR.PATCH, por exemplo 1.0.1." >&2
  exit 1
fi

PYTHON="${PYTHON:-}"
if [[ -z "$PYTHON" ]]; then
  if [[ -x "$RAIZ/.venv/bin/python" ]]; then
    PYTHON="$RAIZ/.venv/bin/python"
  else
    PYTHON="python3"
  fi
fi

if [[ "${PULAR_INSTALACAO:-0}" != "1" ]]; then
  echo "[build] Instalando dependencias de desenvolvimento..."
  "$PYTHON" -m pip install --disable-pip-version-check -r requirements-dev.txt
fi

TESSERACT_BIN="${TESSERACT_BIN:-}"
if [[ -z "$TESSERACT_BIN" ]]; then
  TESSERACT_BIN="$(command -v tesseract || true)"
fi
if [[ -z "$TESSERACT_BIN" || ! -x "$TESSERACT_BIN" ]]; then
  echo "Tesseract nao encontrado. Instale tesseract-ocr e os idiomas." >&2
  exit 1
fi

TESSDATA="${TESSDATA_PREFIX:-}"
if [[ -z "$TESSDATA" ]]; then
  for candidato in \
    /usr/share/tesseract-ocr/*/tessdata \
    /usr/share/tessdata \
    /usr/local/share/tessdata \
    "$(dirname "$TESSERACT_BIN")/tessdata" \
    "$(dirname "$TESSERACT_BIN")/../share/tessdata"; do
    if [[ -d "$candidato" ]]; then
      TESSDATA="$candidato"
      break
    fi
  done
fi
if [[ -z "$TESSDATA" ]]; then
  # O Tesseract 5 informa a pasta usada em --list-langs; versões antigas não.
  TESSDATA="$("$TESSERACT_BIN" --list-langs 2>/dev/null | sed -n 's/^List of available languages in "\(.*\)".*/\1/p' | head -n 1 || true)"
fi
if [[ -z "$TESSDATA" || ! -d "$TESSDATA" ]]; then
  echo "Pasta tessdata nao encontrada. Defina TESSDATA_PREFIX." >&2
  exit 1
fi

IDIOMAS="$("$PYTHON" -c 'from ocr_captura.configuracao import IDIOMAS_TESSERACT; print(IDIOMAS_TESSERACT)')"
TAGS=()
while IFS= read -r tag; do
  [[ -n "$tag" ]] && TAGS+=("$tag")
done < <(printf '%s' "$IDIOMAS" | tr '+' '\n')
TAGS+=("osd")
TAGS_UNICOS=()
for tag in "${TAGS[@]}"; do
  ja_existe=0
  for existente in "${TAGS_UNICOS[@]:-}"; do
    if [[ "$existente" == "$tag" ]]; then
      ja_existe=1
      break
    fi
  done
  [[ "$ja_existe" == "0" ]] && TAGS_UNICOS+=("$tag")
done
TAGS=("${TAGS_UNICOS[@]}")

for tag in "${TAGS[@]}"; do
  if [[ ! -f "$TESSDATA/$tag.traineddata" ]]; then
    echo "Idioma '$tag' ausente em $TESSDATA. Instale o pacote de idioma." >&2
    exit 1
  fi
done

if ! command -v ldd >/dev/null 2>&1; then
  echo "ldd nao encontrado." >&2
  exit 1
fi

DEST="$RAIZ/build/tesseract"
rm -rf "$DEST"
mkdir -p "$DEST/tessdata"
cp -L "$TESSERACT_BIN" "$DEST/tesseract"
chmod +x "$DEST/tesseract"
for tag in "${TAGS[@]}"; do
  cp "$TESSDATA/$tag.traineddata" "$DEST/tessdata/"
done

copiar_libs() {
  local alvo="$1"
  local lib nome
  while IFS= read -r lib; do
    [[ -f "$lib" ]] || continue
    case "$lib" in
      */ld-linux*|*/libc.so*|*/libm.so*|*/libdl.so*|*/libpthread.so*|*/librt.so*) continue ;;
    esac
    nome="$(basename "$lib")"
    if [[ ! -e "$DEST/$nome" ]]; then
      cp -L "$lib" "$DEST/$nome"
      copiar_libs "$DEST/$nome"
    fi
  done < <(ldd "$alvo" | awk '/=> \// {print $3} /^\// {print $1}' | sort -u)
}

copiar_libs "$DEST/tesseract"

LICENCA=""
for candidato in \
  /usr/share/doc/tesseract-ocr/LICENSE \
  /usr/share/common-licenses/Apache-2.0 \
  /usr/share/doc/tesseract-ocr/copyright \
  /usr/share/doc/libtesseract*/copyright; do
  if [[ -f "$candidato" ]]; then
    LICENCA="$candidato"
    break
  fi
done
if [[ -n "$LICENCA" ]]; then
  cp "$LICENCA" "$DEST/LICENSE"
else
  echo "[build] Aviso: licenca do Tesseract nao encontrada." >&2
fi

LD_LIBRARY_PATH="$DEST" TESSDATA_PREFIX="$DEST/tessdata" "$DEST/tesseract" --list-langs

"$PYTHON" empacotamento/gerar_icone.py

rm -rf "$RAIZ/dist/OCR-Capturas" "$RAIZ/build/pyinstaller"
echo "[build] Executando PyInstaller..."
OCR_CAPTURAS_VERSAO="$VERSAO" "$PYTHON" -m PyInstaller \
  --noconfirm \
  --clean \
  --distpath "$RAIZ/dist" \
  --workpath "$RAIZ/build/pyinstaller" \
  "$RAIZ/empacotamento/ocr_capturas.spec"

TESSERACT_EMBUTIDO="$RAIZ/dist/OCR-Capturas/_internal/tesseract/tesseract"
if [[ ! -f "$TESSERACT_EMBUTIDO" ]]; then
  echo "O Tesseract embutido nao foi encontrado em $TESSERACT_EMBUTIDO." >&2
  exit 1
fi
chmod +x "$TESSERACT_EMBUTIDO"
TESSERACT_DIR="$(dirname "$TESSERACT_EMBUTIDO")"
LISTA_TESSERACT="$(
  LD_LIBRARY_PATH="$TESSERACT_DIR" \
    TESSDATA_PREFIX="$TESSERACT_DIR/tessdata" \
    "$TESSERACT_EMBUTIDO" --list-langs 2>&1
)"
printf '%s\n' "$LISTA_TESSERACT"
for tag in "${TAGS[@]}"; do
  if ! printf '%s\n' "$LISTA_TESSERACT" | grep -Fqx -- "$tag"; then
    echo "O Tesseract embutido nao reconheceu o idioma '$tag'." >&2
    exit 1
  fi
done

APPDIR="$RAIZ/build/AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" \
  "$APPDIR/usr/share/applications" \
  "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp -a "$RAIZ/dist/OCR-Capturas/." "$APPDIR/usr/bin/"
cp "$RAIZ/empacotamento/ocr_capturas.png" \
  "$APPDIR/usr/share/icons/hicolor/256x256/apps/ocr-capturas.png"
cp "$RAIZ/empacotamento/ocr_capturas.png" "$APPDIR/ocr-capturas.png"
ln -sf ocr-capturas.png "$APPDIR/.DirIcon"

cat > "$APPDIR/ocr-capturas.desktop" <<'DESKTOP'
[Desktop Entry]
Name=OCR de Capturas
Comment=Reconhece texto de capturas de tela
Exec=OCR-Capturas
Icon=ocr-capturas
Type=Application
Terminal=false
Categories=Utility;Graphics;
DESKTOP
cp "$APPDIR/ocr-capturas.desktop" "$APPDIR/usr/share/applications/"

cat > "$APPDIR/AppRun" <<'APPRUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
export LD_LIBRARY_PATH="$HERE/usr/bin/_internal/tesseract:${LD_LIBRARY_PATH:-}"
export TESSDATA_PREFIX="$HERE/usr/bin/_internal/tesseract/tessdata"
exec "$HERE/usr/bin/OCR-Capturas" "$@"
APPRUN
chmod +x "$APPDIR/AppRun" "$APPDIR/usr/bin/OCR-Capturas" "$APPDIR/usr/bin/_internal/tesseract/tesseract"

APPIMAGETOOL="${APPIMAGETOOL:-}"
if [[ -z "$APPIMAGETOOL" ]]; then
  APPIMAGETOOL="$(command -v appimagetool || true)"
fi
if [[ -z "$APPIMAGETOOL" && -x "$RAIZ/build/appimagetool" ]]; then
  APPIMAGETOOL="$RAIZ/build/appimagetool"
fi
if [[ -z "$APPIMAGETOOL" ]]; then
  echo "appimagetool nao encontrado. Baixe em https://github.com/AppImage/AppImageKit/releases e defina APPIMAGETOOL." >&2
  exit 1
fi

APPIMAGE="$RAIZ/dist/OCR-Capturas-$VERSAO-x86_64.AppImage"
rm -f "$APPIMAGE"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$APPIMAGETOOL" --no-appstream "$APPDIR" "$APPIMAGE"

if [[ ! -f "$APPIMAGE" ]]; then
  echo "O AppImage nao foi gerado." >&2
  exit 1
fi

echo ""
echo "Build concluido:"
echo "  Pasta:    $RAIZ/dist/OCR-Capturas"
echo "  AppImage: $APPIMAGE"
