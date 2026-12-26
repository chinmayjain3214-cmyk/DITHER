from pathlib import Path

from PIL import Image, ImageDraw

assets = Path(__file__).resolve().parents[1] / "assets"
a = Image.new("RGBA", (512, 512))
d = ImageDraw.Draw(a)
d.rounded_rectangle(
    (5, 5, 506, 506), radius=95, fill="#0e0e0e", outline="#383838", width=6
)
pattern = [
    "999876300",
    "999999840",
    "991002994",
    "990000799",
    "990000599",
    "990000799",
    "991002994",
    "999999840",
    "999876300",
]
for j, row in enumerate(pattern):
    for i, n in enumerate(row):
        r = int(n) * 2.1
        if r:
            x = 256 + (i - 4) * 43
            y = 256 + (j - 4) * 43
            d.rounded_rectangle(
                (x - r, y - r, x + r, y + r), radius=r * 0.36, fill="white"
            )
a.resize((256, 256), Image.Resampling.LANCZOS).save(assets / "dither.png")
a.save(
    assets / "dither.ico",
    sizes=[(v, v) for v in [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]],
)
