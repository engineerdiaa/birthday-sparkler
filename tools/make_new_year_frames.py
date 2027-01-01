"""Draws the New Year's show for the 128x64 OLED and writes ../new_year/new_year_frames.h.

00:00:00 bursts apart -> fireworks -> 2027 fades in and out -> "Happy New Year" is
written by a sparkler, then repeats with small fireworks behind it.
Run:  python make_new_year_frames.py [contact_sheet.png]
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
W, H, S, MS = 128, 64, 8, 50                       # MS = one frame (20 per second)
YEAR = "2027"
CLOCK_HOLD = 900                                   # 00:00:00 stays, then bursts
YEAR_IN, YEAR_FULL, YEAR_OUT, YEAR_GONE = 3600, 4600, 7600, 8600
WRITE_AT, WRITE_MS = 8800, 2400
LOOP_AT, LOOP_MS = 13000, 4000
BAYER2 = np.array([[0, 2], [3, 1]])
b4 = np.block([[4 * BAYER2, 4 * BAYER2 + 2], [4 * BAYER2 + 3, 4 * BAYER2 + 1]])
b8 = np.block([[4 * b4, 4 * b4 + 2], [4 * b4 + 3, 4 * b4 + 1]])
DITHER = np.tile((b8 + 0.5) / 64, (H // 8, W // 8))

# ---------- clock: seven-segment digits ----------
SEG = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
       "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def clock(text, colons=True):
    im = Image.new("1", (W, H)); d = ImageDraw.Draw(im)
    dw, dh, y = 15, 31, 16
    hor = lambda x, yy: [d.line((x + 2 + k, yy + j, x + dw - 3 - k, yy + j), fill=1) for j, k in ((-1, 1), (0, 0), (1, 1))]
    ver = lambda x, y0, y1: [d.line((x + j, y0 + k, x + j, y1 - k), fill=1) for j, k in ((-1, 1), (0, 0), (1, 1))]
    x = 3
    for i, c in enumerate(text):
        if c == ":":
            if colons:
                d.rectangle((x, y + 9, x + 2, y + 11), fill=1); d.rectangle((x, y + 19, x + 2, y + 21), fill=1)
            x += 3 + 4
            continue
        mid, bot = y + dh // 2, y + dh - 2
        seg = SEG[c]
        if "a" in seg: hor(x, y + 1)
        if "g" in seg: hor(x, mid)
        if "d" in seg: hor(x, bot)
        if "f" in seg: ver(x + 1, y + 3, mid - 2)
        if "b" in seg: ver(x + dw - 2, y + 3, mid - 2)
        if "e" in seg: ver(x + 1, mid + 2, bot - 2)
        if "c" in seg: ver(x + dw - 2, mid + 2, bot - 2)
        x += dw + (3 if i + 1 < len(text) and text[i + 1] != ":" else 4)
    return np.array(im)


# ---------- fireworks: everything is a function of time, so the loop has no jump ----------
# (burst ms, x, y, size, kind)
BIG = [(1500, 64, 24, 32, "peony"), (1900, 28, 24, 24, "double"), (2250, 100, 22, 27, "peony"),
       (2600, 56, 24, 32, "willow"), (2900, 22, 28, 24, "peony"), (3250, 92, 26, 34, "peony"),
       (4500, 16, 14, 16, "peony"), (5300, 112, 12, 16, "peony"), (6100, 64, 10, 18, "ring"), (6900, 20, 46, 16, "peony"),
       (7500, 108, 44, 18, "peony"), (8200, 64, 26, 26, "double")]
SMALL = [(300, 12, 12, 12, "peony"), (1100, 116, 14, 13, "peony"), (1900, 104, 52, 12, "peony"),
         (2700, 14, 50, 12, "peony"), (3500, 66, 8, 12, "peony")]          # repeats every LOOP_MS
SMALL_FROM = LOOP_AT - LOOP_MS + 1000              # first repeats already before the loop
RISE = 650
LIFE = {"peony": 1500, "ring": 1300, "double": 1600, "willow": 2100}


def fly(vx, vy, a, droop):
    k = 2.6
    s = (1 - math.exp(-k * a)) * 1.02
    return vx * s, vy * s + droop * a * a


def burst(d, a, x, y, size, kind, seed, drop_from=0.45):
    life = LIFE[kind] / 1000 * (0.75 if size < 15 else 1)
    if not 0 <= a < life:
        return
    rng = np.random.default_rng(seed)
    n = {"peony": 64, "ring": 36, "double": 76, "willow": 44}[kind]
    if size < 15: n = 20
    if a < 0.1:
        r = 2 if size < 15 else 4
        d.ellipse((x - r, y - r, x + r, y + r), fill=1)
    tail = {"willow": 0.30}.get(kind, 0.16)
    droop = {"willow": 9}.get(kind, 5) * size / 30
    for i in range(n):
        th = 2 * math.pi * (i + rng.random() * 0.8) / n
        sp = {"ring": 1.0, "willow": 0.35 + 0.65 * rng.random(),
              "double": 1.0 if i % 2 else 0.5}.get(kind, 0.4 + 0.6 * math.sqrt(rng.random())) * size
        die = life * (drop_from + (1 - drop_from) * rng.random()); tw = rng.random()
        if a > die or (a > life * 0.55 and (int(a * 1000 / MS) + int(tw * 4)) % 3 == 0):
            continue
        p = fly(sp * math.cos(th), sp * math.sin(th), a, droop)
        q = fly(sp * math.cos(th), sp * math.sin(th), max(0, a - tail * (1 - 0.5 * a / life)), droop)
        d.line((round(x + q[0]), round(y + q[1]), round(x + p[0]), round(y + p[1])), fill=1)
        if kind != "willow" and size > 15 and a < life * 0.45:
            d.point((round(x + p[0]) + 1, round(y + p[1])), fill=1)


def rocket(d, t, when, x, y):
    u = (t - (when - RISE)) / RISE
    if not 0 <= u < 1: return
    e = lambda v: 1 - (1 - max(0, v)) ** 2
    yy = lambda v: H + 2 - (H + 2 - y) * e(v)
    xx = lambda v: x + 3 * math.sin(6 * v) * (1 - v)
    d.line((round(xx(u - .1)), round(yy(u - .1)), round(xx(u)), round(yy(u))), fill=1)
    d.point((round(xx(u)) + 1, round(yy(u))), fill=1)
    if int(t / MS) % 2: d.point((round(xx(u - .18)) + 1, round(yy(u - .18))), fill=1)


ZERO = clock("00:00:00")
PIX = [(x, y) for y, x in zip(*np.nonzero(ZERO))]


def shatter(d, a):                                 # the clock's own pixels fly apart
    rng = np.random.default_rng(7)
    for x, y in PIX:
        dx, dy = x - 64 + rng.normal(0, 6), y - 31 + rng.normal(0, 9)
        sp, die = 0.5 + 1.3 * rng.random(), 0.25 + 0.85 * rng.random()
        if a > die: continue
        p = fly(dx * sp, dy * sp * 1.4, a, 22)
        d.point((round(x + p[0]), round(y + p[1])), fill=1)


def sky(t):
    im = Image.new("1", (W, H)); d = ImageDraw.Draw(im)
    if t >= CLOCK_HOLD: shatter(d, (t - CLOCK_HOLD) / 1000)
    for i, (w, x, y, s, k) in enumerate(BIG):
        rocket(d, t, w, x, y); burst(d, (t - w) / 1000, x, y, s, k, 100 + i)
    for i, (w, x, y, s, k) in enumerate(SMALL):
        base = SMALL_FROM - SMALL_FROM % LOOP_MS + w
        for r in range(-1, 6):
            b = base + r * LOOP_MS
            if b >= SMALL_FROM: burst(d, (t - b) / 1000, x, y, s, k, 200 + i)
    return np.array(im)


# ---------- lettering ----------
def big_text(parts):
    m = Image.new("L", (W * S, H * S)); d = ImageDraw.Draw(m)
    for text, font, size, x, y in parts:
        f = ImageFont.truetype("C:/Windows/Fonts/" + font, int(size * S))
        l, t, r, b = d.textbbox((0, 0), text, font=f)
        d.text((x * S - (l + r) / 2, y * S - (t + b) / 2), text, font=f, fill=255)
    a = np.array(m.resize((W, H), Image.Resampling.BOX)) > 110
    ys, xs = np.nonzero(a)
    print([p[0] for p in parts], "x", xs.min(), xs.max(), "y", ys.min(), ys.max())
    assert xs.min() > 0 and xs.max() < W - 1 and ys.min() > 0 and ys.max() < H - 1, "text runs off the screen"
    return a


grow = lambda a, n: np.array(Image.fromarray((a * 255).astype("uint8")).filter(ImageFilter.MaxFilter(n))) > 0
YEAR_INK = big_text([(YEAR, "seguibl.ttf", 53, 64, 32)])
WISH_TOP = big_text([("HAPPY", "ARIALNB.TTF", 35, 64, 17)])
WISH_BOT = big_text([("NEW YEAR", "ARIALNB.TTF", 27.5, 64, 47)])
WISH = WISH_TOP | WISH_BOT
YEAR_HALO, WISH_HALO = grow(YEAR_INK, 7), grow(WISH, 5)
XX, YY = np.meshgrid(np.arange(W), np.arange(H))


def written(t):
    """Ink so far, and where the sparkler is. Each line is written left to right."""
    u = (t - WRITE_AT) / WRITE_MS
    if u < 0: return np.zeros((H, W), bool), None
    if u >= 1: return WISH, None
    ink, pen, split = np.zeros((H, W), bool), None, 0.44
    for line, a, b in ((WISH_TOP, 0, split), (WISH_BOT, split, 1)):
        v = (u - a) / (b - a)
        if v < 0: continue
        cols = np.nonzero(line.any(0))[0]
        edge = cols[0] - 8 + (cols[-1] - cols[0] + 16) * min(v, 1)
        mid = (np.nonzero(line.any(1))[0][[0, -1]]).mean()
        ink |= line & (XX < edge)
        if v < 1:
            near = line[:, max(0, min(W - 1, int(edge)))]
            pen = (edge, np.nonzero(near)[0].mean() if near.any() else mid)
    return ink, pen


def frame(t):
    if t < CLOCK_HOLD: return ZERO if (t // 150) % 2 == 0 or t > 600 else ZERO & False
    f = sky(t)
    if YEAR_IN <= t < YEAR_GONE:
        a = min(1, (t - YEAR_IN) / (YEAR_FULL - YEAR_IN), (YEAR_GONE - t) / (YEAR_GONE - YEAR_OUT))
        on = DITHER < a
        f = (f & ~(YEAR_HALO & on)) | (YEAR_INK & on)
    ink, pen = written(t)
    if ink.any(): f = (f & ~(WISH_HALO & grow(ink, 5))) | ink
    if pen:
        im = Image.fromarray(f); d = ImageDraw.Draw(im); rng = np.random.default_rng(t)
        for _ in range(11):
            th, r = rng.random() * 2 * math.pi, 2 + 7 * rng.random()
            c, s = math.cos(th), math.sin(th)
            d.line((pen[0] + c * r * .5, pen[1] + s * r * .5, pen[0] + c * r, pen[1] + s * r), fill=1)
        d.ellipse((pen[0] - 1, pen[1] - 1, pen[0] + 1, pen[1] + 1), fill=1)
        f = np.array(im)
    return f


CLOCKS = [clock(f"23:59:{s}") for s in range(50, 60)]
END = LOOP_AT + LOOP_MS
FRAMES = [frame(t) for t in range(0, END, MS)]
assert (frame(END) == frame(LOOP_AT)).all() and (frame(END + 1000) == frame(LOOP_AT + 1000)).all(), "the loop has a jump"

# ---------- header ----------
if __name__ == "__main__":
    def rows(fr): return ["  {" + ",".join(f"0x{v:02X}" for v in np.packbits(f).tolist()) + "}," for f in fr]
    fire = [(0 if i < 0 else w - RISE, w) for i, (w, *_) in enumerate(BIG) if w < YEAR_IN]
    out = ["// Made by tools/make_new_year_frames.py - don't edit by hand.", "#pragma once", "#include <Arduino.h>", "",
           f"const uint32_t FRAME_MS   = {MS};",
           f"const uint32_t CLOCK_BURST_MS = {CLOCK_HOLD};   // 00:00:00 bursts apart",
           f"const uint32_t SONG_AT_MS = {YEAR_IN};   // {YEAR} starts to fade in",
           f"const uint16_t SHOW_FRAME_COUNT = {len(FRAMES)};",
           f"const uint16_t SHOW_LOOP_START  = {LOOP_AT // MS};   // frames from here repeat", "",
           "struct Rocket { uint16_t launch, burst; };   // ms after midnight",
           "const Rocket ROCKETS[] = {" + ", ".join(f"{{{a}, {b}}}" for a, b in fire) + "};", "",
           "const uint8_t CLOCK_FRAMES[10][1024] PROGMEM = {   // 23:59:50 to 23:59:59", *rows(CLOCKS), "};", "",
           f"const uint8_t SHOW_FRAMES[{len(FRAMES)}][1024] PROGMEM = {{", *rows(FRAMES), "};", ""]
    (HERE.parent / "new_year" / "new_year_frames.h").write_text("\n".join(out))
    print(len(FRAMES), "frames,", len(FRAMES) + 10, "KB")
    if len(sys.argv) > 1:
        pick = [CLOCKS[0], CLOCKS[8]] + [frame(t) for t in (0, 1000, 1300, 1700, 2100, 2400, 2700, 3000, 3400, 3800, 4200, 5000, 6300, 8000, 8300, 9100, 9700, 10100, 10800, 11500, 13000, 13800, 14500, 15300, 16500)]
        sheet = Image.new("L", (4 * 262, 7 * 134), 90)
        for k, f in enumerate(pick):
            sheet.paste(Image.fromarray((f * 255).astype("uint8")).resize((256, 128), 0), ((k % 4) * 262 + 3, (k // 4) * 134 + 3))
        sheet.save(sys.argv[1])
