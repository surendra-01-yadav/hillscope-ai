"""Crop and grade the genuine app screenshots and paper figures for the slides (no synthetic imagery)."""
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "assets" / "screens"
P = ROOT / "assets" / "processed"
F = ROOT.parent / "paper" / "figures"
P.mkdir(parents=True, exist_ok=True)

CROPS = {  # name: (source, box in 2400x1350 px)
    "panel_results": ("05_results.png", (1930, 75, 2400, 1190)),
    "running_log": ("04_running.png", (1030, 70, 1515, 490)),
    "panel_investigation": ("06_investigation.png", (1860, 60, 2400, 1310)),
    "panel_analysis": ("08_analysis.png", (10, 80, 560, 1300)),
    "panel_validate": ("08_validate.png", (10, 60, 560, 1100)),
    "menu_locations": ("02_locations.png", (255, 60, 800, 820)),
    "panel_layers": ("07_layers.png", (10, 80, 360, 800)),
    "map_results": ("05_results.png", (0, 70, 1925, 1300)),
    "map_aoi": ("03_aoi_selected.png", (0, 70, 2100, 1300)),
    "map_investigation": ("06_investigation.png", (0, 70, 1850, 1300)),
}
for name, (src, box) in CROPS.items():
    Image.open(S / src).convert("RGB").crop(box).save(P / f"{name}.png")

for f in ("01_home", "03_aoi_selected", "04_running", "05_results", "06_investigation", "08_reports"):
    Image.open(S / f"{f}.png").convert("RGB").save(P / f"{f}.jpg", quality=90)


def graded(src, out, box=None, strength=0.92, side="left", blur=0):
    im = Image.open(src).convert("RGB")
    if box:
        im = im.crop(box)
    im = im.resize((2400, int(2400 * im.height / im.width)))
    if im.height < 1350:
        im = im.resize((int(im.width * 1350 / im.height), 1350))
    l = (im.width - 2400) // 2
    t = (im.height - 1350) // 2
    im = im.crop((l, t, l + 2400, t + 1350))
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    ov = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(ov)
    for x in range(im.width):
        f = x / im.width if side == "left" else 1 - x / im.width
        a = int(255 * strength * max(0.0, 1 - f * 1.35) ** 1.2) if side != "even" else int(255 * strength)
        d.line([(x, 0), (x, im.height)], fill=a)
    dark = Image.new("RGB", im.size, (8, 12, 18))
    im = Image.composite(dark, im, ov)
    # soft vignette at bottom
    vg = Image.new("L", im.size, 0)
    dv = ImageDraw.Draw(vg)
    for y in range(im.height):
        a = int(170 * max(0, (y - im.height * 0.62) / (im.height * 0.38)) ** 1.5)
        dv.line([(0, y), (im.width, y)], fill=a)
    im = Image.composite(dark, im, vg)
    im.save(out, quality=92)


graded(S / "05_results.png", P / "cover.jpg", box=(300, 70, 1925, 1300), strength=0.95)
graded(S / "03_aoi_selected.png", P / "bg_terrain.jpg", box=(0, 70, 1900, 1300), strength=0.88, side="even", blur=2)
graded(S / "01_home.png", P / "bg_himalaya.jpg", box=(0, 70, 1880, 1300), strength=0.9)
graded(S / "06_investigation.png", P / "bg_close.jpg", box=(0, 70, 1850, 1300), strength=0.93, side="even", blur=3)

for f in F.glob("*.png"):
    shutil.copy(f, P / f"paper_{f.name}")
print("assets ready:", len(list(P.iterdir())))
