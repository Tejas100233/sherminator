"""Fast picture drawing for skia-python on the CPU.

Three traps make raster drawing in skia-python far slower than it needs to be. This module avoids them:

1. ``skia.Surface(array)`` is unpremultiplied. ``ArraySurface`` draws into a NumPy array through a premultiplied surface.
2. Mipmapped sampling can rebuild the small copies of a large picture on every draw. ``draw_background`` uses plain
   linear sampling while the picture is shown near its own size.
3. A rotated ``drawImage`` can take many times longer than a straight one. ``draw_image`` lets OpenCV rotate the
   picture and only asks Skia to lay the result down.

Run ``python benchmark.py`` to see what each one costs on your own computer.
"""
import collections
import math

import cv2
import numpy as np
import skia

__version__ = "0.1.0"
__all__ = ["ArraySurface", "draw_image", "draw_background", "clear_cache"]

LINEAR = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kNone)
MIPMAP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
NEAREST = skia.SamplingOptions(skia.FilterMode.kNearest)
CACHE_ITEMS = 90
_pixels = collections.OrderedDict()


class ArraySurface:
    """A raster surface that draws straight into ``self.array`` (height x width x 4, BGRA, premultiplied)."""

    def __init__(self, width, height):
        self.width, self.height = int(width), int(height)
        self.array = np.zeros((self.height, self.width, 4), np.uint8)
        info = skia.ImageInfo.Make(self.width, self.height, skia.kBGRA_8888_ColorType, skia.kPremul_AlphaType)
        self.surface = skia.Surface.MakeRasterDirect(info, self.array, self.width * 4)

    def canvas(self):
        return self.surface.getCanvas()


def clear_cache():
    """Forget the picture pixels kept by ``draw_image``."""
    _pixels.clear()


def _array_of(image):
    key = image.uniqueID()
    found = _pixels.get(key)
    if found is not None:
        _pixels.move_to_end(key)
        return found
    w, h = image.width(), image.height()
    found = np.zeros((h, w, 4), np.uint8)
    info = skia.ImageInfo.Make(w, h, skia.kBGRA_8888_ColorType, skia.kPremul_AlphaType)
    if not image.readPixels(info, found, w * 4, 0, 0):
        raise ValueError("could not read the pixels of this image")
    _pixels[key] = found
    while len(_pixels) > CACHE_ITEMS:
        _pixels.popitem(last=False)
    return found


def _paint(alpha, color_filter):
    paint = skia.Paint(AntiAlias=True, Alphaf=max(0.0, min(1.0, alpha)))
    if color_filter is not None:
        paint.setColorFilter(color_filter)
    return paint


def draw_image(canvas, image, x, y, scale=1.0, rotation=0.0, alpha=1.0, color_filter=None):
    """Draw ``image`` centred on (x, y), scaled and rotated (degrees), under the canvas's current matrix and clip."""
    w, h = image.width(), image.height()
    canvas.save()
    try:
        canvas.translate(x, y)
        canvas.rotate(rotation)
        canvas.scale(scale, scale)
        m = canvas.getTotalMatrix()
        if m.hasPerspective() or abs(m.getSkewX()) + abs(m.getSkewY()) < 1e-7:
            canvas.drawImage(image, -w / 2, -h / 2, LINEAR, _paint(alpha, color_filter))
            return
        a = np.array([[m.getScaleX(), m.getSkewX(), 0.0], [m.getSkewY(), m.getScaleY(), 0.0]])
        a[0, 2] = m.getTranslateX() - a[0, 0] * w / 2 - a[0, 1] * h / 2
        a[1, 2] = m.getTranslateY() - a[1, 0] * w / 2 - a[1, 1] * h / 2
        corners = a[:, :2] @ np.array([[0, w, 0, w], [0, 0, h, h]], float) + a[:, 2:]
        clip = canvas.getDeviceClipBounds()
        x0 = max(clip.left(), math.floor(corners[0].min()) - 1)
        y0 = max(clip.top(), math.floor(corners[1].min()) - 1)
        x1 = min(clip.right(), math.ceil(corners[0].max()) + 1)
        y1 = min(clip.bottom(), math.ceil(corners[1].max()) + 1)
        if x1 <= x0 or y1 <= y0:
            return
        a[:, 2] += (a[:, 0] + a[:, 1]) * 0.5 - 0.5 - np.array([x0, y0])  # both libraries count pixel centres differently
        patch = cv2.warpAffine(_array_of(image), a, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        canvas.resetMatrix()
        laid = skia.Image.fromarray(patch, colorType=skia.kBGRA_8888_ColorType,
                                    alphaType=skia.kPremul_AlphaType, copy=False)
        canvas.drawImage(laid, x0, y0, NEAREST, _paint(alpha, color_filter))
    finally:
        canvas.restore()


def draw_background(canvas, image, rect, smallest_scale=0.55):
    """Draw a large picture into ``rect``; mipmaps are used only when it is shrunk below ``smallest_scale``."""
    m = canvas.getTotalMatrix()
    shown = math.sqrt(abs(m.getScaleX() * m.getScaleY() - m.getSkewX() * m.getSkewY())) * rect.width() / image.width()
    canvas.drawImageRect(image, rect, LINEAR if shown > smallest_scale else MIPMAP)
