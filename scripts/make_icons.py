"""Genera los iconos PNG de la PWA a partir de la marca de Meridiano.

Solo se ejecuta al preparar los recursos; la app no depende de Pillow en
tiempo de ejecución.

    python scripts/make_icons.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "icons"

BG = (18, 19, 15, 255)
CREAM = (243, 240, 232, 255)
RED = (216, 65, 31, 255)

# Misma geometría que el favicon SVG (viewBox 0 0 64 64).
M_POINTS = [
    (14, 48), (14, 16), (22, 16), (32, 34), (42, 16), (50, 16),
    (50, 48), (43, 48), (43, 28), (32, 47), (21, 28), (21, 48),
]


def render(size: int, padding: float = 0.0) -> Image.Image:
    scale = 4
    canvas = size * scale
    image = Image.new("RGBA", (canvas, canvas), BG)
    draw = ImageDraw.Draw(image)
    factor = canvas / 64
    inner = 1 - padding * 2

    def point(x: float, y: float) -> tuple[float, float]:
        return (
            (x - 32) * inner * factor + canvas / 2,
            (y - 32) * inner * factor + canvas / 2,
        )

    draw.polygon([point(x, y) for x, y in M_POINTS], fill=CREAM)
    x0, y0 = point(50, 14)
    x1, y1 = point(56, 20)
    draw.rectangle([x0, y0, x1, y1], fill=RED)
    return image.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    render(192).save(OUT / "icon-192.png", optimize=True)
    render(512).save(OUT / "icon-512.png", optimize=True)
    # Zona segura de Android: el contenido no debe tocar el borde.
    render(512, padding=0.12).save(OUT / "icon-maskable-512.png", optimize=True)
    render(180).save(OUT / "apple-touch-icon.png", optimize=True)
    print("Iconos generados en", OUT)


if __name__ == "__main__":
    main()
