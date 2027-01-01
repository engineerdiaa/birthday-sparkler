"""Makes ../video/new_year_preview.mp4 (the clock from 23:59:50, the show and the buzzer sound)
and ../images/new_year_preview.gif (shorter, silent).

Run make_new_year_frames.py first. Needs ffmpeg."""
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
INO = (ROOT / "new_year" / "new_year.ino").read_text(encoding="utf8")
HDR = (ROOT / "new_year" / "new_year_frames.h").read_text()
num = lambda n: int(re.search(rf"\b{n}\s*=\s*(\d+)", HDR).group(1))


def frames(name):
    body = HDR[HDR.index(name + "["):]
    body = body[body.index("PROGMEM = {"):body.index("};")]
    b = np.array([int(x, 16) for x in re.findall(r"0x([0-9A-F]{2})", body)], np.uint8).reshape(-1, 1024)
    return [(np.unpackbits(f).reshape(64, 128) * 255).repeat(15, 0).repeat(15, 1).tobytes() for f in b]


CLOCK, SHOW = frames("CLOCK_FRAMES"), frames("SHOW_FRAMES")
ROCKETS = [tuple(map(int, m)) for m in re.findall(r"\{(\d+), (\d+)\}", HDR[HDR.index("ROCKETS[]"):HDR.index("FLASHES")])]
HZ = {n: int(v) for n, v in re.findall(r"\b(N_[A-G]\d) = (\d+)", INO)}
Q = int(re.search(r"QUARTER_BEAT_MS = (\d+)", INO).group(1))
SONG = [(HZ[n], int(q) * Q) for n, q in re.findall(r"\{(N_\w+), (\d+)\}", INO)]
SONG_MS, SONG_AT = sum(n[1] for n in SONG), num("SLAM_AT_MS") + 350
BOB, HALF, THROW, SLAM, FIRE_END = (num(n + "_MS") for n in ("BOB_AT", "BOB_HALF", "THROW_AT", "SLAM_AT", "FIRE_SOUND_END"))
PLAYS = int(re.search(r"SONG_PLAYS = (\d+)", INO).group(1))
COUNT, LOOP, FMS = num("SHOW_FRAME_COUNT"), num("SHOW_LOOP_START"), num("FRAME_MS")


def sound(t):                                      # same rules as the sketch
    if t < 10000: return (1500 if 10000 - t <= 3000 else 1000) if t % 1000 < 100 else 0
    t -= 10000
    if t < 700: return 2000
    if BOB <= t < THROW:
        i, p = divmod(t - BOB, HALF)
        return (1050 if i % 2 else 700) + p * 2 if p < 190 else 0
    if THROW + 150 <= t < THROW + 600: return 2600 - (t - THROW - 150) * 4
    if SLAM <= t < SLAM + 200:
        x = (t // 12 + 1) * 2654435761 & 0xFFFFFFFF; x ^= x >> 15
        return 200 + x % 500
    if t < FIRE_END:
        for up, bang in reversed(ROCKETS):
            if bang <= t < bang + 280:
                x = (t // 12 + 1) * 2654435761 & 0xFFFFFFFF; x ^= x >> 15
                return 0 if (x >> 8) % 280 < t - bang else 200 + x % 900
            if up <= t < bang: return 1000 + 1800 * (t - up) // (bang - up)
        return 0
    if t < SONG_AT: return 0
    t = (t - SONG_AT) % SONG_MS
    for hz, ms in SONG:
        if t < ms: return hz if t < ms - 25 else 0
        t -= ms


(ROOT / "video").mkdir(exist_ok=True)
small = lambda f: Image.frombytes("L", (1920, 960), f).resize((512, 256), 0).convert("1")
gif = [small(f) for f in CLOCK[6:] for _ in range(10)] + [small(f) for f in SHOW[::2]]
gif[0].save(ROOT / "images" / "new_year_preview.gif", save_all=True, append_images=gif[1:], duration=100, loop=0, optimize=True)

total = 10000 + SONG_AT + PLAYS * SONG_MS
SR = 44100
hz = np.array([sound(t) for t in range(0, total, 10)], float).repeat(SR // 100)
pcm = np.where(hz > 0, 0.2 * np.sign(np.sin(2 * np.pi * np.cumsum(hz) / SR)), 0)
with tempfile.TemporaryDirectory() as tmp:
    wav = Path(tmp) / "a.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((pcm * 32767).astype("<i2").tobytes())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "1920x960", "-framerate", str(1000 // FMS),
                          "-i", "-", "-i", str(wav), "-r", "60", "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-map_metadata", "-1",
                          str(ROOT / "video" / "new_year_preview.mp4")], stdin=subprocess.PIPE)
    for t in range(0, total, FMS):
        f = (t - 10000) // FMS
        if f >= COUNT: f = LOOP + (f - LOOP) % (COUNT - LOOP)
        p.stdin.write(CLOCK[t // 1000] if t < 10000 else SHOW[f])
    p.stdin.close()
    print("ffmpeg", p.wait(), "| song", SONG_MS / 1000, "s | show", (total - 10000) / 1000, "s | beats", sum(n[1] for n in SONG) / Q / 4)
