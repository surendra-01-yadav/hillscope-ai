"""Seamless background loops (12 s): real satellite imagery + DEM contours + drifting particles, animated with
native PowerPoint motion that returns exactly to its start (auto-reverse), then rendered to MP4 by PowerPoint."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kit import *  # noqa: F401,F403
from kit import G, M, HERE, Deck, W, H  # noqa: F401

OUT = HERE / "build"
OUT.mkdir(exist_ok=True)

for name, img, drift in (("loop_himalaya", "sat_himalaya.jpg", (-0.05, -0.03)), ("loop_tehri", "sat_tehri.jpg", (0.045, -0.035))):
    d = Deck()
    s, n = d.slide()
    sc = 1.2
    p = pic(s, "sat", M / img, -(W * sc - W) / 2, -(H * sc - H) / 2, w=W * sc, h=H * sc)
    d.anim(n, "sat", "path", "with", dur=6, path=f"M 0 0 L {drift[0]} {drift[1]} E", reverse=True, repeat=1)
    d.anim(n, "sat", "grow", "with", dur=6, scale=106, reverse=True, repeat=1)
    box(s, "shade", 0, 0, W, H, fill=BG, alpha=0.38, shape=MSO_SHAPE.RECTANGLE)
    c = pic(s, "contours", G / "contours_soft.png", -1.0, -0.6, w=15.4)
    d.anim(n, "contours", "path", "with", dur=6, path=f"M 0 0 L {-drift[0] * 0.6:.4f} {-drift[1] * 0.6:.4f} E", reverse=True, repeat=1)
    rnd = random.Random(4)
    for i in range(26):
        sz = rnd.uniform(0.03, 0.07)
        dot = box(s, f"pt{i}", rnd.uniform(0.2, 13), rnd.uniform(0.3, 7.2), sz, sz, fill=CYAN, shape=MSO_SHAPE.OVAL,
                  alpha=rnd.uniform(0.25, 0.7))
        dur = rnd.choice((3, 6))
        d.anim(n, dot.name, "path", "with", dur=dur, path=f"M 0 0 L {rnd.uniform(-0.015, 0.015):.4f} {-rnd.uniform(0.02, 0.05):.4f} E",
               reverse=True, repeat=12 // (2 * dur))
    pic(s, "vig", M / "vignette.png", 0, 0, w=W, h=H)
    d.trans(n, 0, 0)
    d.finish(OUT / f"{name}.pptx")
    print("built", name)
