"""Turns the songs in the sketch into WAV files that sound like the buzzer.

Writes ../song_preview_birthday.wav, ..._we_wish_you.wav and ..._jingle_bells.wav,
from the same tables and speeds the ESP32 plays. Run:  python make_song_previews.py
"""
import re
import wave
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
INO = (HERE.parent / "birthday_sparkler" / "birthday_sparkler.ino").read_text(encoding="utf8")
HZ = {n: int(v) for n, v in re.findall(r"\b(N_[A-G]\d) = (\d+)", INO)}
HZ["0"] = 0
SR = 44100


def song(name):
    body = re.search(r"const Note " + name + r"\[\] = \{(.*?)\n\};", INO, re.S).group(1)
    ms = int(re.search(r"SONG_ENTRY\(" + name + r", (\d+)\)", INO).group(1))
    return [(HZ[n], int(q) * ms) for n, q in re.findall(r"\{(\w+), (\d+)\}", re.sub(r"//.*", "", body))]


def render(notes):
    out = []
    for hz, ms in notes:
        t = np.arange(int(SR * ms / 1000)) / SR
        tone = 0.2 * np.sign(np.sin(2 * np.pi * hz * t)) if hz else 0 * t
        out.append(np.where(t < (ms - 25) / 1000, tone, 0))         # same 25 ms gap as the sketch
    return np.concatenate(out)


if __name__ == "__main__":
    for name in ("BIRTHDAY", "WE_WISH_YOU", "JINGLE_BELLS"):
        x = render(song(name))
        with wave.open(str(HERE.parent / f"song_preview_{name.lower()}.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((x * 32767).astype("<i2").tobytes())
        print(name, f"{len(x) / SR:.1f} s")
