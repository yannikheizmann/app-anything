"""Draw the demo recipe icons: our own artwork, not upstream logos.

Every icon belongs to one family with the app-anything mark (a 2x2 grid of
rounded tiles, one tile lit in the accent colour): a light rounded-square
plate, ink shapes with the mark's corner ratio, and a single accent colour per
app. Each design is a function, so every recipe's icon can be redrawn exactly:

    python demos/icon.py                       # all five demos/<app>/icon.png
    python demos/icon.py memos                 # one recipe
    python demos/icon.py --out-dir site/assets/icons --size 256

With --out-dir the icons are written as <dir>/<app>.png, together with the
app-anything mark on the same plate as <dir>/app-anything.png. Needs only
Pillow. Icons are drawn at four times the size and scaled down for clean
edges.
"""

import argparse
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SIZE = 1024
SUPERSAMPLE = 4
DEMOS = Path(__file__).resolve().parent

INK = (22, 19, 31)
MIST = (226, 223, 236)
WHITE = (255, 255, 255)
VIOLET = (105, 101, 219)
GREEN = (38, 194, 110)
PINK = (233, 84, 140)
BLUE = (52, 128, 240)
ORANGE = (243, 119, 41)
YELLOW = (250, 199, 62)

PLATE = (100, 100, 924, 924)
PLATE_RADIUS = 186
TILE_RATIO = 3.6 / 12.5

Point = tuple[float, float]
Color = tuple[int, ...]


class Canvas:
    """A 1024-unit drawing surface rendered at SUPERSAMPLE times the size."""

    def __init__(self) -> None:
        self.scale = SUPERSAMPLE
        self.image = Image.new("RGBA", (SIZE * self.scale, SIZE * self.scale), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)

    def px(self, value: float) -> int:
        return round(value * self.scale)

    def box(self, box: tuple[float, float, float, float]) -> tuple[int, int, int, int]:
        return tuple(self.px(v) for v in box)  # type: ignore[return-value]

    def tile(self, box: tuple[float, float, float, float], fill: Color, radius: float | None = None) -> None:
        if radius is None:
            radius = min(box[2] - box[0], box[3] - box[1]) * TILE_RATIO
        self.draw.rounded_rectangle(self.box(box), radius=self.px(radius), fill=fill)

    def outline(self, box: tuple[float, float, float, float], color: Color, width: float, radius: float) -> None:
        self.draw.rounded_rectangle(self.box(box), radius=self.px(radius), outline=color, width=self.px(width))

    def stroke(self, points: list[Point], color: Color, width: float) -> None:
        scaled = [(self.px(x), self.px(y)) for x, y in points]
        self.draw.line(scaled, fill=color, width=self.px(width), joint="curve")
        for x, y in (points[0], points[-1]):
            self.dot((x, y), width / 2, color)

    def dot(self, center: Point, radius: float, color: Color) -> None:
        x, y = center
        self.draw.ellipse(self.box((x - radius, y - radius, x + radius, y + radius)), fill=color)

    def polygon(self, points: list[Point], color: Color) -> None:
        self.draw.polygon([(self.px(x), self.px(y)) for x, y in points], fill=color)

    def finish(self, size: int) -> Image.Image:
        return self.image.resize((size, size), Image.Resampling.LANCZOS)


def plate(canvas: Canvas) -> None:
    """The shared light plate with a soft shadow, sized to the macOS icon grid."""
    shadow = Image.new("L", canvas.image.size, 0)
    left, top, right, bottom = PLATE
    ImageDraw.Draw(shadow).rounded_rectangle(
        canvas.box((left + 6, top + 18, right - 6, bottom + 14)), radius=canvas.px(PLATE_RADIUS), fill=92
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(canvas.px(20)))
    canvas.image.paste(Image.new("RGBA", canvas.image.size, (*INK, 255)), (0, 0), shadow)

    mask = Image.new("L", canvas.image.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(canvas.box(PLATE), radius=canvas.px(PLATE_RADIUS), fill=255)
    gradient = Image.linear_gradient("L").resize(canvas.image.size)
    channels = [
        gradient.point([round(high + (low - high) * value / 255) for value in range(256)])
        for high, low in zip((255, 255, 255), (238, 236, 245), strict=True)
    ]
    face = Image.merge("RGB", channels)
    canvas.image.paste(face, (0, 0), mask)
    canvas.outline(PLATE, (*INK, 18), 3, PLATE_RADIUS)


def draw_app_anything(canvas: Canvas) -> None:
    """The mark itself: a 2x2 tile grid, the top-right tile lit."""
    cell, gap = 268, 64
    origin = (SIZE - 2 * cell - gap) / 2
    for row in range(2):
        for col in range(2):
            x = origin + col * (cell + gap)
            y = origin + row * (cell + gap)
            canvas.tile((x, y, x + cell, y + cell), VIOLET if (row, col) == (0, 1) else INK)


def draw_uptime_kuma(canvas: Canvas) -> None:
    """Uptime monitoring: a heartbeat over a row of green status beats."""
    canvas.stroke(
        [(232, 470), (382, 470), (438, 330), (530, 610), (598, 412), (642, 470), (792, 470)],
        INK,
        58,
    )
    width, gap, count = 62, 22, 7
    left = (SIZE - count * width - (count - 1) * gap) / 2
    for index in range(count):
        x = left + index * (width + gap)
        canvas.tile((x, 646, x + width, 770), GREEN, radius=width / 2)


def draw_excalidraw(canvas: Canvas) -> None:
    """Whiteboard sketching: a hand-drawn diamond with hachure fill and an arrow."""
    cx, cy, half = 446, 452, 236
    diamond = [(cx, cy - half), (cx + half, cy), (cx, cy + half), (cx - half, cy)]

    fill = Image.new("RGBA", canvas.image.size, (0, 0, 0, 0))
    hatch = ImageDraw.Draw(fill)
    for offset in range(-600, 600, 56):
        start = (canvas.px(cx - 400), canvas.px(cy + offset + 150))
        end = (canvas.px(cx + 400), canvas.px(cy + offset - 150))
        hatch.line([start, end], fill=(*PINK, 255), width=canvas.px(20))
    mask = Image.new("L", canvas.image.size, 0)
    inset = [(x + (cx - x) * 0.12, y + (cy - y) * 0.12) for x, y in diamond]
    ImageDraw.Draw(mask).polygon([(canvas.px(x), canvas.px(y)) for x, y in inset], fill=255)
    fill.putalpha(ImageChops.multiply(fill.getchannel("A"), mask))
    canvas.image.alpha_composite(fill)

    canvas.stroke([*diamond, diamond[0]], INK, 30)
    wobble = [(cx + 14, cy - half - 8), (cx + half + 10, cy + 12), (cx - 8, cy + half + 10), (cx - half - 12, cy - 10)]
    canvas.stroke([*wobble, wobble[0]], INK, 12)

    canvas.stroke([(632, 676), (700, 726), (784, 770)], INK, 30)
    canvas.stroke([(716, 798), (786, 772), (770, 704)], INK, 30)


def draw_vikunja(canvas: Canvas) -> None:
    """To-do lists: two rows checked off, one still open."""
    box, gap = 132, 58
    top = (SIZE - 3 * box - 2 * gap) / 2
    left = 228
    for index in range(3):
        y = top + index * (box + gap)
        done = index < 2
        if done:
            canvas.tile((left, y, left + box, y + box), BLUE)
            canvas.stroke([(left + 34, y + 70), (left + 58, y + 94), (left + 100, y + 42)], WHITE, 22)
        else:
            canvas.outline((left, y, left + box, y + box), INK, 20, box * TILE_RATIO)
        bar_left = left + box + 48
        bar_right = 796 if index != 1 else 720
        canvas.tile((bar_left, y + 40, bar_right, y + box - 40), MIST if done else INK, radius=26)


def draw_jupyterlab(canvas: Canvas) -> None:
    """Notebooks: stacked cells, the running one holding a rising bar chart."""
    left, right = 222, 802
    canvas.tile((left, 222, right, 330), MIST, radius=32)
    canvas.tile((left + 40, 262, left + 92, 290), INK, radius=14)
    canvas.tile((left + 120, 262, right - 160, 290), INK, radius=14)

    canvas.tile((left, 362, right, 670), WHITE, radius=44)
    canvas.outline((left, 362, right, 670), INK, 20, 44)
    canvas.tile((left - 2, 382, left + 28, 650), ORANGE, radius=15)
    heights = (96, 150, 124, 206)
    width, gap = 74, 34
    start = left + 110
    for index, height in enumerate(heights):
        x = start + index * (width + gap)
        canvas.tile((x, 620 - height, x + width, 620), ORANGE, radius=18)

    canvas.tile((left, 702, right, 810), MIST, radius=32)
    canvas.tile((left + 40, 742, left + 92, 770), INK, radius=14)
    canvas.tile((left + 120, 742, right - 250, 770), INK, radius=14)


def draw_memos(canvas: Canvas) -> None:
    """Quick notes: a memo card with a folded corner and three lines."""
    left, top, right, bottom = 252, 214, 772, 810
    fold = 156
    card = Image.new("L", canvas.image.size, 0)
    shape = ImageDraw.Draw(card)
    shape.rounded_rectangle(canvas.box((left, top, right, bottom)), radius=canvas.px(64), fill=255)
    corner = ((right - fold, bottom + 2), (right + 2, bottom - fold), (right + 2, bottom + 2))
    shape.polygon([(canvas.px(x), canvas.px(y)) for x, y in corner], fill=0)
    canvas.image.paste(Image.new("RGBA", canvas.image.size, (*YELLOW, 255)), (0, 0), card)
    flap: list[Point] = [(right - fold, bottom), (right, bottom - fold), (right - fold + 22, bottom - fold + 22)]
    canvas.polygon(flap, (226, 162, 34))
    for index, line_right in enumerate((672, 672, 560)):
        y = top + 112 + index * 104
        canvas.tile((left + 80, y, line_right, y + 44), INK, radius=22)


DESIGNS: dict[str, Callable[[Canvas], None]] = {
    "uptime-kuma": draw_uptime_kuma,
    "excalidraw": draw_excalidraw,
    "vikunja": draw_vikunja,
    "jupyterlab": draw_jupyterlab,
    "memos": draw_memos,
}


def render(design: Callable[[Canvas], None], size: int = SIZE) -> Image.Image:
    canvas = Canvas()
    plate(canvas)
    design(canvas)
    return canvas.finish(size)


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw the demo icons (1024x1024 RGBA PNG by default).")
    parser.add_argument("apps", nargs="*", metavar="app", help=f"Recipes to draw: {', '.join(DESIGNS)}; default all.")
    parser.add_argument("--out-dir", type=Path, help="Write <dir>/<app>.png and <dir>/app-anything.png instead.")
    parser.add_argument("--size", type=int, default=SIZE, help="Output edge length in pixels.")
    args = parser.parse_args()

    apps = args.apps or list(DESIGNS)
    unknown = [app for app in apps if app not in DESIGNS]
    if unknown:
        parser.error(f"unknown app: {', '.join(unknown)}")
    targets = [(DESIGNS[app], DEMOS / app / "icon.png") for app in apps]
    if args.out_dir:
        targets = [(DESIGNS[app], args.out_dir / f"{app}.png") for app in apps]
        targets.append((draw_app_anything, args.out_dir / "app-anything.png"))

    for design, out in targets:
        out.parent.mkdir(parents=True, exist_ok=True)
        render(design, args.size).save(out, "PNG", optimize=True)
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
