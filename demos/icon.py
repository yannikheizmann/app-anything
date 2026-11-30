"""Generate demo recipe icons: our own artwork, not upstream logos."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 1024
FONT_CANDIDATES = (
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw a 1024x1024 demo icon.")
    parser.add_argument("letter", help="Single letter shown on the badge.")
    parser.add_argument("color", help="Badge color, like '#5cdd8b'.")
    parser.add_argument("out", type=Path, help="Output PNG path.")
    args = parser.parse_args()

    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    diameter = int(SIZE * 0.74)
    box = ((SIZE - diameter) // 2, (SIZE - diameter) // 2)
    draw.ellipse((*box, box[0] + diameter, box[1] + diameter), fill=args.color)

    font = None
    for candidate in FONT_CANDIDATES:
        try:
            font = ImageFont.truetype(candidate, int(SIZE * 0.42))
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default(int(SIZE * 0.42))

    letter = args.letter.strip()[:1].upper()
    bounds = draw.textbbox((0, 0), letter, font=font)
    width, height = bounds[2] - bounds[0], bounds[3] - bounds[1]
    draw.text(((SIZE - width) / 2 - bounds[0], (SIZE - height) / 2 - bounds[1]), letter, font=font, fill="white")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    image.save(args.out, "PNG")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
