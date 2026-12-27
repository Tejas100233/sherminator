"""Every fast path has to give the same picture as plain Skia. Run: python -m unittest"""
import unittest

import cv2
import numpy as np
import skia

import skia_fastdraw as fd

W, H = 640, 360


def picture(size=300):
    s = skia.Surface(size, size)
    c = s.getCanvas()
    c.clear(0)
    c.drawCircle(size / 2, size / 2, size * 0.42, skia.Paint(Color=skia.Color(200, 40, 40), AntiAlias=True))
    for i in range(0, size, 12):
        c.drawLine(size * 0.2, i, size * 0.8, i + 9, skia.Paint(Color=skia.Color(240, 230, 210), StrokeWidth=3, AntiAlias=True))
    return s.makeImageSnapshot()


def plain(draw):
    s = skia.Surface(W, H)
    c = s.getCanvas()
    c.clear(skia.Color(20, 24, 30))
    draw(c)
    return s.toarray(colorType=skia.kBGRA_8888_ColorType)[..., :3]


def fast(draw):
    s = fd.ArraySurface(W, H)
    c = s.canvas()
    c.clear(skia.Color(20, 24, 30))
    draw(c)
    return s.array[..., :3].copy()


def slow_draw(c, im, x, y, k, rot, alpha=1.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(k, k)
    c.drawImage(im, -im.width() / 2, -im.height() / 2, fd.LINEAR, skia.Paint(AntiAlias=True, Alphaf=alpha))
    c.restore()


class SamePicture(unittest.TestCase):
    def close(self, a, b, least=38):
        self.assertGreater(cv2.PSNR(np.ascontiguousarray(a), np.ascontiguousarray(b)), least)

    def test_rotated(self):
        im = picture()
        for rot in (-170, -33, -2.5, 0, 1, 45, 90):
            for k in (0.6, 1.0, 1.4):
                with self.subTest(rot=rot, k=k):
                    self.close(plain(lambda c: slow_draw(c, im, 300, 170, k, rot)), fast(lambda c: fd.draw_image(c, im, 300, 170, k, rot)))

    def test_alpha_and_edge_of_canvas(self):
        im = picture()
        self.close(plain(lambda c: slow_draw(c, im, 20, 350, 1, 12, 0.4)), fast(lambda c: fd.draw_image(c, im, 20, 350, 1, 12, 0.4)))

    def test_camera_and_clip(self):
        im = picture()

        def scene(draw):
            def go(c):
                c.clipRect(skia.Rect.MakeLTRB(100, 60, 420, 300))
                c.translate(30, 10)
                c.rotate(4)
                c.scale(1.1, 1.1)
                draw(c)
            return go
        self.close(plain(scene(lambda c: slow_draw(c, im, 230, 150, 1, 7))), fast(scene(lambda c: fd.draw_image(c, im, 230, 150, 1, 7))))

    def test_outside_draws_nothing_and_matrix_is_restored(self):
        im = picture()
        s = fd.ArraySurface(W, H)
        c = s.canvas()
        before = c.getSaveCount()
        fd.draw_image(c, im, 5000, 5000, 1, 10)
        self.assertEqual(s.array.max(), 0)
        self.assertEqual(c.getSaveCount(), before)
        self.assertTrue(c.getTotalMatrix().isIdentity())

    def test_background(self):
        im = picture(1200)
        r = skia.Rect.MakeXYWH(-100, -300, 1000, 1000)
        self.close(plain(lambda c: c.drawImageRect(im, r, fd.MIPMAP)), fast(lambda c: fd.draw_background(c, im, r)), 28)

    def test_cache_is_bounded(self):
        fd.clear_cache()
        s = fd.ArraySurface(W, H)
        for _ in range(fd.CACHE_ITEMS + 5):
            fd.draw_image(s.canvas(), picture(20), 50, 50, 1, 5)
        self.assertLessEqual(len(fd._pixels), fd.CACHE_ITEMS)


if __name__ == "__main__":
    unittest.main()
