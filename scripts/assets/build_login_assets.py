"""Pack existing Web artwork for miniapp (Pillow); no source artwork changes."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "miniprogram/static/login"
OUT.mkdir(parents=True, exist_ok=True)
LAYERS = {
    "bento": ("aurora", (670, 276, 1180, 771), (1200, 440, 2330, 860)),
    "neon": ("neon", (710, 290, 1260, 825), (1270, 470, 2490, 910)),
    "terminal": ("terminal", (190, 140, 1180, 1220), (1190, 350, 2930, 980)),
}
for key, (name, leaf_box, word_box) in LAYERS.items():
    source = ROOT / f"frontend/src/brand/art/{name}-layers"
    scene = Image.open(source / "landscape.png").convert("RGB")
    scene.thumbnail((1100, 600), Image.Resampling.LANCZOS)
    scene.save(OUT / f"{key}-scene.jpg", quality=80, optimize=True)
    for layer, box, size in [("maple", leaf_box, (200, 220)), ("wordmark", word_box, (650, 250))]:
        img = Image.open(source / f"{layer}.png").crop(box)
        img.thumbnail(size, Image.Resampling.LANCZOS)
        img.save(OUT / f"{key}-{layer}.png", optimize=True)

# Raster fallback for WeChat's native image component; keep the SVG source alongside it.
scale = 8
icon = Image.new("RGBA", (32 * scale, 32 * scale))
pen = ImageDraw.Draw(icon)
def ellipse(box, color):
    pen.ellipse(tuple(round(v * scale) for v in box), fill=color)
def polygon(points, color):
    pen.polygon([(round(x * scale), round(y * scale)) for x, y in points], fill=color)
green = "#07C160"
ellipse((2, 4, 25, 22), green)
polygon([(6, 18), (4.9, 23.5), (11, 20.5)], green)
ellipse((11, 9.5, 31.5, 28.2), (0, 0, 0, 0))
ellipse((12.4, 11.2, 30, 26.8), green)
polygon([(23, 24), (27.6, 28), (26.7, 23)], green)
for x, y, r in [(9, 11, 1.3), (17, 11, 1.3), (18, 17.5, 1.1), (24, 17.5, 1.1)]:
    ellipse((x-r, y-r, x+r, y+r), "white")
icon.resize((128, 128), Image.Resampling.LANCZOS).save(OUT / "wechat.png", optimize=True)
