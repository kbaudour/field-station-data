"""Draw every public tree as a dot, in the site's colors.

Usage:
    python scripts/tree_map.py [out.png]

Reads derived/trees.csv and writes derived/tree-map.png (or out.png). The site
copies the PNG into its own assets, so the page doesn't depend on this repo
at build time. Colors are the Deep Forest ground and the sky project color.
"""

import csv
import math
import sys

from PIL import Image, ImageDraw

from fs_common import ROOT

GROUND = (24, 30, 24)
DOT = (127, 209, 255)
WIDTH = 2000
PAD = 60
RADIUS = 1.8
ALPHA = 215


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else ROOT / "derived" / "tree-map.png"
    pts = [(float(r["lon"]), float(r["lat"])) for r in csv.DictReader(open(ROOT / "derived" / "trees.csv")) if r["lat"]]

    # Trim the few trees far outside town so the map isn't mostly empty.
    def bounds(values, lo=0.006, hi=0.994):
        s = sorted(values)
        return s[int(lo * len(s))], s[int(hi * len(s)) - 1]

    lon0, lon1 = bounds([p[0] for p in pts])
    lat0, lat1 = bounds([p[1] for p in pts])
    k = math.cos(math.radians((lat0 + lat1) / 2))
    span_x = (lon1 - lon0) * k
    span_y = lat1 - lat0
    scale = (WIDTH - 2 * PAD) / span_x
    height = int(span_y * scale + 2 * PAD)

    img = Image.new("RGB", (WIDTH, height), GROUND)
    layer = Image.new("RGBA", (WIDTH, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for lon, lat in pts:
        if not (lon0 <= lon <= lon1 and lat0 <= lat <= lat1):
            continue
        x = PAD + (lon - lon0) * k * scale
        y = PAD + (lat1 - lat) * scale
        draw.ellipse((x - RADIUS, y - RADIUS, x + RADIUS, y + RADIUS), fill=DOT + (ALPHA,))
    img.paste(layer, (0, 0), layer)
    img.save(out, optimize=True)
    print(f"{out}: {WIDTH}x{height}, {len(pts):,} trees")


if __name__ == "__main__":
    main()
