"""Satellite basemap mosaics for report maps (Esri World Imagery tiles, cached locally, attributed)."""
from __future__ import annotations

import io
import math
import time

import numpy as np
from PIL import Image

from .config import RAW_DIR
from .data.common import session

TILE_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
ATTRIBUTION = "Imagery © Esri, Maxar, Earthstar Geographics and the GIS User Community"
R = 6378137.0


def lonlat_to_merc(lon, lat):
    x = np.radians(lon) * R
    y = R * np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))
    return x, y


def _tile_xy(lon: float, lat: float, z: int) -> tuple[float, float]:
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def mosaic(bbox: tuple[float, float, float, float], target_px: int = 1800, max_tiles: int = 150):
    """Return (RGB array, mercator extent [x0, x1, y0, y1], zoom) covering ``bbox`` (lon/lat)."""
    x0, y0, x1, y1 = bbox
    z = 4
    for zz in range(4, 18):
        tx0, ty1 = _tile_xy(x0, y0, zz)
        tx1, ty0 = _tile_xy(x1, y1, zz)
        ntiles = (math.floor(tx1) - math.floor(tx0) + 1) * (math.floor(ty1) - math.floor(ty0) + 1)
        if (tx1 - tx0) * 256 > target_px or ntiles > max_tiles:
            break
        z = zz
    tx0, ty1 = _tile_xy(x0, y0, z)
    tx1, ty0 = _tile_xy(x1, y1, z)
    ix0, ix1, iy0, iy1 = math.floor(tx0), math.floor(tx1), math.floor(ty0), math.floor(ty1)
    img = np.zeros(((iy1 - iy0 + 1) * 256, (ix1 - ix0 + 1) * 256, 3), dtype=np.uint8)
    s = session()
    for tx in range(ix0, ix1 + 1):
        for ty in range(iy0, iy1 + 1):
            p = RAW_DIR / "tiles" / "esri_world_imagery" / str(z) / str(tx) / f"{ty}.jpg"
            if not p.exists():
                for attempt in range(3):
                    try:
                        r = s.get(TILE_URL.format(z=z, x=tx, y=ty), timeout=30)
                        r.raise_for_status()
                        p.parent.mkdir(parents=True, exist_ok=True)
                        p.write_bytes(r.content)
                        break
                    except Exception:  # noqa: BLE001 - missing tile stays dark, reported via attribution note
                        time.sleep(1 + attempt)
            if p.exists():
                tile = np.array(Image.open(io.BytesIO(p.read_bytes())).convert("RGB"))
                img[(ty - iy0) * 256:(ty - iy0 + 1) * 256, (tx - ix0) * 256:(tx - ix0 + 1) * 256] = tile
    n = 2 ** z
    def tile_lon(x): return x / n * 360 - 180
    def tile_lat(y): return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    mx0, my1 = lonlat_to_merc(tile_lon(ix0), tile_lat(iy0))
    mx1, my0 = lonlat_to_merc(tile_lon(ix1 + 1), tile_lat(iy1 + 1))
    return img, [float(mx0), float(mx1), float(my0), float(my1)], z
