"""Preview of the OLED countdown (ring burning away like a fuse), drawn the same way the sketch does.

Reads the real FreeSansBold18pt7b font from the Adafruit GFX library and copies
GFX's circle and text routines, so the pixels match the 128x64 screen.
Writes ../images/countdown_preview.gif.
"""
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image

FONT_H = next((Path.home() / "Documents/Arduino/libraries/Adafruit_GFX_Library").rglob("FreeSansBold18pt7b.h"))
OUT = Path(__file__).resolve().parent.parent / "images" / "countdown_preview.gif"
CX, CY, R_OUT, R_IN = 64, 32, 31, 26
FPS, SCALE = 30, 4


def load_font():
    src = FONT_H.read_text()
    bm = src[src.index("Bitmaps[]"):src.index("};", src.index("Bitmaps[]"))]
    bitmap = [int(h, 16) for h in re.findall(r"0x([0-9A-Fa-f]{2})", bm)]
    gl = src[src.index("Glyphs[]"):src.index("};", src.index("Glyphs[]"))]
    glyphs = [tuple(map(int, g)) for g in re.findall(r"\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)\s*\}", gl)]
    first = int(re.search(r"GFXfont\s+\w+\s+PROGMEM\s*=\s*\{[^,]+,[^,]+,\s*0x([0-9A-Fa-f]+)", src).group(1), 16)
    return bitmap, glyphs, first


BITMAP, GLYPHS, FIRST = load_font()


class Screen:
    def __init__(self):
        self.px = np.zeros((64, 128), bool)     # True = black ink on the white screen

    def pix(self, x, y):
        if 0 <= x < 128 and 0 <= y < 64:
            self.px[y, x] = True

    def vline(self, x, y, h):
        for yy in range(y, y + h):
            self.pix(x, yy)

    def circle(self, x0, y0, r):               # Adafruit_GFX::drawCircle
        f, ddx, ddy, x, y = 1 - r, 1, -2 * r, 0, r
        for p in ((x0, y0 + r), (x0, y0 - r), (x0 + r, y0), (x0 - r, y0)):
            self.pix(*p)
        while x < y:
            if f >= 0:
                y -= 1; ddy += 2; f += ddy
            x += 1; ddx += 2; f += ddx
            for a, b in ((x, y), (y, x)):
                for sx in (1, -1):
                    for sy in (1, -1):
                        self.pix(x0 + sx * a, y0 + sy * b)

    def fill_circle(self, x0, y0, r):          # Adafruit_GFX::fillCircle
        self.vline(x0, y0 - r, 2 * r + 1)
        f, ddx, ddy, x, y, px, py, delta = 1 - r, 1, -2 * r, 0, r, 0, r, 1
        while x < y:
            if f >= 0:
                y -= 1; ddy += 2; f += ddy
            x += 1; ddx += 2; f += ddx
            if x < y + 1:
                self.vline(x0 + x, y0 - y, 2 * y + delta)
                self.vline(x0 - x, y0 - y, 2 * y + delta)
            if y != py:
                self.vline(x0 + py, y0 - px, 2 * px + delta)
                self.vline(x0 - py, y0 - px, 2 * px + delta)
                py = y
            px = x

    def text(self, s):                          # getTextBounds + centred print
        xs, ys, cur = [], [], 0
        for ch in s:
            bo, w, h, adv, xo, yo = GLYPHS[ord(ch) - FIRST]
            if w and h:
                xs += [cur + xo, cur + xo + w - 1]
                ys += [yo, yo + h - 1]
            cur += adv
        x1, y1 = min(xs), min(ys)
        w, h = max(xs) - x1 + 1, max(ys) - y1 + 1
        cx, cy = CX - w // 2 - x1, CY - h // 2 - y1
        for ch in s:
            bo, gw, gh, adv, xo, yo = GLYPHS[ord(ch) - FIRST]
            bit = 0
            for yy in range(gh):
                for xx in range(gw):
                    if BITMAP[bo + bit // 8] & (0x80 >> (bit % 8)):
                        self.pix(cx + xo + xx, cy + yo + yy)
                    bit += 1
            cx += adv


def lround(v):
    return int(math.copysign(math.floor(abs(v) + 0.5), v))


def f32(v):
    return float(np.float32(v))


class Sparks:                                   # xorshift32, same as sparkRand()
    def __init__(self, frame):
        self.s = (frame * 2654435761 + 12345) & 0xFFFFFFFF

    def next(self):
        s = self.s
        s ^= (s << 13) & 0xFFFFFFFF
        s ^= s >> 17
        s ^= (s << 5) & 0xFFFFFFFF
        self.s = s
        return s


def line(scr, x0, y0, x1, y1):                  # Adafruit_GFX::writeLine
    steep = abs(y1 - y0) > abs(x1 - x0)
    if steep:
        x0, y0, x1, y1 = y0, x0, y1, x1
    if x0 > x1:
        x0, x1, y0, y1 = x1, x0, y1, y0
    dx, dy = x1 - x0, abs(y1 - y0)
    err, ystep = dx // 2, 1 if y0 < y1 else -1
    while x0 <= x1:
        scr.pix(y0, x0) if steep else scr.pix(x0, y0)
        err -= dy
        if err < 0:
            y0 += ystep
            err += dx
        x0 += 1


DEG = 0.017453292519943295
MID = (R_OUT + R_IN) / 2


def sparks(scr, hx, hy, frame):
    r = Sparks(frame)
    for _ in range(5):
        a = f32((r.next() % 360) * DEG)
        r0 = 3 + r.next() % 2
        r1 = r0 + 1 + r.next() % 3
        line(scr, hx + lround(r0 * f32(math.cos(a))), hy + lround(r0 * f32(math.sin(a))),
             hx + lround(r1 * f32(math.cos(a))), hy + lround(r1 * f32(math.sin(a))))
    for _ in range(3):
        a = f32((r.next() % 360) * DEG)
        rr = 6 + r.next() % 3
        scr.pix(hx + lround(rr * f32(math.cos(a))), hy + lround(rr * f32(math.sin(a))))


def to_img(s):
    img = np.where(s.px, 0, 255).astype(np.uint8)
    return Image.fromarray(img).resize((128 * SCALE, 64 * SCALE), Image.NEAREST)


def frame(elapsed):
    s = Screen()
    left = (10000 - elapsed + 999) // 1000
    left_angle = f32(2 * math.pi * (1 - elapsed / 10000))
    for dy in range(-R_OUT, R_OUT + 1):
        for dx in range(-R_OUT, R_OUT + 1):
            d2 = dx * dx + dy * dy
            if d2 > R_OUT * R_OUT + R_OUT or d2 < R_IN * R_IN - R_IN + 1:
                continue
            a = math.atan2(dx, -dy)
            if a < 0:
                a += 2 * math.pi
            if a < left_angle:
                s.pix(CX + dx, CY + dy)
    hx = CX + lround(MID * math.sin(left_angle))
    hy = CY - lround(MID * math.cos(left_angle))
    s.fill_circle(hx, hy, 2)
    sparks(s, hx, hy, elapsed // 33)
    s.text(str(left))
    return to_img(s)


frames = [frame(t) for t in range(0, 10000, 33)]
durations = [33] * len(frames)
frames[0].save(OUT, save_all=True, append_images=frames[1:], duration=durations, loop=0)
print("wrote", OUT, len(frames), "frames")
