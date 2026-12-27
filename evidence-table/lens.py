"""The camera over the table: tilted perspective, shallow focus and motion blur.

Applied to the flat table picture, so item positions stay as they are.
"""
import math

import numpy as np
from PIL import Image, ImageChops

import engine as e

W, H = e.W, e.H

# (pitch, yaw): pitch leans the table away, yaw turns it left or right. Shots take these in turn.
ANGLES = [(0.085, 0.00), (0.030, 0.065), (0.105, -0.040), (0.000, -0.070), (0.070, 0.050), (0.110, 0.000),
          (0.040, -0.060)]


def _state(table, t):
    """Pitch and yaw at time t: eased from one shot's angle to the next, then slowly settling."""
    keys = table.shots
    i = 0
    while i + 1 < len(keys) and keys[i + 1][0] <= t:
        i += 1

    def angle(k):
        pitch, yaw = ANGLES[k % len(ANGLES)]
        if keys[k][3] > 1.4 or keys[k][3] < 0.3:  # reading a page, or looking at the whole table: keep it flat
            pitch, yaw = pitch * 0.3, yaw * 0.3
        return np.array([pitch, yaw])

    start, *_, move = keys[i]
    now = angle(i)
    if i and t < start + move:
        before = angle(i - 1)
        return before + (now - before) * e.smooth((t - start) / move)
    settle = 1 - 0.55 * e.smooth((t - start - move) / 6.0)  # the lens keeps creeping while we read
    return now * settle


def _coefficients(quad):
    """PIL perspective coefficients mapping the output rectangle onto the source quad."""
    matrix, values = [], []
    for (x, y), (u, v) in zip(((0, 0), (W, 0), (W, H), (0, H)), quad):
        matrix.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        matrix.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        values += [u, v]
    return np.linalg.solve(np.array(matrix, float), np.array(values, float))


_focus_mask = None


def _mask():
    """Sharp almost everywhere; only the far (top) edge falls soft, so nothing to be read is blurred."""
    global _focus_mask
    if _focus_mask is None:
        y = np.linspace(0, 1, H // 4)
        soft = np.clip((0.14 - y) / 0.14, 0, 1)
        _focus_mask = Image.fromarray((np.clip(soft, 0, 1) * 255).astype(np.uint8)[:, None]).resize((W, H))
    return _focus_mask


def view(table, t):
    canvas = table.render(t)
    pitch, yaw = _state(table, t)

    # every part of the quad stays inside the flat picture, so there are never black edges
    low, side = max(0.0, pitch), abs(yaw)
    left = H * side * 0.55 if yaw > 0 else 0.0
    right = H * side * 0.55 if yaw < 0 else 0.0
    quad = [(0, left), (W, right),
            (W * (1 - low / 2), H - right - H * low * 0.35), (W * low / 2, H - left - H * low * 0.35)]
    if low > 0.002 or side > 0.002:
        canvas = canvas.transform((W, H), Image.PERSPECTIVE, _coefficients(quad), Image.BICUBIC)

    strength = e.clamp((pitch + side) / 0.09)
    if strength > 0.05:
        soft = canvas.resize((W // 2, H // 2), Image.BILINEAR).resize((W, H), Image.BICUBIC)
        canvas.paste(soft, (0, 0), _mask().point(lambda v: int(v * strength)))

    # motion blur along the direction of travel during fast moves
    x0, y0, z0, _ = table.camera(t - 0.5 / e.FPS)
    x1, y1, z1, _ = table.camera(t + 0.5 / e.FPS)
    dx, dy = (x1 - x0) * z1, (y1 - y0) * z1
    speed = math.hypot(dx, dy)
    if speed > 14:
        reach = min(speed * 0.55, 70)
        base = canvas
        for n, k in enumerate((-0.5, -0.25, 0.25, 0.5), 2):
            shifted = ImageChops.offset(base, int(dx / speed * reach * k), int(dy / speed * reach * k))
            canvas = Image.blend(canvas, shifted, 1 / n)
    return canvas
