"""Draws the troll show for the 128x64 OLED and writes ../troll/troll_frames.h.

The clock is the New Year's one. After 00:00:00 a fist comes up, the middle finger
cranks up during the run-up of the circus tune, then the hand dances on the beat.
Run:  python make_troll_frames.py [contact_sheet.png]
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from make_new_year_frames import clock

HERE = Path(__file__).resolve().parent
W, H, S = 128, 64, 8
MS = 55                            # one frame. 4 frames = one beat, 16 = one bar
RISE, LOOP = 32, 32                # two bars of run-up, two bars of dancing (repeats)


def hand(up):
    """The hand at 8x, pointing up, 100 wide and 110 tall. up = how far the finger is out, 0..1"""
    im = Image.new("L", (100 * S, 110 * S)); d = ImageDraw.Draw(im)
    ox, oy, line = 50, 40, 1.5

    def box(x0, y0, x1, y1, r):
        d.rounded_rectangle([(ox + x0 - line) * S, (oy + y0 - line) * S, (ox + x1 + line) * S, (oy + y1 + line) * S], (r + line) * S, fill=0)
        d.rounded_rectangle([(ox + x0) * S, (oy + y0) * S, (ox + x1) * S, (oy + y1) * S], r * S, fill=255)

    top = 30 - 27 * up
    box(-10, 48, 12, 90, 3)                                    # wrist
    box(-17, 34, 20, 58, 9)                                    # back of the hand
    box(-5, top, 5, 48, 5)                                     # the finger
    if up > 0.5: d.arc([(ox - 3) * S, (oy + top + 9) * S, (ox + 3) * S, (oy + top + 13) * S], 20, 160, fill=0, width=S)
    box(-16, 27, -6.5, 43, 4.5)                                # index
    box(6.5, 27.5, 14.5, 43, 4)                                # ring
    box(15.5, 30.5, 22, 43, 3.2)                               # little finger
    for w, c in ((9 + 2 * line, 0), (9, 255)):                 # thumb, folded across
        a, b = (-20, 42), (-7, 51)
        d.line([((ox + a[0]) * S, (oy + a[1]) * S), ((ox + b[0]) * S, (oy + b[1]) * S)], fill=c, width=int(w * S))
        for x, y in (a, b): d.ellipse([(ox + x - w / 2) * S, (oy + y - w / 2) * S, (ox + x + w / 2) * S, (oy + y + w / 2) * S], fill=c)
    return im


def place(up, dy=0, angle=0, stretch=1.0, dx=0):
    """Puts the hand on the screen. It turns and stretches around the wrist at the bottom."""
    h = hand(up)
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    # screen point -> hand point, for a pivot at (64 + dx, 64) on screen and (50, 102) in the drawing
    px, py, hx, hy = (64 + dx) * S, (64 + dy) * S, 50 * S, 102 * S
    m = (c, s, hx - c * px - s * py, -s / stretch, c / stretch, hy + (s * px - c * py) / stretch)
    return np.array(h.transform((W * S, H * S), Image.Transform.AFFINE, m, Image.Resampling.BILINEAR).resize((W, H), Image.Resampling.BOX)) > 120


def rays(im, r0, r1, turn):
    d = ImageDraw.Draw(im)
    for i in range(18):
        a = 2 * math.pi * (i + turn) / 18
        d.line([64 + 1.5 * r0 * math.cos(a), 30 + r0 * math.sin(a), 64 + 1.5 * r1 * math.cos(a), 30 + r1 * math.sin(a)], fill=1)


def frame(f):
    if f < RISE:
        if f < 7: return place(0, dy=44 * (1 - f / 6) ** 2)                       # the fist comes up
        k = f - 7
        up = min(1, (k // 3 + min(1, (k % 3 + 1) / 2)) / 8)                       # cranks up in 8 clicks
        return place(up, dx=(1 if k % 3 == 0 else 0), angle=(2 if k % 3 == 0 else 0))
    k = f - RISE
    beat, p = k // 4, k % 4
    kick = (1, .45, .1, 0)[p]                                                      # strongest on the beat
    side = 1 if beat % 2 else -1
    a = place(1, angle=side * (13 * (0.55 + 0.45 * kick)), stretch=1 + 0.07 * kick, dx=side * 5)
    im = Image.new("1", (W, H)); rays(im, 34 + 3 * p, 40 + 7 * p, 0.5 * (beat % 2))
    halo = np.array(Image.fromarray((a * 255).astype("uint8")).filter(ImageFilter.MaxFilter(7))) > 0
    return (np.array(im) & ~halo) | a


CLOCKS = [clock(f"23:59:{s}") for s in range(50, 60)] + [clock("00:00:00")]
FRAMES = [frame(f) for f in range(RISE + LOOP)]

if __name__ == "__main__":
    def rows(fr): return ["  {" + ",".join(f"0x{v:02X}" for v in np.packbits(f).tolist()) + "}," for f in fr]
    out = ["// Made by tools/make_troll_frames.py - don't edit by hand.", "#pragma once", "#include <Arduino.h>", "",
           f"const uint32_t FRAME_MS = {MS};", f"const uint16_t HAND_FRAME_COUNT = {len(FRAMES)};",
           f"const uint16_t HAND_LOOP_START  = {RISE};   // frames from here repeat", "",
           "const uint8_t CLOCK_FRAMES[11][1024] PROGMEM = {   // 23:59:50 to 23:59:59, then 00:00:00", *rows(CLOCKS), "};", "",
           f"const uint8_t HAND_FRAMES[{len(FRAMES)}][1024] PROGMEM = {{", *rows(FRAMES), "};", ""]
    (HERE.parent / "troll" / "troll_frames.h").write_text("\n".join(out))
    print(len(FRAMES), "frames")
    if len(sys.argv) > 1:
        pick = [0, 3, 6, 10, 14, 19, 25, 31, 32, 33, 34, 35, 36, 37, 38, 39]
        sheet = Image.new("L", (4 * 262, 4 * 134), 90)
        for k, f in enumerate(pick):
            sheet.paste(Image.fromarray((FRAMES[f] * 255).astype("uint8")).resize((256, 128), 0), ((k % 4) * 262 + 3, (k // 4) * 134 + 3))
        sheet.save(sys.argv[1])
