# evidence-table

Lay photographs, typed notes and maps on a dark desk, then send one camera gliding over them.

```
pip install pillow numpy matplotlib
python example.py still 2.5    # one picture, example.png
python example.py              # four seconds of video, example.mp4 (needs ffmpeg)
```

## How it works

- `engine.py`: the desk, the items on it, the camera, red thread, hand-drawn circles and underlines, light, grain and captions.
- `lens.py`: tilted perspective, a soft far edge and motion blur.
- `maps.py`: printed-looking maps from [Natural Earth](https://www.naturalearthdata.com/) coastlines (public domain). Put `land.geojson` and `states.geojson` in `mapdata/`.

```python
import engine as e, lens

table = e.Table()
table.add(e.tag("THE FIRST CLUE"), 0, 0, angle=-3, t0=0.4)   # what, x, y, when it lands
table.look(0, 0, 0, 1.1)                                     # time, x, y, zoom
picture = e.finish(lens.view(table, 1.0), 1.0)               # a Pillow image at 1 second
```

## Narration

Run your script from a project folder that has `narration3/01.wav` with `01.json`, `02.wav` with `02.json` and so on. Each JSON file holds `{"words": [[seconds, "word", ends_sentence], ...]}`. Then `e.at(2, "river")` gives the moment "river" is spoken in block 2, and `e.captions(picture, t)` draws the words. Without narration, everything else still works.

## Limits

It renders at 1920x1080 and 24 frames a second, and it is not real time. Fonts are Georgia and Courier New on Windows, and DejaVu elsewhere.
