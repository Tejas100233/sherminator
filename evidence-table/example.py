"""Four seconds of a camera gliding over a desk. Needs pillow, numpy, matplotlib and ffmpeg on the PATH.

python example.py            writes example.mp4
python example.py still 2.5  writes example.png, the picture at 2.5 seconds
"""
import subprocess
import sys

import engine as e
import lens


def build():
    table = e.Table()
    table.add(e.sheet(900, 620, 5), 0, 0, angle=-2, style="none")
    table.add(e.tag("THE FIRST CLUE"), -120, -160, angle=-3, t0=0.4)
    table.add(e.sheet(560, 700, 9), 1700, 260, angle=4, style="none")
    table.add(e.tag("THE SECOND"), 1690, 90, angle=2, t0=2.2, style="slide")
    table.thread(1.4, [(-120, -212), (900, -110), (1690, 34)])
    table.circle(2.9, 1690, 90, 210, 70)
    table.look(0, 0, -40, 1.1, move=0.01)
    table.look(1.5, 1690, 180, 1.2, move=1.4)
    return table


def frame(table, t):
    return e.finish(lens.view(table, t), t)


if __name__ == "__main__":
    table = build()
    if sys.argv[1:2] == ["still"]:
        frame(table, float(sys.argv[2])).save("example.png")
    else:
        out = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{e.W}x{e.H}",
                                "-r", str(e.FPS), "-i", "-", "-pix_fmt", "yuv420p", "example.mp4"], stdin=subprocess.PIPE)
        for i in range(4 * e.FPS):
            out.stdin.write(frame(table, i / e.FPS).tobytes())
        out.stdin.close()
        sys.exit(out.wait())