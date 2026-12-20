#!/usr/bin/env bash
# Gera o .app e o .dmg do OCR de Capturas no macOS.
#
# Uso:
#   bash empacotamento/build_macos.sh [versao]
#
# Requisitos: Xcode Command Line Tools (otool/install_name_tool), Tesseract
# com os idiomas de IDIOMAS_TESSERACT, Python 3.10+ e hdiutil.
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
if [[ -z "$TESSERACT_BIN" ]]; then
  for candidato in /opt/homebrew/bin/tesseract /usr/local/bin/tesseract; do
    if [[ -x "$candidato" ]]; then
      TESSERACT_BIN="$candidato"
      break
    fi
  done
fi
if [[ -z "$TESSERACT_BIN" || ! -x "$TESSERACT_BIN" ]]; then
  echo "Tesseract nao encontrado. Instale com: brew install tesseract tesseract-lang" >&2
  exit 1
fi

TESSDATA="${TESSDATA_PREFIX:-}"
if [[ -z "$TESSDATA" ]]; then
  for candidato in \
    "$(dirname "$TESSERACT_BIN")/../share/tessdata" \
    "$(dirname "$TESSERACT_BIN")/tessdata" \
    "/opt/homebrew/share/tessdata" \
    "/usr/local/share/tessdata" \
    "/opt/homebrew/opt/tesseract/share/tessdata" \
    "/usr/local/opt/tesseract/share/tessdata"; do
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
# Remove duplicatas preservando a ordem.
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
    echo "Idioma '$tag' ausente em $TESSDATA. Instale tesseract-lang ou baixe de tessdata_best." >&2
    exit 1
  fi
done

if ! command -v otool >/dev/null 2>&1 || ! command -v install_name_tool >/dev/null 2>&1; then
  echo "otool/install_name_tool nao encontrados. Instale as Xcode Command Line Tools." >&2
  exit 1
fi

DEST="$RAIZ/build/tesseract"
rm -rf "$DEST"
mkdir -p "$DEST/tessdata"
cp "$TESSERACT_BIN" "$DEST/tesseract"
chmod +x "$DEST/tesseract"
for tag in "${TAGS[@]}"; do
  cp "$TESSDATA/$tag.traineddata" "$DEST/tessdata/"
done

# Lista os LC_RPATH de um binário ou dylib. O otool -l mostra um comando
# LC_RPATH seguido de uma linha "path ... (offset ...)".
listar_rpaths() {
  local arquivo="$1"
  otool -l "$arquivo" | awk '
    $1 == "cmd" && $2 == "LC_RPATH" {
      dentro_rpath = 1
      next
    }
    dentro_rpath && $1 == "path" {
      caminho = $0
      sub(/^[[:space:]]*path[[:space:]]+/, "", caminho)
      sub(/[[:space:]]+\(offset[[:space:]]+[0-9]+\)[[:space:]]*$/, "", caminho)
      print caminho
      dentro_rpath = 0
    }
  '
}

# Resolve uma referência de otool -L para o arquivo real. Caminhos absolutos
# são usados como estão. @rpath não é expandido pelo otool; nesse caso,
# procuramos nos LC_RPATH do próprio binário e em diretórios comuns do
# Homebrew. O resultado é copiado para junto do Tesseract e a referência é
# trocada por @loader_path no chamador.
resolver_dependencia() {
  local referencia="$1"
  local origem="$2"
  local relativo rpath pasta candidato

  case "$referencia" in
    /*)
      printf '%s\n' "$referencia"
      return 0
      ;;
    @loader_path/*)
      relativo="${referencia#@loader_path/}"
      if pasta="$(cd "$(dirname "$origem")/$(dirname "$relativo")" 2>/dev/null && pwd)"; then
        candidato="$pasta/$(basename "$relativo")"
        if [[ -f "$candidato" ]]; then
          printf '%s\n' "$candidato"
          return 0
        fi
      fi
      return 1
      ;;
    @executable_path/*)
      relativo="${referencia#@executable_path/}"
      if pasta="$(cd "$(dirname "$TESSERACT_BIN")/$(dirname "$relativo")" 2>/dev/null && pwd)"; then
        candidato="$pasta/$(basename "$relativo")"
        if [[ -f "$candidato" ]]; then
          printf '%s\n' "$candidato"
          return 0
        fi
      fi
      return 1
      ;;
    @rpath/*)
      relativo="${referencia#@rpath/}"
      while IFS= read -r rpath; do
        [[ -n "$rpath" ]] || continue
        case "$rpath" in
          @loader_path)
            pasta="$(dirname "$origem")"
            ;;
          @loader_path/*)
            pasta="$(cd "$(dirname "$origem")/${rpath#@loader_path/}" 2>/dev/null && pwd)" || continue
            ;;
          @executable_path)
            pasta="$(dirname "$TESSERACT_BIN")"
            ;;
          @executable_path/*)
            pasta="$(cd "$(dirname "$TESSERACT_BIN")/${rpath#@executable_path/}" 2>/dev/null && pwd)" || continue
            ;;
          /*)
            pasta="$rpath"
            ;;
          *)
            continue
            ;;
        esac
        candidato="$pasta/$relativo"
        if [[ -f "$candidato" ]]; then
          printf '%s\n' "$candidato"
          return 0
        fi
      done < <(listar_rpaths "$origem")

      for pasta in \
        "$(dirname "$origem")" \
        "$(dirname "$TESSERACT_BIN")/../lib" \
        "/opt/homebrew/lib" \
        "/usr/local/lib"; do
        candidato="$pasta/$relativo"
        if [[ -f "$candidato" ]]; then
          printf '%s\n' "$candidato"
          return 0
        fi
      done
      return 1
      ;;
    *)
      if [[ -f "$(dirname "$origem")/$referencia" ]]; then
        printf '%s\n' "$(dirname "$origem")/$referencia"
        return 0
      fi
      return 1
      ;;
  esac
}

copiar_dependencias() {
  local alvo="$1"
  local origem="${2:-$1}"
  local id_biblioteca referencia nome biblioteca

  # A última linha de otool -D é o LC_ID_DYLIB, quando ele existe. Ela não é
  # uma dependência e não deve ser copiada nem reescrita.
  id_biblioteca="$(otool -D "$origem" 2>/dev/null | tail -n 1 || true)"

  while IFS= read -r referencia; do
    [[ -n "$referencia" ]] || continue
    [[ -n "$id_biblioteca" && "$referencia" == "$id_biblioteca" ]] && continue
    case "$referencia" in
      /System/*|/usr/lib/*)
        continue
        ;;
      /*|@rpath/*|@loader_path/*|@executable_path/*)
        ;;
      *)
        continue
        ;;
    esac

    if ! biblioteca="$(resolver_dependencia "$referencia" "$origem")"; then
      echo "Dependencia '$referencia' de '$origem' nao encontrada." >&2
      exit 1
    fi

    case "$biblioteca" in
      /System/*|/usr/lib/*)
        # Uma referência @rpath que aponta para o sistema deve continuar
        # absoluta; não copie uma biblioteca do próprio macOS.
        install_name_tool -change "$referencia" "$biblioteca" "$alvo"
        continue
        ;;
    esac

    nome="$(basename "$referencia")"
    if [[ ! -f "$DEST/$nome" ]]; then
      cp "$biblioteca" "$DEST/$nome"
      chmod 644 "$DEST/$nome"
      copiar_dependencias "$DEST/$nome" "$biblioteca"
    fi
    install_name_tool -change "$referencia" "@loader_path/$nome" "$alvo"
  done < <(otool -L "$origem" | awk 'NR > 1 {print $1}')
}

copiar_dependencias "$DEST/tesseract" "$TESSERACT_BIN"

# install_name_tool invalida as assinaturas das dylibs copiadas. No Apple
# Silicon um binário com assinatura inválida é encerrado pelo sistema, então
# assinamos a cópia local antes mesmo de executá-la para validar os idiomas.
if command -v codesign >/dev/null 2>&1; then
  for dylib in "$DEST"/*.dylib; do
    [[ -f "$dylib" ]] || continue
    codesign --force --sign - "$dylib"
  done
  codesign --force --sign - "$DEST/tesseract"
fi

LICENCA=""
for candidato in \
  "$(brew --prefix tesseract 2>/dev/null || true)/LICENSE" \
  "$(brew --prefix tesseract 2>/dev/null || true)/share/doc/tesseract/LICENSE" \
  "/opt/homebrew/share/doc/tesseract/LICENSE" \
  "/usr/local/share/doc/tesseract/LICENSE"; do
  if [[ -n "$candidato" && -f "$candidato" ]]; then
    LICENCA="$candidato"
    break
  fi
done
if [[ -n "$LICENCA" ]]; then
  cp "$LICENCA" "$DEST/LICENSE"
elif command -v curl >/dev/null 2>&1 && curl -fsSL \
  --connect-timeout 10 --max-time 30 \
  "https://raw.githubusercontent.com/tesseract-ocr/tesseract/main/LICENSE" \
  -o "$DEST/LICENSE" 2>/dev/null; then
  echo "[build] Licenca do Tesseract baixada para $DEST/LICENSE."
else
  echo "[build] Aviso: licenca do Tesseract nao encontrada." >&2
fi

TESSDATA_PREFIX="$DEST/tessdata" "$DEST/tesseract" --list-langs

"$PYTHON" empacotamento/gerar_icone.py

rm -rf "$RAIZ/dist/OCR-Capturas.app" "$RAIZ/build/pyinstaller"
echo "[build] Executando PyInstaller..."
OCR_CAPTURAS_VERSAO="$VERSAO" "$PYTHON" -m PyInstaller \
  --noconfirm \
  --clean \
  --distpath "$RAIZ/dist" \
  --workpath "$RAIZ/build/pyinstaller" \
  "$RAIZ/empacotamento/ocr_capturas.spec"

APP="$RAIZ/dist/OCR-Capturas.app"
# O Tesseract entra como dado do PyInstaller. Dependendo da versão, o bit de
# execução pode não ser preservado; sem ele, o OCR do pacote não inicia.
TESSERACT_DIR=""
for candidato in \
  "$APP/Contents/Resources/tesseract" \
  "$APP/Contents/Frameworks/tesseract"; do
  if [[ -d "$candidato" && ! -L "$candidato" && -f "$candidato/tesseract" ]]; then
    TESSERACT_DIR="$candidato"
    break
  fi
done
if [[ -z "$TESSERACT_DIR" ]]; then
  echo "O Tesseract embutido nao foi encontrado no .app." >&2
  exit 1
fi
TESSERACT_APP="$TESSERACT_DIR/tesseract"
chmod +x "$TESSERACT_APP"
if [[ ! -x "$APP/Contents/MacOS/OCR-Capturas" ]]; then
  echo "O .app nao foi gerado em $APP." >&2
  exit 1
fi

# Assinatura ad-hoc: permite testar localmente, mas nao substitui Developer ID
# nem notarizacao para distribuicao publica. O Tesseract é um dado do
# PyInstaller, então assinamos cada binário separadamente e depois o bundle
# sem --deep, como recomenda o próprio PyInstaller.
if command -v codesign >/dev/null 2>&1; then
  for dylib in "$TESSERACT_DIR"/*.dylib; do
    [[ -f "$dylib" ]] || continue
    codesign --force --sign - "$dylib"
  done
  codesign --force --sign - "$TESSERACT_APP"
  codesign --force --sign - "$APP"
  codesign --verify --deep --strict "$APP"
fi

LISTA_TESSERACT="$(
  TESSDATA_PREFIX="$TESSERACT_DIR/tessdata" \
    "$TESSERACT_APP" --list-langs 2>&1
)"
printf '%s\n' "$LISTA_TESSERACT"
for tag in "${TAGS[@]}"; do
  if ! printf '%s\n' "$LISTA_TESSERACT" | grep -Fqx -- "$tag"; then
    echo "O Tesseract embutido nao reconheceu o idioma '$tag'." >&2
    exit 1
  fi
done

STAGING="$RAIZ/build/dmg"
rm -rf "$STAGING"
mkdir -p "$STAGING"
cp -R "$APP" "$STAGING/"
ln -s /Applications "$STAGING/Applications"

DMG="$RAIZ/dist/OCR-Capturas-$VERSAO.dmg"
rm -f "$DMG"
hdiutil create \
  -volname "OCR de Capturas" \
  -srcfolder "$STAGING" \
  -ov \
  -format UDZO \
  "$DMG"

echo ""
echo "Build concluido:"
echo "  Aplicativo: $APP"
echo "  DMG:        $DMG"
