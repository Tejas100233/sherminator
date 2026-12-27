"""The case table: a large dark desk, evidence laid across it, and one camera gliding over it.

World units are screen pixels at zoom 1. Items are placed once and stay on the table.
"""
import json
import math
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H, FPS = 1920, 1080, 24
ROOT = Path.cwd()  # your project folder: archive/, footage/, narration3/ and mapdata/ live here
ARCHIVE, FOOTAGE, NAR = ROOT / "archive", ROOT / "footage", ROOT / "narration3"
Image.MAX_IMAGE_PIXELS = None

INK = (46, 36, 28)
PAPER = (233, 225, 206)
AMBER = (232, 176, 72)
THREAD = (156, 48, 40)
CHALK = (236, 232, 222)


# ------------------------------------------------------------------ timing
def _timing():
    count = len(list(NAR.glob("*.wav")))
    durations, words = [], []
    for i in range(1, count + 1):
        with wave.open(str(NAR / f"{i:02d}.wav")) as f:
            seconds = f.getnframes() / f.getframerate()
        durations.append(seconds + (0.25 if i <= 4 else 0.95))
        words.append(json.loads((NAR / f"{i:02d}.json").read_text(encoding="utf-8"))["words"])
    starts = [sum(durations[:i]) for i in range(count)]
    return starts, durations, words


START, DUR, WORDS = _timing()
TOTAL = sum(DUR) + 4.0  # hold on the last picture


def _plain(word):
    return "".join(ch for ch in word.lower() if ch.isalnum())


def at(block, word=None, nth=0):
    """Absolute time: the start of a block, or the moment a word in it is spoken."""
    if word is None:
        return START[block - 1]
    hits = [t for t, w, _ in WORDS[block - 1] if _plain(w) == _plain(word)]
    assert len(hits) > nth, f"block {block}: {word!r} #{nth} not in {[w for _, w, _ in WORDS[block - 1]]}"
    return START[block - 1] + hits[nth]


# ------------------------------------------------------------------ small helpers
def clamp(x, lo=0.0, hi=1.0):
    return min(max(x, lo), hi)


def smooth(x):
    x = clamp(x)
    return x * x * x * (x * (x * 6 - 15) + 10)


def ease_out(x):
    return 1 - (1 - clamp(x)) ** 3


@lru_cache(maxsize=None)
def font(size, kind="regular"):
    import matplotlib
    dejavu = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    windows = Path(r"C:\Windows\Fonts")
    paths = {"regular": dejavu / "DejaVuSans.ttf", "bold": dejavu / "DejaVuSans-Bold.ttf",
            "serif": windows / "georgia.ttf", "serifbold": windows / "georgiab.ttf",
            "type": windows / "cour.ttf", "typebold": windows / "courbd.ttf"}
    spare = {"serif": "DejaVuSerif.ttf", "serifbold": "DejaVuSerif-Bold.ttf", "type": "DejaVuSansMono.ttf", "typebold": "DejaVuSansMono-Bold.ttf"}
    path = paths[kind] if paths[kind].exists() else dejavu / spare[kind]
    return ImageFont.truetype(str(path), size)


@lru_cache(maxsize=None)
def photo(key):
    return Image.open(ARCHIVE / f"{key}.png").convert("RGB")


@lru_cache(maxsize=None)
def paper_noise(w, h, seed=1):
    rng = np.random.default_rng(seed)
    coarse = Image.fromarray(rng.integers(226, 256, (max(2, h // 40), max(2, w // 40))).astype(np.uint8))
    fine = Image.fromarray(rng.integers(236, 256, (h, w)).astype(np.uint8))
    return ImageChops.multiply(coarse.resize((w, h), Image.BICUBIC), fine).convert("RGB")


def toned(im):
    """One grade for every photograph so eras and sources sit together: soft black and white, warm."""
    grey = ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=0.5)
    return ImageOps.colorize(grey, (16, 13, 11), (232, 224, 208), mid=(122, 112, 100))


def prepare_print(im, width, caption="", border=22, tone=True, crop=None, ratio=None):
    """A photograph as a physical print. crop is (x0, y0, x1, y1) as fractions."""
    if crop:
        im = im.crop((int(crop[0] * im.width), int(crop[1] * im.height), int(crop[2] * im.width), int(crop[3] * im.height)))
    if ratio:
        im = ImageOps.fit(im, (im.width, int(im.width / ratio)), Image.LANCZOS, centering=(0.5, 0.4))
    height = int(im.height * width / im.width)
    im = im.resize((width, height), Image.LANCZOS)
    if tone:
        im = toned(im)
    bottom = border + (64 if caption else 0)
    card = ImageChops.multiply(Image.new("RGB", (width + border * 2, height + border + bottom), (240, 235, 222)),
                               paper_noise(width + border * 2, height + border + bottom, 3))
    card.paste(im, (border, border))
    if caption:
        ImageDraw.Draw(card).text((card.width / 2, card.height - bottom / 2 - 2), caption, font=font(30, "type"),
                                  fill=INK, anchor="mm")
    return card.convert("RGBA")


def sheet(w, h, seed=2, colour=PAPER):
    return ImageChops.multiply(Image.new("RGB", (w, h), colour), paper_noise(w, h, seed)).convert("RGBA")


def tag(text, size=34):
    """A small typed label on a slip of paper."""
    f = font(size, "typebold")
    w = int(f.getlength(text)) + 44
    out = sheet(w, size + 30, len(text))
    ImageDraw.Draw(out).text((22, (size + 30) / 2), text, font=f, fill=INK, anchor="lm")
    return out


# ------------------------------------------------------------------ items
class Item:
    """Something lying on the table.

    img      RGBA image, or a function (t) -> RGBA for things that move
    x, y     centre in world units
    w        width in world units
    t0       when it arrives; t1 when it is lifted away
    style    'drop' (lands), 'fade', 'slide' (from the side), 'none'
    """

    def __init__(self, img, x, y, w=None, angle=0.0, t0=0.0, t1=1e9, style="drop", shadow=True, z=0, key=None):
        self.img, self.x, self.y, self.angle = img, x, y, angle
        self.t0, self.t1, self.style, self.shadow, self.z = t0, t1, style, shadow, z
        self._mips = None
        first = img(t0) if callable(img) else img
        self.iw, self.ih = first.size
        self.w = w or self.iw
        self.h = self.w * self.ih / self.iw

    def image(self, t, scale_on_screen):
        if callable(self.img):
            return self.img(t)
        if self._mips is None:
            self._mips = [self.img]
            while self._mips[-1].width > 160 and len(self._mips) < 5:
                last = self._mips[-1]
                self._mips.append(last.resize((last.width // 2, last.height // 2), Image.LANCZOS))
        level = 0
        need = scale_on_screen * self.w
        while level + 1 < len(self._mips) and self._mips[level + 1].width >= need * 0.95:
            level += 1
        return self._mips[level]


def paste_affine(canvas, img, cx, cy, width_px, angle, alpha=1.0):
    """Draw img centred at screen (cx, cy), width_px wide, rotated, clipping to the screen."""
    s = width_px / img.width
    if s <= 0.001 or alpha <= 0.003:
        return
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    hw, hh = img.width * s / 2, img.height * s / 2
    xs = [cx + ca * px - sa * py for px, py in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
    ys = [cy + sa * px + ca * py for px, py in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
    x0, y0 = max(0, int(math.floor(min(xs)))), max(0, int(math.floor(min(ys))))
    x1, y1 = min(W, int(math.ceil(max(xs)))), min(H, int(math.ceil(max(ys))))
    if x1 <= x0 or y1 <= y0:
        return
    # inverse map: output pixel -> source pixel
    ox, oy = x0 - cx, y0 - cy
    matrix = (ca / s, sa / s, (ca * ox + sa * oy) / s + img.width / 2,
              -sa / s, ca / s, (-sa * ox + ca * oy) / s + img.height / 2)
    patch = img.transform((x1 - x0, y1 - y0), Image.AFFINE, matrix, resample=Image.BILINEAR)
    mask = patch.getchannel("A")
    if alpha < 1:
        mask = mask.point(lambda v: int(v * alpha))
    canvas.paste(patch, (x0, y0), mask)


@lru_cache(maxsize=None)
def _shadow_tile():
    tile = Image.new("L", (240, 180), 0)
    ImageDraw.Draw(tile).rounded_rectangle((30, 30, 210, 150), 8, fill=165)
    black = Image.new("RGBA", tile.size, (0, 0, 0, 0))
    black.putalpha(tile.filter(ImageFilter.GaussianBlur(12)))
    return black


class Table:
    def __init__(self):
        self.items = []
        self.shots = []    # (time, x, y, zoom, roll, move_seconds)
        self.threads = []  # (t0, seconds, [(x, y), ...])
        self.marks = []    # hand-drawn attention guides (kind, t0, seconds, geometry)
        self.thumps = []   # times of a soft sound

    # -------- building
    def add(self, *args, **kw):
        item = Item(*args, **kw)
        self.items.append(item)
        return item

    def look(self, t, x, y, zoom=1.0, roll=0.0, move=2.0):
        """From time t the camera travels (over `move` seconds) to this view."""
        if zoom > 0.5:
            y += 55 / zoom  # keeps the lower edge clear of the captions
        self.shots.append((t, x, y, zoom, roll, move))

    def thread(self, t, points, seconds=1.4):
        self.threads.append((t, seconds, points))

    def circle(self, t, x, y, rx, ry, seconds=0.9, t1=1e9):
        self.marks.append(("circle", t, seconds, (x, y, rx, ry), t1))

    def underline(self, t, x0, y0, x1, y1, seconds=0.7, t1=1e9):
        self.marks.append(("line", t, seconds, (x0, y0, x1, y1), t1))

    def highlight(self, t, x0, y0, x1, y1, seconds=0.9, t1=1e9):
        self.marks.append(("light", t, seconds, (x0, y0, x1, y1), t1))

    # -------- camera
    def camera(self, t):
        """Position of the camera: eased moves between shots, with a slow drift in between."""
        if not hasattr(self, "_keys"):
            self.shots.sort(key=lambda s: s[0])
            self._keys = self.shots
        keys = self._keys
        i = 0
        while i + 1 < len(keys) and keys[i + 1][0] <= t:
            i += 1

        def held(k, when):
            start, x, y, zoom, roll, move = keys[k]
            drift = max(0.0, when - start - move)
            return np.array([x, y, math.log(zoom) + 0.012 * min(drift, 9.0), roll + 0.08 * min(drift, 9.0)])

        start, x, y, zoom, roll, move = keys[i]
        if i == 0 or t >= start + move:
            x, y, lz, roll = held(i, t)
        else:
            a, b = held(i - 1, start), np.array([x, y, math.log(zoom), roll])
            k = smooth((t - start) / move)
            v = a + (b - a) * k
            # pull back a little during long journeys so the move can be followed
            travel = math.hypot(b[0] - a[0], b[1] - a[1])
            distance = travel * math.exp(min(a[2], b[2])) / W
            v[2] -= math.sin(math.pi * k) * min(0.55, max(0.0, distance - 0.6) * 0.35)
            if travel > 250:  # swing in on a curve and bank into it, one way then the other
                side = 1 if i % 2 else -1
                bow = math.sin(math.pi * k) * min(0.16 * travel, 320) * side
                v[0] += -(b[1] - a[1]) / travel * bow
                v[1] += (b[0] - a[0]) / travel * bow
                v[3] += math.sin(math.pi * k) * 2.2 * side
            x, y, lz, roll = v
        return x, y, math.exp(lz), roll

    # -------- drawing
    def render(self, t):
        cx, cy, zoom, roll = self.camera(t)
        a = math.radians(-roll)
        ca, sa = math.cos(a), math.sin(a)

        def screen(wx, wy):
            dx, dy = (wx - cx) * zoom, (wy - cy) * zoom
            return W / 2 + ca * dx - sa * dy, H / 2 + sa * dx + ca * dy

        canvas = self._surface(cx, cy, zoom, roll)
        for item in sorted(self.items, key=lambda i: (i.z, i.t0)):
            if not (item.t0 <= t <= item.t1 + 0.6):
                continue
            age = t - item.t0
            sx, sy = screen(item.x, item.y)
            reach = max(item.w, item.h) * zoom
            if sx + reach < 0 or sx - reach > W or sy + reach < 0 or sy - reach > H:
                continue
            alpha, lift, dx, spin = 1.0, 0.0, 0.0, 0.0
            if item.style == "drop":
                k = ease_out(age / 0.85)
                alpha, lift, spin = clamp(age / 0.3), 1 - k, 5 * (1 - k)
            elif item.style == "fade":
                alpha = smooth(age / 1.0)
            elif item.style == "slide":
                k = ease_out(age / 1.1)
                alpha, dx = clamp(age / 0.4), (1 - k) * 420
            if t > item.t1:
                alpha *= 1 - clamp((t - item.t1) / 0.6)
            width = item.w * zoom * (1 + 0.14 * lift)
            angle = item.angle - roll + spin
            sx += dx * zoom
            if item.shadow and alpha > 0.05:
                off = (16 + 80 * lift) * zoom
                self._soft_shadow(canvas, sx + off * 0.6, sy + off, width, item.h / item.w, angle, alpha * (1 - 0.4 * lift))
            paste_affine(canvas, item.image(t, zoom), sx, sy - 14 * lift * zoom, width, angle, alpha)
        self._draw_marks(canvas, t, screen, zoom)
        self._draw_threads(canvas, t, screen, zoom)
        return canvas

    def _soft_shadow(self, canvas, sx, sy, width, ratio, angle, alpha):
        tile = self._shadow_for(round(clamp(ratio, 0.06, 4.0), 2))
        paste_affine(canvas, tile, sx, sy, width * tile.width / 200, angle, alpha)

    @staticmethod
    @lru_cache(maxsize=256)
    def _shadow_for(ratio):
        h = max(4, int(200 * ratio))
        mask = Image.new("L", (260, h + 60), 0)
        ImageDraw.Draw(mask).rectangle((30, 30, 230, 30 + h), fill=150)
        out = Image.new("RGBA", mask.size, (0, 0, 0, 0))
        out.putalpha(mask.filter(ImageFilter.GaussianBlur(11)))
        return out

    def _surface(self, cx, cy, zoom, roll):
        """The table top: dark leather that moves with the camera."""
        tile = _leather()
        size = tile.width
        ys, xs = _grid()
        a = math.radians(roll)
        ca, sa = math.cos(a), math.sin(a)
        dx, dy = (xs - W / 4) * 2 / zoom, (ys - H / 4) * 2 / zoom
        u = ((cx + ca * dx - sa * dy) * 0.5).astype(np.int32) % size
        v = ((cy + sa * dx + ca * dy) * 0.5).astype(np.int32) % size
        arr = np.asarray(tile)[v, u]
        flat = clamp((0.4 - zoom) / 0.3)
        if flat:
            arr = (arr * (1 - 0.85 * flat) + np.array([31, 28, 27]) * 0.85 * flat).astype(np.uint8)
        return Image.fromarray(arr).resize((W, H), Image.BILINEAR)

    def _draw_marks(self, canvas, t, screen, zoom):
        for kind, t0, seconds, geo, t1 in self.marks:
            if t < t0 or t > t1 + 0.5:
                continue
            k = smooth((t - t0) / seconds)
            fade = 1 - clamp((t - t1) / 0.5) if t > t1 else 1.0
            if kind == "light":
                x0, y0, x1, y1 = geo
                (sx0, sy0), (sx1, sy1) = screen(x0, y0), screen(x0 + (x1 - x0) * k, y1)
                box = [int(min(sx0, sx1)), int(min(sy0, sy1)), int(max(sx0, sx1)), int(max(sy0, sy1))]
                box = [max(0, box[0]), max(0, box[1]), min(W, box[2]), min(H, box[3])]
                if box[2] - box[0] > 1 and box[3] - box[1] > 1:
                    region = canvas.crop(box)
                    tint = ImageChops.multiply(region, Image.new("RGB", region.size, (255, 214, 92)))
                    canvas.paste(Image.blend(region, tint, fade), box)
                continue
            d = ImageDraw.Draw(canvas)
            width = max(3, int(6 * min(zoom, 1.4)))
            colour = tuple(int(c * fade + 40 * (1 - fade)) for c in AMBER)
            if kind == "circle":
                x, y, rx, ry = geo
                pts = []
                for i in range(int(2 + 70 * k)):
                    p = i / 70 * 2 * math.pi * 1.06 - 2.4
                    wobble = 1 + 0.035 * math.sin(p * 2.3 + x) + 0.02 * (i / 70)
                    pts.append(screen(x + rx * wobble * math.cos(p), y + ry * wobble * math.sin(p)))
                if fade > 0.3:
                    d.line(pts, fill=colour, width=width, joint="curve")
            else:
                x0, y0, x1, y1 = geo
                pts = [screen(x0 + (x1 - x0) * k * i / 20, y0 + (y1 - y0) * k * i / 20 + 3 * math.sin(i * 0.7)) for i in range(21)]
                if fade > 0.3 and k > 0.02:
                    d.line(pts, fill=colour, width=width, joint="curve")

    def _draw_threads(self, canvas, t, screen, zoom):
        d = ImageDraw.Draw(canvas)
        for t0, seconds, points in self.threads:
            if t < t0:
                continue
            k = smooth((t - t0) / seconds)
            lengths = [math.dist(points[i], points[i + 1]) for i in range(len(points) - 1)]
            left = sum(lengths) * k
            path = []
            for i, length in enumerate(lengths):
                if left <= 0:
                    break
                f = min(1.0, left / length)
                (x0, y0), (x1, y1) = points[i], points[i + 1]
                for j in range(13):
                    u = f * j / 12
                    path.append(screen(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u + math.sin(math.pi * u) * length * 0.05))
                left -= length
            if len(path) > 1:
                width = max(2, int(5 * zoom))
                d.line([(x + 3, y + 7) for x, y in path], fill=(12, 8, 6), width=width, joint="curve")
                d.line(path, fill=THREAD, width=width, joint="curve")
                for p, (wx, wy) in enumerate(points):
                    if p == 0 or k >= sum(lengths[:p]) / max(1e-6, sum(lengths)):
                        x, y = screen(wx, wy)
                        r = max(4, 11 * zoom)
                        d.ellipse((x - r, y - r, x + r, y + r), fill=(176, 148, 96), outline=(60, 45, 25), width=2)


@lru_cache(maxsize=None)
def _leather():
    size = 1024
    rng = np.random.default_rng(8)
    layers = np.zeros((size, size), np.float32)
    for cell, amount in ((128, 9.0), (32, 5.0), (8, 3.5), (3, 2.5)):
        small = rng.standard_normal((size // cell, size // cell)).astype(np.float32)
        small = np.pad(small, 2, mode="wrap")
        big = np.asarray(Image.fromarray(small).resize((small.shape[1] * cell, small.shape[0] * cell), Image.BICUBIC))
        layers += big[2 * cell:2 * cell + size, 2 * cell:2 * cell + size] * amount
    rgb = np.stack([31 + layers * 0.9, 28 + layers * 0.85, 27 + layers * 0.8], axis=-1)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))


@lru_cache(maxsize=None)
def _grid():
    return np.mgrid[0:H // 2, 0:W // 2].astype(np.float32)


# ------------------------------------------------------------------ light and texture
@lru_cache(maxsize=None)
def _lamp():
    y, x = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32)
    nx, ny = (x - W / 8) / (W / 8), (y - H / 8.4) / (H / 8)
    r = np.sqrt(nx ** 2 * 0.78 + ny ** 2 * 1.05)
    light = np.clip(1.12 - np.clip(r - 0.28, 0, None) * 0.66, 0.34, 1.12)
    rgb = np.stack([light * 1.015, light * 0.985, light * 0.945], axis=-1)
    return Image.fromarray(np.clip(rgb * 235, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)


@lru_cache(maxsize=None)
def _grain():
    rng = np.random.default_rng(4)
    return [Image.fromarray(rng.normal(128, 9, (H // 2, W // 2)).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
            .convert("RGB") for _ in range(6)]


@lru_cache(maxsize=None)
def _dust():
    dot = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    ImageDraw.Draw(dot).ellipse((14, 14, 26, 26), fill=(255, 232, 190, 110))
    return dot.filter(ImageFilter.GaussianBlur(3.5))


def finish(canvas, t):
    """Warm lamp light, drifting dust and film grain."""
    canvas = ImageChops.multiply(canvas, _lamp())
    canvas = ImageChops.add(canvas, Image.new("RGB", (W, H), (7, 5, 4)))
    rng = np.random.default_rng(12)
    for i in range(16):
        x0, y0, speed, size = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(4, 14), rng.uniform(5, 16)
        x = (x0 + speed * t + 30 * math.sin(t * 0.3 + i)) % W
        y = (y0 - speed * 0.5 * t) % H
        paste_affine(canvas, _dust(), x, y, size * 2.4, 0, 0.45 + 0.3 * math.sin(t * 0.7 + i * 2))
    return ImageChops.add(canvas, _grain()[int(t * FPS) % 6], 1.0, -128)


# ------------------------------------------------------------------ captions
@lru_cache(maxsize=None)
def _phrases():
    """Caption lines: at most six words, broken at punctuation."""
    out = []
    for block, words in enumerate(WORDS):
        line = []
        for i, (t, w, ends) in enumerate(words):
            line.append((START[block] + t, w))
            length = sum(len(x) + 1 for _, x in line)
            if ends or len(line) >= 7 or length > 38 or (len(line) >= 3 and w[-1] in ",:;.?!"):
                out.append(line)
                line = []
        if line:
            out.append(line)
    spans = []
    for i, line in enumerate(out):
        begin = line[0][0]
        following = out[i + 1][0][0] if i + 1 < len(out) else begin + 8
        spans.append((begin, min(following, line[-1][0] + 1.4), line))
    return spans


def captions(canvas, t):
    for begin, end, line in _phrases():
        if not begin - 0.05 <= t < end:
            continue
        f = font(42, "bold")
        space = f.getlength(" ")
        widths = [f.getlength(w) for _, w in line]
        total = sum(widths) + space * (len(line) - 1)
        x, y = (W - total) / 2, 1012
        box = [int(x - 26), y - 36, int(x + total + 26), y + 36]
        region = canvas.crop(box)
        shade = Image.new("L", region.size, 0)
        ImageDraw.Draw(shade).rounded_rectangle((0, 0, region.width - 1, region.height - 1), 16, fill=150)
        canvas.paste((8, 6, 5), box, shade)
        d = ImageDraw.Draw(canvas)
        for i, ((start, word), width) in enumerate(zip(line, widths)):
            upto = line[i + 1][0] if i + 1 < len(line) else end
            d.text((x, y), word, font=f, fill=(255, 206, 110) if start - 0.04 <= t < upto - 0.04 else CHALK, anchor="lm")
            x += width + space
        return


# ------------------------------------------------------------------ film
class Film:
    """A short stretch of archive footage, played inside a print on the table."""

    def __init__(self, item, start, seconds, width=960, gamma=1.0):
        self.item, self.start, self.seconds, self.width, self.gamma = item, start, seconds, width, gamma
        self.frames = None

    def frame(self, t):
        height = self.width * 3 // 4
        if self.frames is None:
            vf = (f"crop=iw*0.94:ih*0.94,scale={self.width}:{height}:force_original_aspect_ratio=increase,"
                  f"crop={self.width}:{height},fps={FPS},eq=contrast=1.08:gamma={self.gamma}")
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(self.start), "-t", str(self.seconds), "-i",
                                  str(FOOTAGE / f"{self.item}.mp4"), "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24",
                                  "-"], capture_output=True, check=True).stdout
            size = self.width * height * 3
            self.frames = [raw[i:i + size] for i in range(0, len(raw) - size + 1, size)]
        n = len(self.frames)
        i = int(max(0.0, t) * FPS) % max(1, 2 * n - 2)  # forwards then back, so it never jumps
        i = i if i < n else 2 * n - 2 - i
        return Image.frombytes("RGB", (self.width, height), self.frames[i])


def film_print(film, t0, border=22):
    """Image function for an Item: the footage with a print border."""
    height = film.width * 3 // 4
    base = ImageChops.multiply(Image.new("RGB", (film.width + border * 2, height + border * 2), (240, 235, 222)),
                               paper_noise(film.width + border * 2, height + border * 2, 3)).convert("RGBA")

    def image(t):
        out = base.copy()
        out.paste(toned(film.frame(t - t0)), (border, border))
        return out

    return image
