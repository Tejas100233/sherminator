"""Printed map sheets drawn from Natural Earth (public domain) coastlines and state lines."""
import json
import math
from functools import lru_cache

from PIL import Image, ImageDraw

from engine import INK, ROOT, THREAD, font, sheet


@lru_cache(maxsize=None)
def _land():
    data = json.loads((ROOT / "mapdata" / "land.geojson").read_text(encoding="utf-8"))
    rings = []
    for feature in data["features"]:
        g = feature["geometry"]
        polygons = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        rings += [poly[0] for poly in polygons]
    return rings


@lru_cache(maxsize=None)
def _states():
    data = json.loads((ROOT / "mapdata" / "states.geojson").read_text(encoding="utf-8"))
    lines = []
    for feature in data["features"]:
        if feature["properties"].get("adm0_a3") != "USA" and feature["properties"].get("ADM0_A3") != "USA":
            continue
        g = feature["geometry"]
        lines += [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
    return lines


class Map:
    def __init__(self, lon0, lon1, lat0, lat1, width, labels=()):
        self.lon0, self.lat1, self.width = lon0, lat1, width
        self.kx = width / (lon1 - lon0)
        self.ky = self.kx / math.cos(math.radians((lat0 + lat1) / 2))
        self.height = int((lat1 - lat0) * self.ky)
        s = 2  # draw at double size for smooth coastlines
        sea = sheet(width * s, self.height * s, 21, (188, 190, 178)).convert("RGB")
        d = ImageDraw.Draw(sea)
        for lon in range(int(lon0 // 5 * 5), int(lon1) + 5, 5):
            x = self.xy(lon, lat0)[0] * s
            d.line((x, 0, x, self.height * s), fill=(168, 170, 160), width=s)
        for lat in range(int(lat0 // 5 * 5), int(lat1) + 5, 5):
            y = self.xy(lon0, lat)[1] * s
            d.line((0, y, width * s, y), fill=(168, 170, 160), width=s)
        land = sheet(width * s, self.height * s, 22, (230, 219, 192)).convert("RGB")
        mask = Image.new("L", sea.size, 0)
        md = ImageDraw.Draw(mask)
        near = []
        for ring in _land():
            if max(p[0] for p in ring) < lon0 - 5 or min(p[0] for p in ring) > lon1 + 5 or \
                    max(p[1] for p in ring) < lat0 - 5 or min(p[1] for p in ring) > lat1 + 5:
                continue
            pts = [tuple(c * s for c in self.xy(*p[:2])) for p in ring]
            near.append(pts)
            md.polygon(pts, fill=255)
        for pts in near:
            d.line(pts, fill=(150, 160, 152), width=7 * s, joint="curve")
        sea.paste(land, (0, 0), mask)
        d = ImageDraw.Draw(sea)
        for line in _states():
            d.line([tuple(c * s for c in self.xy(*p[:2])) for p in line], fill=(152, 134, 104), width=2 * s)
        for pts in near:
            d.line(pts, fill=(96, 84, 66), width=2 * s, joint="curve")
        d.rectangle((0, 0, width * s - 1, self.height * s - 1), outline=(120, 104, 80), width=10 * s)
        for text, lon, lat, size in labels:
            x, y = self.xy(lon, lat)
            d.text((x * s, y * s), " ".join(text), font=font(size * s, "serif"), fill=(108, 98, 80), anchor="mm")
        self.image = sea.resize((width, self.height), Image.LANCZOS).convert("RGBA")

    def xy(self, lon, lat):
        return (lon - self.lon0) * self.kx, (self.lat1 - lat) * self.ky

    def place(self, image, name, lon, lat, side="right", size=30):
        """Print a town dot and name on a copy of a map image."""
        out = image.copy()
        d = ImageDraw.Draw(out)
        x, y = self.xy(lon, lat)
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=THREAD, outline=(250, 244, 230), width=3)
        dx = 18 if side == "right" else -18
        d.text((x + dx, y), name, font=font(size, "serifbold"), fill=INK, anchor="lm" if side == "right" else "rm",
               stroke_width=4, stroke_fill=(232, 222, 198))
        return out
