"""Gera os ícones do executável, do instalador e do pacote macOS.

O mesmo desenho é exportado em `.ico` (Windows/Inno Setup), `.icns` (macOS)
e `.png` (Linux/AppImage). As cores acompanham o painel lateral.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

COR_FUNDO = "#0f172a"
COR_BORDA = "#334155"
COR_ACENTO = "#38bdf8"
COR_SUCESSO = "#34d399"
TAMANHOS = (16, 24, 32, 48, 64, 128, 256)
TAMANHOS_ICNS = (16, 32, 64, 128, 256, 512, 1024)

FONTES = (
    "C:/Windows/Fonts/segoeuib.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
)


def _fonte(tamanho: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Usa uma fonte em negrito comum em cada sistema e cai para a padrão."""
    for caminho in FONTES:
        try:
            return ImageFont.truetype(caminho, tamanho)
        except OSError:
            continue

    return ImageFont.load_default(size=tamanho)


def _desenhar(tamanho: int) -> Image.Image:
    """Desenha um quadro de captura com a sigla OCR."""
    escala = tamanho / 256
    imagem = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(imagem)

    margem = round(8 * escala)
    raio = max(1, round(52 * escala))
    desenho.rounded_rectangle(
        (margem, margem, tamanho - margem, tamanho - margem),
        radius=raio,
        fill=COR_FUNDO,
        outline=COR_BORDA,
        width=max(1, round(3 * escala)),
    )

    # Cantos de uma área de seleção de tela.
    comprimento = round(46 * escala)
    espessura = max(1, round(5 * escala))
    recuo = round(42 * escala)
    limite = tamanho - recuo
    for x, y, dx, dy in (
        (recuo, recuo, 1, 1),
        (limite, recuo, -1, 1),
        (recuo, limite, 1, -1),
        (limite, limite, -1, -1),
    ):
        desenho.line(
            (x, y, x + dx * comprimento, y),
            fill=COR_ACENTO,
            width=espessura,
        )
        desenho.line(
            (x, y, x, y + dy * comprimento),
            fill=COR_ACENTO,
            width=espessura,
        )

    fonte = _fonte(max(8, round(78 * escala)))
    texto = "OCR"
    caixa = desenho.textbbox((0, 0), texto, font=fonte)
    largura = caixa[2] - caixa[0]
    altura = caixa[3] - caixa[1]
    desenho.text(
        (
            (tamanho - largura) / 2 - caixa[0],
            (tamanho - altura) / 2 - caixa[1] - 4 * escala,
        ),
        texto,
        font=fonte,
        fill=COR_SUCESSO,
    )

    return imagem


def main() -> None:
    """Gera os três formatos ao lado deste script."""
    pasta = Path(__file__).resolve().parent
    destino_ico = pasta / "ocr_capturas.ico"
    destino_icns = pasta / "ocr_capturas.icns"
    destino_png = pasta / "ocr_capturas.png"

    imagens = [_desenhar(tamanho) for tamanho in TAMANHOS]
    imagens[-1].save(
        destino_ico,
        format="ICO",
        append_images=imagens[:-1],
        sizes=[(tamanho, tamanho) for tamanho in TAMANHOS],
    )

    imagens_icns = [_desenhar(tamanho) for tamanho in TAMANHOS_ICNS]
    imagens_icns[-1].save(
        destino_icns,
        format="ICNS",
        append_images=imagens_icns[:-1],
    )

    imagens[-1].save(destino_png, format="PNG")
    print(f"[empacotamento] Ícones gerados em {destino_ico}, {destino_icns} e {destino_png}")


if __name__ == "__main__":
    main()
