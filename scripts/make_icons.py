"""Generate PWA PNG icons from the same design as frontend/icon.svg.

Usage: python scripts/make_icons.py
Requires Pillow (included in backend/requirements-dev.txt).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend"
FONT_CANDIDATES = [
    Path(r"C:\Windows\Fonts\Nirmala.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if path.exists():
            try:
                return ImageFont.truetype(str(path), size=size, index=0)
            except OSError:
                continue
    return ImageFont.load_default()


def _gradient(size: int, start: tuple[int, int, int], end: tuple[int, int, int]) -> Image.Image:
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * (size - 1))
            pixels[x, y] = tuple(int(start[i] + (end[i] - start[i]) * t) for i in range(3))
    return image


def make_icon(size: int) -> Image.Image:
    scale = size / 512
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    gradient = _gradient(size, (18, 133, 124), (11, 93, 87)).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size - 1, size - 1), radius=int(116 * scale), fill=255
    )
    canvas.paste(gradient, (0, 0), mask)

    draw = ImageDraw.Draw(canvas, "RGBA")
    draw.ellipse(
        (int(80 * scale), int(80 * scale), int(432 * scale), int(432 * scale)),
        fill=(255, 255, 255, 26),
    )
    draw.ellipse(
        (int(118 * scale), int(118 * scale), int(394 * scale), int(394 * scale)),
        fill=(255, 237, 213, 255),
    )

    font = _font(int(150 * scale))
    text = "सा"
    box = draw.textbbox((0, 0), text, font=font)
    text_w = box[2] - box[0]
    text_h = box[3] - box[1]
    draw.text(
        ((size - text_w) / 2 - box[0], (size - text_h) / 2 - box[1] - int(4 * scale)),
        text,
        font=font,
        fill=(11, 93, 87, 255),
    )

    # Small orange microphone badge in the top-right corner.
    cx, cy, r = int(392 * scale), int(128 * scale), int(34 * scale)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(249, 115, 22, 255))
    mic_w = max(2, int(20 * scale))
    mic_h = max(4, int(30 * scale))
    draw.rounded_rectangle(
        (cx - mic_w // 2, cy - mic_h // 2 - int(2 * scale), cx + mic_w // 2, cy + mic_h // 2 - int(2 * scale)),
        radius=mic_w // 2,
        fill=(255, 255, 255, 255),
    )
    stroke = max(2, int(5 * scale))
    draw.arc(
        (cx - int(16 * scale), cy - int(14 * scale), cx + int(16 * scale), cy + int(16 * scale)),
        start=0,
        end=180,
        fill=(255, 255, 255, 255),
        width=stroke,
    )
    draw.line(
        (cx, cy + int(16 * scale), cx, cy + int(26 * scale)),
        fill=(255, 255, 255, 255),
        width=stroke,
    )
    return canvas


def main() -> None:
    for size in (192, 512):
        path = OUT / f"icon-{size}.png"
        make_icon(size).save(path, format="PNG")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
