![Sherminator: make documentary videos in Python](images/banner.jpg)

# Sherminator

![Licence: MIT](https://img.shields.io/badge/licence-MIT-9c3028)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-2e241c)
[![tests](https://github.com/Tejas100233/sherminator/actions/workflows/tests.yml/badge.svg)](https://github.com/Tejas100233/sherminator/actions/workflows/tests.yml)

Python tools for making documentary-style videos in code, on an ordinary computer. No GPU and no video editor needed.

![A camera gliding between two notes on a desk, joined by red thread](images/demo.gif)

*Made by [`evidence-table/example.py`](evidence-table/example.py), about 40 lines of Python.*

## What's inside

| Tool | What it does |
|---|---|
| [**evidence-table**](evidence-table) | A camera gliding over a desk of photographs, notes and maps, with red thread, captions, lamp light and film grain |
| [**skia-fastdraw**](skia-fastdraw) | Draws pictures with skia-python on the CPU 41 to 72 times faster in the included benchmark |

## Try it in a minute

On GitHub, press **Code**, then **Download ZIP**, and unpack it. Then:

```
cd evidence-table
pip install pillow numpy matplotlib
python example.py still 2.5
```

Open `example.png` to see the picture. Run `python example.py` for the whole video (this needs [ffmpeg](https://ffmpeg.org/)).

## How much faster is skia-fastdraw?

| Draw | Usual way | skia-fastdraw | Faster |
|---|---|---|---|
| Large picture onto a NumPy-backed surface | 752.7 ms | 14.9 ms | **50x** |
| Large background, mipmapped | 1028.3 ms | 24.9 ms | **41x** |
| 900 px picture turned 3 degrees | 323.1 ms | 4.5 ms | **72x** |

One run at 1920x1080 on an Intel i5-7500 under Windows 10, while other work was running. The [skia-fastdraw page](skia-fastdraw) explains why, and `benchmark.py` measures your own computer.

## Where it comes from

The code was written with [Claude Code](https://claude.com/claude-code) while making real films, then pulled out and tested so other people can use it. It is new, so expect rough edges.

## Help wanted

- Run `benchmark.py` and share your numbers in an issue.
- Report anything that breaks, with your system and Python version.
- Pull requests are welcome. Please run `python -m unittest` in `skia-fastdraw` first.

## Licence

MIT, see [LICENSE](LICENSE). Use it for anything, including paid work.
