# ============================================================
# tools/make_assets.py — Ícone e splash provisórios do AppFLY
# ------------------------------------------------------------
# Gera assets/icon.png, splash.png e splash_dark.png: um pássaro
# estilizado sobre o gradiente violeta→azul da marca. É arte
# PROVISÓRIA — substitua os arquivos pela arte definitiva quando
# houver (o build usa assets/icon.png como ícone do launcher).
# Uso: python tools/make_assets.py
# ============================================================
from pathlib import Path

from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parent.parent / "assets"
VIOLET = (124, 58, 237)
BLUE = (37, 99, 235)
INDIGO = (79, 70, 229)
WHITE = (255, 255, 255)
TAMANHO = 1024
SOBRA = 4          # supersampling: desenha 4x maior e reduz (bordas suaves)
RAIO = 0.19        # canto arredondado do logo no splash


def _fundo(size: int) -> Image.Image:
    """Gradiente diagonal violeta (topo-esquerda) → azul (baixo-direita)."""
    meio = tuple(round((a + b) / 2) for a, b in zip(VIOLET, BLUE))
    pequeno = Image.new("RGB", (2, 2))
    pequeno.putpixel((0, 0), VIOLET)
    pequeno.putpixel((1, 0), meio)
    pequeno.putpixel((0, 1), meio)
    pequeno.putpixel((1, 1), BLUE)
    return pequeno.resize((size, size), Image.BICUBIC)


def _passaro(imagem: Image.Image):
    """Silhueta lateral: cauda, corpo, cabeça, bico, asa e olho.
    Tudo cabe no círculo central do ícone adaptativo (zona segura)."""
    d = ImageDraw.Draw(imagem)
    n = imagem.size[0]

    def caixa(x0, y0, x1, y1):
        return [x0 * n, y0 * n, x1 * n, y1 * n]

    def poligono(pontos, cor):
        d.polygon([(x * n, y * n) for x, y in pontos], fill=cor)

    poligono(((0.34, 0.53), (0.20, 0.44), (0.22, 0.57), (0.31, 0.63)), WHITE)  # cauda
    d.ellipse(caixa(0.30, 0.47, 0.62, 0.65), fill=WHITE)                       # corpo
    d.ellipse(caixa(0.495, 0.335, 0.705, 0.545), fill=WHITE)                   # cabeça
    poligono(((0.69, 0.42), (0.80, 0.445), (0.69, 0.47)), WHITE)               # bico
    d.ellipse(caixa(0.37, 0.52, 0.53, 0.61), fill=INDIGO)                      # asa
    d.ellipse(caixa(0.618, 0.403, 0.652, 0.437), fill=INDIGO)                  # olho


def _icone() -> Image.Image:
    grande = _fundo(TAMANHO * SOBRA)
    _passaro(grande)
    return grande.resize((TAMANHO, TAMANHO), Image.LANCZOS)


def _splash(icone: Image.Image) -> Image.Image:
    lado = 1280
    tamanho = 360
    splash = Image.new("RGB", (lado, lado), WHITE)
    logo = icone.resize((tamanho, tamanho), Image.LANCZOS).convert("RGBA")
    mascara = Image.new("L", (tamanho, tamanho), 0)
    ImageDraw.Draw(mascara).rounded_rectangle(
        (0, 0, tamanho - 1, tamanho - 1), radius=int(tamanho * RAIO), fill=255)
    splash.paste(logo, ((lado - tamanho) // 2, (lado - tamanho) // 2), mascara)
    return splash


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    icone = _icone()
    icone.save(ASSETS / "icon.png", optimize=True)
    splash = _splash(icone)
    splash.save(ASSETS / "splash.png", optimize=True)
    splash.save(ASSETS / "splash_dark.png", optimize=True)
    print("Assets gerados em", ASSETS)


if __name__ == "__main__":
    main()
