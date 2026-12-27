# skia-fastdraw

Fast picture drawing for [skia-python](https://github.com/skia-python/skia-python) on the CPU.

It came out of rendering a 15-minute, 48 fps film in Python on a four-core desktop. Frames took about a second each. Profiling showed that three ways of calling Skia used most of that time, so this small module avoids them.

| Draw | Usual way | skia-fastdraw | Faster |
|---|---|---|---|
| Large picture onto a NumPy-backed surface | 752.7 ms | 14.9 ms | 50x |
| Large background, mipmapped | 1028.3 ms | 24.9 ms | 41x |
| 900 px picture turned 3 degrees | 323.1 ms | 4.5 ms | 72x |

Measured with skia-python 144.1 at 1920x1080 on an Intel i5-7500 under Windows 10, while other work was running. Your numbers will differ: run `python benchmark.py`.

## Install

```
pip install "https://github.com/Tejas100233/sherminator/archive/refs/heads/main.zip#subdirectory=skia-fastdraw"
```

Or copy `skia_fastdraw.py` into your project.

## Use

```python
import skia
import skia_fastdraw as fd

surface = fd.ArraySurface(1920, 1080)
canvas = surface.canvas()
canvas.clear(skia.ColorWHITE)

picture = skia.Image.open("photo.png")
fd.draw_background(canvas, picture, skia.Rect.MakeWH(1920, 1080))
fd.draw_image(canvas, picture, 960, 540, scale=0.5, rotation=3, alpha=0.9)

frame = surface.array      # BGRA, premultiplied; pass it to OpenCV or pipe it to ffmpeg
```

## The three traps

1. **Unpremultiplied surfaces.** `skia.Surface(array)` was about 50 times slower than a premultiplied one in this test. `ArraySurface` uses `MakeRasterDirect` with premultiplied alpha.
2. **Mipmaps on big pictures.** Mipmapped sampling can rebuild the small copies on every draw. `draw_background` skips them while the picture is shown near its own size.
3. **Rotated pictures.** A turned `drawImage` was about 70 times slower than handing the turn to OpenCV. `draw_image` lets `cv2.warpAffine` do it, then places the result straight.

## Limits

- CPU raster only. It does nothing for GPU surfaces.
- Bilinear sampling. When you shrink a picture a lot, make a smaller copy first or it will shimmer.
- `draw_image` keeps the pixels of the last 90 pictures in memory. Call `clear_cache()` to free them.
- Perspective falls back to plain Skia.

## Tests

`python -m unittest` compares each fast path with plain Skia, pixel by pixel, for several angles, sizes, clips and transparencies.

## Licence

MIT
