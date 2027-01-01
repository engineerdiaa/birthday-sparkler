"""Draws the New Year's show for the 128x64 OLED and writes ../new_year/new_year_frames.h.

00:00:00 bursts apart -> fireworks -> the old year fades in -> two hands play "6-7" with
its last digit and the new one, throw the old one away and slam the new one in -> the new
year fades out -> "Happy New Year" is written by a sparkler, with fireworks behind it.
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
OLD = str(int(YEAR) - 1)                           # only the last digit may change between the two
CLOCK_HOLD = 900                                   # 00:00:00 stays, then bursts
YEAR_IN, YEAR_FULL = 3600, 4400                    # the old year fades in, then stays 1 s
SPLIT_AT = 5400                                    # "202" slides away, the hands come up
BOB_AT, BOB_HALF, BOBS = 6400, 300, 8              # 6 up, 7 up, 6 up, 7 up ...
THROW_AT = BOB_AT + BOB_HALF * BOBS                # the 6 is thrown away
CARRY_AT = THROW_AT + 550                          # "202" comes back, the 7 is carried over
SLAM_AT = CARRY_AT + 700                           # and slammed in
YEAR_OUT, YEAR_GONE = SLAM_AT + 2000, SLAM_AT + 2800
WRITE_AT, WRITE_MS = YEAR_GONE + 200, 2400
LOOP_AT, LOOP_MS = WRITE_AT + WRITE_MS + 2000, 6000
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
       (4700, 16, 10, 14, "peony"), (5900, 112, 9, 14, "peony"), (6900, 64, 12, 14, "peony"), (7900, 64, 10, 14, "ring"),
       (SLAM_AT, 20, 12, 26, "peony"), (SLAM_AT + 100, 106, 10, 26, "peony"), (SLAM_AT + 900, 64, 8, 22, "double")]
BACK = [(200, 14, 16, 26, "peony"), (900, 112, 18, 26, "double"), (1500, 64, 32, 34, "peony"), (2200, 22, 40, 28, "ring"),
        (2800, 108, 36, 30, "willow"), (3500, 40, 14, 28, "double"), (4200, 92, 12, 28, "peony"), (4800, 12, 30, 30, "willow"),
        (5400, 116, 46, 26, "peony")]              # behind "Happy New Year", repeats every LOOP_MS
BACK_FROM = YEAR_GONE - 300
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
    for i, (w, x, y, s, k) in enumerate(BACK):
        for r in range(-4, 4):
            b = LOOP_AT + r * LOOP_MS + w
            if b >= BACK_FROM:
                rocket(d, t, b, x, y); burst(d, (t - b) / 1000, x, y, s, k, 200 + i)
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
WISH_TOP = big_text([("HAPPY", "ARIALNB.TTF", 35, 64, 17)])
WISH_BOT = big_text([("NEW YEAR", "ARIALNB.TTF", 27.5, 64, 47)])
WISH = WISH_TOP | WISH_BOT
WISH_HALO = grow(WISH, 5)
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


# ---------- the 6-7 joke ----------
FONT = ImageFont.truetype("C:/Windows/Fonts/seguibl.ttf", 53 * S)
l, t0, r_, b_ = ImageDraw.Draw(Image.new("L", (8, 8))).textbbox((0, 0), YEAR, font=FONT)
X0, Y0 = 64 * S - (l + r_) / 2, 32 * S - (t0 + b_) / 2
ADV = [FONT.getlength(YEAR[:i]) for i in range(5)]
SLOT = [((X0 + (ADV[i] + ADV[i + 1]) / 2) / S, 51) for i in range(4)]      # bottom middle of each digit


def warp(im, sx, sy, dx, dy, scale=1.0, angle=0.0, py=0.0):
    """Moves im so its point (sx, sy) lands on (dx, dy), turned around a point py above it. Returns pixels."""
    c, s = math.cos(math.radians(angle)) / scale, math.sin(math.radians(angle)) / scale
    ox, oy = dx * S, (dy - py * scale) * S
    m = (c, s, sx * S - c * ox - s * oy, -s, c, (sy - py) * S + s * ox - c * oy)
    a = im.transform((W * S, H * S), Image.Transform.AFFINE, m, Image.Resampling.BILINEAR)
    return np.array(a.resize((W, H), Image.Resampling.BOX)) > 115


def digit(ch, x, y, scale=1.0, angle=0.0):
    im = Image.new("L", (W * S, H * S)); w = FONT.getlength(ch)
    ImageDraw.Draw(im).text((64 * S - w / 2, Y0), ch, font=FONT, fill=255)
    return warp(im, 64, 51, x, y, scale, angle, py=19)


def make_hand():
    """An open hand, palm up, fingers to the left. (64, 20) is the middle of the palm."""
    im = Image.new("L", (W * S, 110 * S)); d = ImageDraw.Draw(im); ox, oy, ln = 64, 20, 1.3

    def limb(x0, y0, x1, y1, w):
        for ww, c in ((w + 2 * ln, 0), (w, 255)):
            d.line([((ox + x0) * S, (oy + y0) * S), ((ox + x1) * S, (oy + y1) * S)], fill=c, width=int(ww * S))
            for x, y in ((x0, y0), (x1, y1)):
                d.ellipse([(ox + x - ww / 2) * S, (oy + y - ww / 2) * S, (ox + x + ww / 2) * S, (oy + y + ww / 2) * S], fill=c)

    for ww, c in ((13 + 2 * ln, 0), (13, 255)):                # arm
        d.line([((ox + 3) * S, (oy + 14) * S), ((ox + 5) * S, (oy + 80) * S)], fill=c, width=int(ww * S))
    for k in (2, 1, 0):                                        # fingers, the back ones peek out below
        limb(-5, 6 + 3.2 * k, -20 + 3.5 * k, 2.5 + 4.6 * k, 6)
    d.rounded_rectangle([(ox - 9) * S, (oy + 1) * S, (ox + 13) * S, (oy + 17) * S], 7 * S, fill=255)      # palm
    limb(10, 8, 18, -3, 6.5)                                   # thumb
    d.ellipse([(ox + 3) * S, (oy + 3) * S, (ox + 12) * S, (oy + 15) * S], fill=255)
    d.line([((ox - 5) * S, (oy + 22) * S), ((ox + 12) * S, (oy + 21.5) * S)], fill=0, width=int(1.4 * S))  # cuff
    return im


HAND_L = make_hand()
HAND_R = HAND_L.transpose(Image.Transpose.FLIP_LEFT_RIGHT)


def hand(side, x, y, angle=0):                     # side -1 = left hand. x, y = where the digit sits
    im = HAND_L if side < 0 else HAND_R
    return warp(im, 64 if side < 0 else 63, 21, x, y, 1, angle)


ease = lambda v: (lambda u: u * u * (3 - 2 * u))(min(1, max(0, v)))
mix = lambda a, b, v: a + (b - a) * v
SMALL, LX, RX, PY = 0.72, 34, 94, 45               # size of the two digits, where the hands hold them


def joke(t):
    """Layers from back to front while the old year turns into the new one."""
    out, old, new = [], OLD[3], YEAR[3]
    go = ease((t - SPLIT_AT) / 600)
    back = ease((t - CARRY_AT) / 550)
    for i in range(3):                                          # "202" leaves to the left and comes back
        x = SLOT[i][0] - 110 * (go - back)
        if x > -20: out.append(digit(YEAR[i], x, 51))
    bob = math.sin(math.pi * (t - BOB_AT) / BOB_HALF) * 8 if BOB_AT <= t < THROW_AT else 0
    rise = 1 - ease((t - SPLIT_AT - 250) / 600)                 # hands come up from below
    # left hand and the old digit
    if t < SPLIT_AT:
        out.append(digit(old, *SLOT[3]))
    else:
        a = (t - THROW_AT) / 1000
        if a < 0:
            y = PY - bob
            out.append(hand(-1, LX, y + 50 * rise, bob * 0.8))
            out.append(digit(old, mix(SLOT[3][0], LX, go), mix(51, y, go), mix(1, SMALL, go), bob * 0.9))
        else:                                                   # dips, flings it up and away, drops out
            dip = 7 * math.sin(math.pi * min(1, a / 0.16)) if a < 0.16 else 0
            fling = math.sin(math.pi * min(1, max(0, a - 0.16) / 0.3)) * 16 if a < 0.46 else 0
            out.append(hand(-1, LX, PY + dip - fling + 75 * ease((a - 0.3) / 0.35), -fling))
            b = max(0, a - 0.16)
            out.append(digit(old, LX - 95 * b, PY + dip - 190 * b + 120 * b * b, SMALL * (1 - 0.3 * b), -900 * b))
    # right hand and the new digit
    if t >= SPLIT_AT:
        c = ease((t - CARRY_AT) / (SLAM_AT - CARRY_AT - 120))
        slam = ease((t - SLAM_AT + 120) / 120)
        x, y = mix(RX, SLOT[3][0], c), PY + bob - 9 * c * (1 - slam) + (51 - PY) * slam
        away = 40 * ease((t - SLAM_AT - 60) / 300)
        out.append(hand(1, x, y + 50 * rise + away, bob * 0.8))
        pop = (t - SPLIT_AT - 650) / 250
        if pop > 0:
            size = SMALL * (ease(pop) * 1.0 + 0.25 * math.sin(math.pi * min(1, pop)))
            out.append(digit(new, x, y, mix(size, 1, c), bob * 0.9 * (1 - c)))
    return out


def frame(t):
    if t < CLOCK_HOLD: return ZERO if (t // 150) % 2 == 0 or t > 600 else ZERO & False
    f = sky(t)
    if YEAR_IN <= t < YEAR_GONE:
        a = min(1, (t - YEAR_IN) / (YEAR_FULL - YEAR_IN), (YEAR_GONE - t) / (YEAR_GONE - YEAR_OUT))
        on = DITHER < a
        for ink in joke(t): f = (f & ~(grow(ink, 5) & on)) | (ink & on)
        if SLAM_AT <= t < SLAM_AT + 150:                       # the screen shakes
            k = 2 if (t // MS) % 2 else -2
            f = np.roll(f, k, 0)
            f[slice(0, k) if k > 0 else slice(k, None)] = False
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
    fire = [(w - RISE, w) for w, *_ in BIG if w < YEAR_IN]
    flash = [w for w, *_ in BIG if w >= CLOCK_HOLD] + [b for b in sorted(LOOP_AT + r * LOOP_MS + w for r in (-2, -1, 0) for w, *_ in BACK)
                                                       if BACK_FROM <= b < LOOP_AT + LOOP_MS]
    out = ["// Made by tools/make_new_year_frames.py - don't edit by hand.", "#pragma once", "#include <Arduino.h>", "",
           f"const uint32_t FRAME_MS   = {MS};",
           f"const uint32_t CLOCK_BURST_MS = {CLOCK_HOLD};   // 00:00:00 bursts apart",
           f"const uint32_t FIRE_SOUND_END_MS = {YEAR_IN + 300};",
           f"const uint32_t BOB_AT_MS   = {BOB_AT};   // the hands play {OLD[3]}-{YEAR[3]}",
           f"const uint32_t BOB_HALF_MS = {BOB_HALF};",
           f"const uint32_t THROW_AT_MS = {THROW_AT};   // the {OLD[3]} is thrown away",
           f"const uint32_t SLAM_AT_MS  = {SLAM_AT};   // the {YEAR[3]} lands: {YEAR}",
           f"const uint32_t LOOP_MS     = {LOOP_MS};",
           f"const uint16_t SHOW_FRAME_COUNT = {len(FRAMES)};",
           f"const uint16_t SHOW_LOOP_START  = {LOOP_AT // MS};   // frames from here repeat", "",
           "struct Rocket { uint16_t launch, burst; };   // ms after midnight",
           "const Rocket ROCKETS[] = {" + ", ".join(f"{{{a}, {b}}}" for a, b in fire) + "};",
           "const uint16_t FLASHES[] = {" + ", ".join(map(str, flash)) + "};   // every firework, for the LEDs", "",
           "const uint8_t CLOCK_FRAMES[10][1024] PROGMEM = {   // 23:59:50 to 23:59:59", *rows(CLOCKS), "};", "",
           f"const uint8_t SHOW_FRAMES[{len(FRAMES)}][1024] PROGMEM = {{", *rows(FRAMES), "};", ""]
    (HERE.parent / "new_year" / "new_year_frames.h").write_text("\n".join(out))
    print(len(FRAMES), "frames,", len(FRAMES) + 10, "KB")
    if len(sys.argv) > 1:
        pick = [frame(t) for t in (3000, 4600, 5600, 5800, 6050, 6250, 6550, 6850, 7150, 7450, 8750, 8900, 9000, 9100, 9250, 9500, 9700, 9900, 10050, 10150, 10250, 10400, 10800, 12700, 13600, 14800, 16500, 17300, 18500, 19500, 20600, 21500, 22200, 22900)]
        sheet = Image.new("L", (4 * 262, -(-len(pick) // 4) * 134), 90)
        for k, f in enumerate(pick):
            sheet.paste(Image.fromarray((f * 255).astype("uint8")).resize((256, 128), 0), ((k % 4) * 262 + 3, (k // 4) * 134 + 3))
        sheet.save(sys.argv[1])
