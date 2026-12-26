"""Draws the hug animation for a 128x64 1-bit OLED.

Writes  ../birthday_sparkler/hug_frames.h   (bitmaps for the sketch)
        ../images/hug_preview.gif           (what the screen will show, 4x size)
White = lit pixel. Run:  python make_hug_frames.py          birthday
                         python make_hug_frames.py xmas     Santa hat, snow, "Happy Holidays"
                                                            (xmas_frames.h, images/xmas_preview.gif)
"""
import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

XMAS = "xmas" in sys.argv[1:]
SHEET = [a for a in sys.argv[1:] if a.endswith(".png")]   # optional contact sheet for checking
W, H, S = 128, 64, 8            # screen size, supersampling factor
HERE = Path(__file__).resolve().parent
LINE = 1.9                      # outline thickness in screen pixels


class Pen:
    def __init__(self):
        self.im = Image.new("L", (W * S, H * S), 255)
        self.d = ImageDraw.Draw(self.im)
        self.stamps = []                        # faces, placed pixel by pixel at the end
        self.bits = []                          # confetti or snow: x, y, picture

    def poly(self, pts, fill=255, line=LINE):
        p = [(x * S, y * S) for x, y in pts]
        self.d.polygon(p, fill=fill)
        if line:
            self.path(pts + pts[:2], line, caps=False)

    def path(self, pts, w=LINE, col=0, caps=True):
        p = [(x * S, y * S) for x, y in pts]
        self.d.line(p, fill=col, width=round(w * S), joint="curve")
        for x, y in (p[0], p[-1]) if caps else ():
            r = w * S / 2
            self.d.ellipse((x - r, y - r, x + r, y + r), fill=col)

    def oval(self, cx, cy, rx, ry, col=0):
        self.d.ellipse(((cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S), fill=col)

    def done(self):
        small = self.im.resize((W, H), Image.Resampling.BOX)
        small = small.point(lambda v: 255 if v > 127 else 0)
        for art, cx, cy in self.stamps:
            x0, y0 = round(cx - len(art[0]) / 2), round(cy - len(art) / 2)
            for j, row in enumerate(art):
                for i, ch in enumerate(row):
                    if ch in "#o" and 0 <= x0 + i < W and 0 <= y0 + j < H:
                        small.putpixel((x0 + i, y0 + j), 0 if ch == "#" else 255)
        self.add_confetti(small)
        return small.convert("1", dither=0)


    def add_confetti(self, small):
        """Paper bits go only on empty background, with a 1-pixel gap to everything."""
        if not self.bits:
            return
        pad = Image.new("L", (W + 2, H + 2), 255)
        pad.paste(small, (1, 1))
        ImageDraw.floodfill(pad, (0, 0), 128)
        for x, y, art in self.bits:
            w, h = len(art[0]), len(art)
            box = [(i, j) for i in range(max(x - 1, 0), min(x + w + 1, W))
                   for j in range(max(y - 1, 0), min(y + h + 1, H))]
            if all(pad.getpixel((i + 1, j + 1)) == 128 for i, j in box):
                for j in range(h):
                    for i in range(w):
                        if art[j][i] == "#" and 0 <= x + i < W and 0 <= y + j < H:
                            small.putpixel((x + i, y + j), 0)


EYE = [".##.", "####", "####", ".##."]
HAPPY = ["..##..", ".####.", "##..##"]
MOUTH = ["#..#..#", "#..#..#", ".##.##."]


def blob(cx, cy, w, h, e=0.78, tilt=0.0, sag=0.0, press=0.0):
    """Soft rounded shape. e below 1 = squarer, sag > 0 = wider at the bottom.
    press: pixels of cheek flattened, + on the right side, - on the left."""
    pts = []
    for i in range(96):
        a = 2 * math.pi * i / 96
        ca, sa = math.cos(a), math.sin(a)
        x = math.copysign(abs(ca) ** e, ca) * w / 2 * (1 + sag * sa)
        y = math.copysign(abs(sa) ** e, sa) * h / 2
        side = math.copysign(1, press)
        over = side * x - (w / 2 - abs(press))
        if press and over > 0:
            x -= side * over * 0.75
        pts.append(turn(x, y, cx, cy, tilt))
    return pts


def turn(x, y, cx, cy, deg):
    t = math.radians(deg)
    return cx + x * math.cos(t) - y * math.sin(t), cy + x * math.sin(t) + y * math.cos(t)


def torso(pen, cx, step=None, dy=0.0, w=27):
    l1 = l2 = 0.0
    if step is not None:
        l1 = max(0, math.sin(step)) * 2.5
        l2 = max(0, -math.sin(step)) * 2.5
    pen.poly(blob(cx, 50.5 - dy, w, 20, 0.85, sag=0.10))
    for side, lift in ((-1, l1), (1, l2)):
        pen.poly(blob(cx + side * 7.5, 59 - lift, 10.5, 6.5, 0.9))


def head(pen, cx, cy, w=41, h=33, tilt=0.0, look=0.0, eyes="open", press=0.0, hide_ear=0):
    for side in (-1, 1):                        # ears sit behind the head
        if side == hide_ear:
            continue
        tuck = abs(press) * 0.85 if side * press > 0 else 0     # pushed in with the cheek
        x, y = turn(side * (w * 0.36 - tuck), -h * 0.43 - tuck * 0.22, cx, cy, tilt)
        pen.poly(blob(x, y, 11, 11, 1.0))
    pen.poly(blob(cx, cy, w, h, 0.88, tilt, sag=0.05, press=press))
    P = lambda x, y: turn(x + look, y, cx, cy, tilt)
    for side in (-1, 1):
        pen.stamps.append((EYE if eyes == "open" else HAPPY, *P(side * 9, 4.5)))
    pen.stamps.append((MOUTH, *P(0, 7)))


def hat_art():
    """Striped party hat with a pompom. # = black, o = white, . = see-through."""
    rows = ["......#####......", ".....#######.....", ".....#######.....", ".....#######.....", "......#####......"]
    for r in range(11):
        half = 2.0 + r * 0.6
        row = ""
        for x in range(17):
            dx = abs(x - 8)
            if dx > half + 0.5:
                row += "."
            elif dx > half - 1.5 or r >= 9 or (x + r) % 6 < 2:      # outline, brim, stripes
                row += "#"
            else:
                row += "o"
        rows.append(row)
    return rows


SANTA = [".###................",
         "#ooo#####...........",
         "#ooo########........",
         "#ooo##########......",
         ".###############....",
         "...#############....",
         "...##############...",
         "...##############...",
         "...###############..",
         "..################..",
         ".##################.",
         "#oooooooooooooooooo#",
         "#oooooooooooooooooo#",
         "#oooooooooooooooooo#",
         ".##################."]
HAT = SANTA if XMAS else hat_art()


def hat(pen, cx, cy, h=33):
    pen.stamps.append((HAT, cx - 2, cy - h / 2 - 4.5))


def arm(pen, x0, y0, x1, y1, t=6.5):
    """Sleeve open at the shoulder, round at the hand."""
    L = math.hypot(x1 - x0, y1 - y0) or 1
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy * t / 2, ux * t / 2
    side1 = (x0 + nx, y0 + ny)
    side2 = (x0 - nx, y0 - ny)
    a0 = math.atan2(ny, nx)
    cap = [(x1 + t / 2 * math.cos(a0 - math.pi * k / 10),
            y1 + t / 2 * math.sin(a0 - math.pi * k / 10)) for k in range(11)]
    pts = [side1] + cap + [side2]
    pen.poly(pts, line=0)
    pen.path(pts)


def heart(pen, cx, cy, r):
    if r < 0.8:
        return
    pts = []
    for i in range(40):
        a = 2 * math.pi * i / 40
        x = 16 * math.sin(a) ** 3
        y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
        pts.append((cx + x * r / 16, cy - y * r / 16))
    pen.poly(pts, fill=0, line=0)


def ease(t):
    return t * t * (3 - 2 * t)


AX = 47          # bear who gets the hug
APART = 43       # distance between them just before the hug
CLOSE = 30       # distance while hugging: they overlap
HY = 29.5        # head height
ARM = 16         # arm length, the same in every frame


def hug_arm(pen, x, y, lift):
    arm(pen, x - 6, y, x - 6 - ARM, y - lift, 6.5)


FALL = 48        # frames in one round of confetti (hearts go round twice in it)
POP = -9         # confetti starts at the first squeeze; frame 0 = still hug
# x, falls per round, where in its fall it is at frame 0
BITS = [(4, 1, .10), (12, 2, .55), (19, 1, .62), (26, 1, .33), (33, 2, .05), (41, 1, .85),
        (57, 1, .20), (63, 2, .70), (71, 1, .48), (80, 1, .95), (90, 2, .30), (97, 1, .74),
        (104, 1, .15), (110, 2, .88), (117, 1, .42), (124, 1, .67), (8, 1, .80), (100, 1, .52),
        (22, 1, .97), (15, 1, .28), (107, 1, .60), (121, 1, .06), (94, 1, .24), (2, 1, .47)]
SHAPES = [(4, 2), (3, 3), (2, 4), (3, 3)]      # one bit of paper tumbling


FLAKES = [["..#..", "#.#.#", ".###.", "#.#.#", "..#.."], [".#.", "###", ".#."], ["##", "##"]]


def confetti(pen, i):
    """Whole-pixel paper bits (or snowflakes) falling behind the bears."""
    for k, (x, n, ph) in enumerate(BITS):
        n = 1 if XMAS else n                    # snow falls slowly
        p = (i * n / FALL + ph) % 1
        if i - p * FALL / n < POP:              # would have started before the pop
            continue
        w, h = SHAPES[(i // 3 + k) % 4]
        art = FLAKES[k % 3] if XMAS else ["#" * w] * h
        w = len(art[0])
        x0 = round(x + 1.5 * math.sin(4 * math.pi * p + k)) - w // 2
        y0 = round(-4 + 70 * p)
        pen.bits.append((x0, y0, art))


def walk(i, n):
    t = i / (n - 1)
    x = 152 + (AX + APART - 152) * t
    ph = i * math.pi / 2
    bob = abs(math.sin(ph)) * 1.5
    pen = Pen()
    torso(pen, AX)
    head(pen, AX, HY, look=2.5)
    hat(pen, AX, HY)
    torso(pen, x, ph, bob)
    head(pen, x, HY - bob, tilt=2.5 * math.sin(ph), look=-3)
    hug_arm(pen, x, 51 - bob, 2.5)
    return pen.done()


def cuddle(t, sq, eyes, hearts=None, i=POP - 1):
    """t: 0 = standing apart, 1 = hugging. sq: how hard they squish, 0..1."""
    ax = AX - 1.0 * sq
    bx = AX + APART + (CLOSE - APART) * t - 3.5 * sq
    w, h = 41 - 1.5 * sq, 33 + 1.5 * sq             # squeezed sideways = a bit taller
    flat = 5 * t + 3 * sq
    pen = Pen()
    confetti(pen, i)
    torso(pen, ax)
    head(pen, ax, HY - 0.5 * sq, w, h, 3 * t, 2.5 - 7 * t - 0.5 * sq, eyes, press=flat, hide_ear=1 if t > 0.6 else 0)
    hat(pen, ax, HY - 0.5 * sq, h)
    torso(pen, bx)
    head(pen, bx, HY - 0.5 * sq, w, h, -5 * t - 2 * sq, -3 + 2 * t + sq, eyes, press=-flat)
    hug_arm(pen, bx, 52, 1.5)
    for x, y, r in hearts or ():
        heart(pen, x, y, r)
    return pen.done()


HOLD = 0.5       # squish of the still hug at the end
LOOP = 24        # frames for one round of hearts


def hearts_at(i, size=1.0):
    out = []
    for k, (hx, r) in enumerate(((112, 6), (14, 5.5), (119, 3.8), (8, 3.6))):
        p = (i / LOOP + k * 0.29) % 1
        grow = min(1, p * 4) * min(1, (1 - p) * 4)
        out.append((hx + 2 * math.sin(2 * math.pi * p), 50 - 40 * p, r * grow * size))
    return out


# Steps in and springs twice (t, squish), played once
SPRING = [(0.45, 0), (0.85, 0), (1, 0.6), (1, 1), (1, 0.6), (1, 0.2),
          (1, 0.3), (1, 0.7), (1, 1), (1, 0.75), (1, HOLD)]


def spring(j):
    t, sq = SPRING[j]
    left = len(SPRING) - j
    return cuddle(t, sq, "closed" if sq > 0.4 else "open", hearts_at(-left, max(0, 1 - left / 5)), -left)


intro = [walk(i, 16) for i in range(16)] + [spring(j) for j in range(len(SPRING))]
# The cursive "Happy Birthday" grows out of the middle over a softly blurred scene
TEXT_AT = POP + FALL // 2       # the confetti is halfway down the screen
TEXT_GROW = 12                  # frames until it has its full size
BREATHE = 0.12                  # then it moves away (this much smaller) and back, once per loop
FONT = "C:/Windows/Fonts/SCRIPTBL.TTF"          # Script MT Bold
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5) / 16


def lettering():
    m = Image.new("L", (W * S, H * S), 0)
    d = ImageDraw.Draw(m)
    f = ImageFont.truetype(FONT, 31 * S)
    one, two = ("Happy", "Holidays") if XMAS else ("Happy", "Birthday")
    d.text((58 * S, 16 * S), one, font=f, fill=255, anchor="mm")
    d.text((64 * S, 43 * S), two, font=f, fill=255, anchor="mm")
    return m


LETTERS = lettering()


def greet(frame, k):
    """k: frames since the text started to appear."""
    if k < 0:
        return frame
    t = min(1, (k + 1) / TEXT_GROW)
    size = 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2          # grows, overshoots a little, settles
    size = max(size, 0.12)
    if k > TEXT_GROW:
        size = 1 - BREATHE * (1 - math.cos(2 * math.pi * (k - TEXT_GROW) / FALL)) / 2
    # a 1-bit screen has no grey, so the blur is drawn as fine dots
    soft = frame.convert("L").filter(ImageFilter.GaussianBlur(0.9 * min(1, (k + 1) / 5)))
    a = np.array(soft) / 255
    im = Image.fromarray(np.where(a > np.tile(BAYER, (H // 4, W // 4)), 255, 0).astype("uint8"))
    w, h = round(W * S * size), round(H * S * size)
    big = Image.new("L", (W * S, H * S), 0)
    big.paste(LETTERS.resize((w, h), Image.Resampling.BILINEAR), ((W * S - w) // 2, (H * S - h) // 2))
    text = big.resize((W, H), Image.Resampling.BOX).point(lambda v: 255 if v > 105 else 0)
    im.paste(255, (0, 0), text.filter(ImageFilter.MaxFilter(5)))    # white edge keeps it readable
    im.paste(0, (0, 0), text)
    return im.convert("1", dither=0)


# The bears stay perfectly still from here, only hearts, confetti and the text move
hug_still = lambda i: cuddle(1, HOLD, "closed", hearts_at(i), i)
still = lambda i: greet(hug_still(i), i - TEXT_AT)
intro += [still(i) for i in range(FALL)]        # confetti fills the screen, once
loop = [still(i) for i in range(FALL, 2 * FALL)]                # repeats
assert still(2 * FALL).tobytes() == loop[0].tobytes(), "the loop has a jump"
assert len(intro + loop) < 256
frames = intro + loop

out = ["// Made by tools/make_hug_frames.py - don't edit by hand.",
       "#pragma once", "#include <Arduino.h>", "",
       f"const uint8_t HUG_FRAME_COUNT = {len(frames)};",
       f"const uint8_t HUG_LOOP_START  = {len(intro)};   // frames from here repeat", "",
       f"const uint8_t HUG_FRAMES[{len(frames)}][1024] PROGMEM = {{"]
for f in frames:
    b = f.tobytes()
    assert len(b) == 1024
    out.append("  {" + ",".join(f"0x{v:02X}" for v in b) + "},")
out.append("};\n")
(HERE.parent / "birthday_sparkler").mkdir(exist_ok=True)
(HERE.parent / "birthday_sparkler" / ("xmas_frames.h" if XMAS else "hug_frames.h")).write_text("\n".join(out))

big = [f.convert("L").resize((W * 4, H * 4), Image.Resampling.NEAREST) for f in intro + loop * 3]
big[0].save(HERE.parent / "images" / ("xmas_preview.gif" if XMAS else "hug_preview.gif"), save_all=True, append_images=big[1:], duration=100, loop=0)

if SHEET:
    pick = [0, 14, 19, 28, 38, 43, 46, 51, 75, 110]
    sheet = Image.new("L", (2 * 530, 5 * 270), 128)
    for k, j in enumerate(pick):
        sheet.paste(frames[j].convert("L").resize((512, 256), 0), ((k % 2) * 530 + 5, (k // 2) * 270 + 5))
    sheet.save(SHEET[0])
print(len(frames), "frames")

x0, y0, x1, y1 = LETTERS.resize((W, H), Image.Resampling.BOX).point(lambda v: 255 if v > 105 else 0).getbbox()
print("text spans x", x0, "to", x1 - 1, ", y", y0, "to", y1 - 1)
assert x0 > 0 and x1 < W and y1 < H, "the text runs off the screen"
# check: the bears don't move in the still hug
mid = [np.array(hug_still(i))[34:, 34:84] for i in range(2 * FALL)]
assert all((m == mid[0]).all() for m in mid), "bears move during the loop"
