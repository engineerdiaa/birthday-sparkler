"""Makes ../video/troll_preview.mp4 from the troll sketch (bomb beeps, silence, circus)
and ../images/troll_preview.gif (shorter, silent).

Run make_troll_frames.py first. Needs ffmpeg."""
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
INO = (ROOT / "troll" / "troll.ino").read_text(encoding="utf8")
HDR = (ROOT / "troll" / "troll_frames.h").read_text()
num = lambda n, src=HDR: int(re.search(rf"\b{n}\s*=\s*(\d+)", src).group(1))


def frames(name):
    body = HDR[HDR.index(name + "["):]
    body = body[body.index("PROGMEM = {"):body.index("};")]
    b = np.array([int(x, 16) for x in re.findall(r"0x([0-9A-F]{2})", body)], np.uint8).reshape(-1, 1024)
    return [(np.unpackbits(f).reshape(64, 128) * 255).repeat(15, 0).repeat(15, 1).tobytes() for f in b]


CLOCK, HAND = frames("CLOCK_FRAMES"), frames("HAND_FRAMES")
FMS, LOOP, SILENCE, PLAYS = num("FRAME_MS"), num("HAND_LOOP_START"), num("SILENCE_MS", INO), num("SONG_PLAYS", INO)
HZ = {n: int(v) for n, v in re.findall(r"\b(N_[A-G]S?\d) = (\d+)", INO)} | {"0": 0}
table = re.sub(r"//.*", "", INO[INO.index("CIRCUS[] = {") + 12:INO.index("uint32_t songMs")])
SONG = [(HZ[n], int(e) * 2 * FMS) for n, e in re.findall(r"\{(\w+), (\d+)\}", table)]
SONG_MS = sum(n[1] for n in SONG)
assert SONG_MS == 18 * 8 * 2 * FMS, "the tune should be 18 full bars"

BEEPS, t = [], 0                                   # same rules as the sketch
while t < 9500:
    gap = max((10000 - t) // 10, 70)
    BEEPS.append((t, min(gap // 2, 90), 1000 + t * 3 // 20)); t += gap
assert len(BEEPS) < 80
START = 10000 + SILENCE


def sound(t):
    if t < 10000:
        if t >= 9500: return 2500 + t - 9500
        at, ln, hz = [b for b in BEEPS if b[0] <= t][-1]
        return hz if t < at + ln else 0
    if t < START: return 0
    t = (t - START) % SONG_MS
    for hz, ms in SONG:
        if t < ms: return hz if t < ms - 30 else 0
        t -= ms


def picture(t):
    if t < START: return CLOCK[min(t // 1000, 10)]
    f = (t - START) // FMS
    return HAND[f if f < len(HAND) else LOOP + (f - LOOP) % (len(HAND) - LOOP)]


if __name__ == "__main__":
    (ROOT / "video").mkdir(exist_ok=True)
    small = lambda f: Image.frombytes("L", (1920, 960), f).resize((512, 256), 0).convert("1")
    gif = [small(f) for f in CLOCK[6:]] + [small(f) for f in HAND + HAND[LOOP:] * 2]
    times = [1000] * 4 + [SILENCE] + [60] * (len(gif) - 5)
    gif[0].save(ROOT / "images" / "troll_preview.gif", save_all=True, append_images=gif[1:], duration=times, loop=0, optimize=True)
    total, SR = START + PLAYS * SONG_MS, 44100
    hz = np.array([sound(t) for t in range(0, total, 10)], float).repeat(SR // 100)
    pcm = np.where(hz > 0, 0.2 * np.sign(np.sin(2 * np.pi * np.cumsum(hz) / SR)), 0)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((pcm * 32767).astype("<i2").tobytes())
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "1920x960", "-framerate", "60", "-i", "-",
                              "-i", str(wav), "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                              "-movflags", "+faststart", "-map_metadata", "-1", str(ROOT / "video" / "troll_preview.mp4")], stdin=subprocess.PIPE)
        for i in range(total * 60 // 1000): p.stdin.write(picture(i * 1000 // 60))
        p.stdin.close()
        print("ffmpeg", p.wait(), "| beeps", len(BEEPS), "| song", SONG_MS / 1000, "s | total", total / 1000, "s")
