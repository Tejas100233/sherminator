"""What the three traps cost on this computer. Processor time, middle value of several draws."""
import statistics
import time

import skia

import skia_fastdraw as fd

W, H = 1920, 1080


def picture(w, h):
    s = skia.Surface(w, h)
    c = s.getCanvas()
    c.clear(0)
    c.drawOval(skia.Rect.MakeWH(w, h), skia.Paint(Color=skia.Color(200, 60, 40), AntiAlias=True))
    return s.makeImageSnapshot()


def clock(fn, n=7):
    fn()
    out = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        out.append((time.perf_counter() - t) * 1000)
    return statistics.median(out)


def row(name, before, after):
    a, b = clock(before), clock(after)
    print(f"| {name} | {a:.1f} ms | {b:.1f} ms | {a / b:.0f}x |")


def rotated(c, im):
    c.save()
    c.translate(960, 540)
    c.rotate(3)
    c.scale(0.9, 0.9)
    c.drawImage(im, -im.width() / 2, -im.height() / 2, fd.LINEAR, skia.Paint(AntiAlias=True))
    c.restore()


if __name__ == "__main__":
    fast, usual = fd.ArraySurface(W, H), skia.Surface(W, H)
    unpremul = skia.Surface(fd.np.zeros((H, W, 4), fd.np.uint8), colorType=skia.kBGRA_8888_ColorType)
    big, face, r = picture(3600, 2200), picture(900, 900), skia.Rect.MakeXYWH(-480, -340, 2880, 1760)
    print(f"skia-python {skia.__version__}, 1920x1080\n\n| Draw | Usual way | skia-fastdraw | Faster |\n|---|---|---|---|")
    row("Large picture onto a NumPy-backed surface", lambda: unpremul.getCanvas().drawImageRect(big, r, fd.LINEAR), lambda: fast.canvas().drawImageRect(big, r, fd.LINEAR))
    row("Large background, mipmapped", lambda: usual.getCanvas().drawImageRect(big, r, fd.MIPMAP), lambda: fd.draw_background(fast.canvas(), big, r))
    row("900 px picture turned 3 degrees", lambda: rotated(usual.getCanvas(), face), lambda: fd.draw_image(fast.canvas(), face, 960, 540, 0.9, 3))
