"""Tao am thanh va nhac nen cho Ninja Bao Thu bang tong hop (numpy) - khong can file ngoai.

Chay:  python make_audio.py          -> tao cac file .wav trong assets/audio/
       python make_audio.py --force  -> tao lai tat ca
Game cung tu goi generate_all() neu thieu file, nen khong bat buoc phai chay tay.
Muon dung am thanh rieng: chep file .wav cung ten vao assets/audio/sfx hoac assets/audio/music.
"""
import os
import random
import sys
import wave

import numpy as np

SR = 22050
_RNG = np.random.default_rng(7)

# Cac thang am kieu Nhat (so nua cung tu chu am).
HIRAJOSHI = (0, 2, 3, 7, 8)
INSEN = (0, 1, 5, 7, 10)
YO = (0, 2, 5, 7, 9)


# --------------------------------------------------------------- nen tang
def _t(n):
    return np.arange(n) / SR


def _noise(n):
    return _RNG.uniform(-1.0, 1.0, n)


def _lowpass(x, k):
    if k <= 1:
        return x
    return np.convolve(x, np.ones(k) / k, mode="same")


def _highpass(x, k):
    return x - _lowpass(x, k)


def _decay(n, rate):
    return np.exp(-_t(n) * rate)


def _sweep(f0, f1, n):
    """Song sin doi tan so theo ham mu tu f0 den f1."""
    t = _t(n)
    freq = f0 * (f1 / f0) ** (t / max(t[-1], 1e-6))
    return np.sin(2 * np.pi * np.cumsum(freq) / SR)


def _fade(x, attack=0.004, release=0.012):
    x = x.copy()
    a = min(len(x), max(1, int(attack * SR)))
    r = min(len(x), max(1, int(release * SR)))
    x[:a] *= np.linspace(0, 1, a)
    x[-r:] *= np.linspace(1, 0, r)
    return x


def _norm(x, peak=0.9):
    m = float(np.max(np.abs(x))) or 1.0
    return x / m * peak


def _freq(midi):
    return 440.0 * 2 ** ((midi - 69) / 12.0)


def _add(buf, start, sig, gain=1.0):
    """Cong sig vao buf tai vi tri start; phan thua quay vong ve dau de nhac lap lien mach."""
    n = len(buf)
    start %= n
    end = start + len(sig)
    if end <= n:
        buf[start:end] += sig * gain
    else:
        k = n - start
        buf[start:] += sig[:k] * gain
        rest = sig[k:] * gain
        buf[:len(rest)] += rest


# --------------------------------------------------------------- nhac cu
def _pluck(freq, dur, bright=1.0):
    """Tieng dan koto / shamisen: cac hoa am tat dan, hoa am cao tat nhanh hon."""
    n = int(dur * SR)
    t = _t(n)
    sig = np.zeros(n)
    for k in range(1, 8):
        amp = 1.0 / k ** 1.3
        sig += amp * np.sin(2 * np.pi * freq * k * (1 + 0.0007 * k * k) * t) * np.exp(-t * (2.2 + 1.1 * k / bright))
    sig += _lowpass(_noise(n), 3) * np.exp(-t * 220) * 0.12
    return _fade(sig, 0.002, 0.02)


def _bell(freq, dur):
    """Chuong gio / chuong tuyet: cac thanh phan khong hai hoa."""
    n = int(dur * SR)
    t = _t(n)
    sig = np.zeros(n)
    for ratio, amp, dec in ((1, 1.0, 2.6), (2.0, 0.5, 3.8), (2.76, 0.35, 5.0), (5.4, 0.2, 8.0), (8.93, 0.1, 11.0)):
        sig += amp * np.sin(2 * np.pi * freq * ratio * t) * np.exp(-t * dec)
    return _fade(sig, 0.002, 0.03)


def _pad(freq, dur):
    """Nen am dai (giong sao truc): vai song sin lech nhe + rung nhe."""
    n = int(dur * SR)
    t = _t(n)
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.2 * t)
    sig = np.zeros(n)
    for detune in (-1.2, 0.0, 1.3):
        sig += np.sin(2 * np.pi * (freq + detune) * vib * t)
    sig += 0.35 * np.sin(2 * np.pi * freq * 2 * vib * t)
    sig += 0.04 * _lowpass(_noise(n), 6)
    env = np.minimum(1.0, t / 0.7) * np.minimum(1.0, np.maximum(0.0, (dur - t) / 0.9))
    return sig * env / 3.5


def _taiko(pitch=62.0, dur=0.5):
    n = int(dur * SR)
    body = _sweep(pitch * 2.4, pitch, n) * _decay(n, 8.5)
    skin = _lowpass(_noise(n), 3) * _decay(n, 45) * 0.45
    return _fade(body + skin, 0.001, 0.02)


def _hat():
    n = int(0.06 * SR)
    return _fade(_highpass(_noise(n), 4) * _decay(n, 75), 0.001, 0.01)


# --------------------------------------------------------------- hieu ung
def _sfx_shuriken():
    n = int(0.17 * SR)
    swoosh = _lowpass(_highpass(_noise(n), 40), 5) * np.minimum(1, _t(n) / 0.02) * _decay(n, 14) * 0.55
    ring = _sweep(2000, 750, n) * _decay(n, 24) * 0.25
    return _fade(swoosh + ring)


def _sfx_hit():
    n = int(0.15 * SR)
    return _fade(_sweep(230, 90, n) * _decay(n, 28) + _lowpass(_noise(n), 4) * _decay(n, 60) * 0.5)


def _sfx_enemy_die():
    n = int(0.42 * SR)
    return _fade(_sweep(420, 60, n) * _decay(n, 7) * 0.65 + _lowpass(_noise(n), 3) * _decay(n, 16) * 0.4)


def _sfx_hurt():
    n = int(0.3 * SR)
    wave_ = np.tanh(3.0 * _sweep(310, 100, n))
    return _fade(wave_ * _decay(n, 9) * 0.7 + _lowpass(_noise(n), 3) * _decay(n, 40) * 0.3)


def _sfx_block():
    n = int(0.24 * SR)
    t = _t(n)
    sig = np.zeros(n)
    for f, a, d in ((820, 1.0, 18), (1370, 0.7, 24), (2210, 0.5, 32), (3150, 0.3, 40)):
        sig += a * np.sin(2 * np.pi * f * t) * np.exp(-t * d)
    sig += _highpass(_noise(n), 4) * _decay(n, 150) * 0.5
    return _fade(sig, 0.001, 0.02)


def _sfx_heal():
    n = int(0.75 * SR)
    out = np.zeros(n)
    for i, midi in enumerate((72, 76, 79, 84)):
        tone = _bell(_freq(midi), 0.5) * 0.6
        _add(out, int(i * 0.1 * SR), tone)
    return out


def _sfx_dash():
    n = int(0.3 * SR)
    t = _t(n)
    env = np.minimum(1, t / 0.05) * np.exp(-np.maximum(0, t - 0.05) * 9)
    return _fade(_lowpass(_highpass(_noise(n), 60), 3) * env * 0.6 + _sweep(280, 900, n) * env * 0.2)


def _sfx_clone():
    n = int(0.45 * SR)
    puff = _lowpass(_noise(n), 6) * _decay(n, 9) * 0.7
    ping = _sweep(700, 1500, n) * _decay(n, 7) * 0.3
    return _fade(puff + ping, 0.003, 0.03)


def _sfx_fireball():
    n = int(0.6 * SR)
    t = _t(n)
    env = np.minimum(1, t / 0.09) * np.exp(-np.maximum(0, t - 0.09) * 4.5)
    roar = _lowpass(_noise(n), 7) * env * 0.8
    rumble = _sweep(110, 320, n) * env * 0.35
    crackle = (_RNG.random(n) > 0.995) * _noise(n) * env * 0.8
    return _fade(roar + rumble + _lowpass(crackle, 2))


def _sfx_boss_warn():
    out = np.zeros(int(0.62 * SR))
    for i, midi in enumerate((55, 58, 55)):
        n = int(0.14 * SR)
        tone = np.tanh(2.5 * np.sin(2 * np.pi * _freq(midi) * _t(n))) * 0.7
        _add(out, int(i * 0.2 * SR), _fade(tone, 0.004, 0.04))
    return out


def _sfx_boss_skill():
    n = int(0.65 * SR)
    return _fade(_sweep(130, 38, n) * _decay(n, 5) * 0.9 + _lowpass(_noise(n), 8) * _decay(n, 9) * 0.5)


def _sfx_boss_appear():
    n = int(1.7 * SR)
    t = _t(n)
    sig = _sweep(160, 55, n) * _decay(n, 2.2) * 0.5
    for ratio, amp, dec in ((1, 1.0, 1.6), (1.5, 0.6, 2.0), (2.01, 0.5, 2.6), (2.76, 0.35, 3.4), (4.1, 0.2, 5.0)):
        sig += amp * np.sin(2 * np.pi * 65 * ratio * t) * np.exp(-t * dec)
    return _fade(sig, 0.01, 0.1)


def _sfx_boss_die():
    n = int(1.6 * SR)
    return _fade(_lowpass(_noise(n), 9) * _decay(n, 2.6) * 0.8 + _sweep(220, 30, n) * _decay(n, 2.4) * 0.8, 0.003, 0.15)


def _sfx_player_die():
    n = int(1.0 * SR)
    return _fade(_sweep(340, 42, n) * _decay(n, 3) * 0.8 + _lowpass(_noise(n), 5) * _decay(n, 8) * 0.4, 0.003, 0.1)


def _sfx_wave():
    return _taiko(58, 0.55)


def _sfx_enemy_shoot():
    n = int(0.1 * SR)
    return _fade(_sweep(950, 480, n) * _decay(n, 28) * 0.5 + _lowpass(_noise(n), 3) * _decay(n, 60) * 0.2)


def _sfx_menu_move():
    n = int(0.05 * SR)
    return _fade(np.sin(2 * np.pi * 880 * _t(n)) * 0.6, 0.002, 0.02)


def _sfx_menu_select():
    out = np.zeros(int(0.2 * SR))
    for i, f in enumerate((660, 990)):
        n = int(0.09 * SR)
        _add(out, int(i * 0.07 * SR), _fade(np.sin(2 * np.pi * f * _t(n)) * _decay(n, 14), 0.002, 0.02))
    return out


def _sfx_deny():
    n = int(0.14 * SR)
    return _fade(np.sign(np.sin(2 * np.pi * 140 * _t(n))) * _decay(n, 16) * 0.45, 0.002, 0.03)


SFX = {
    "shuriken": (_sfx_shuriken, 0.5), "hit": (_sfx_hit, 0.65), "enemy_die": (_sfx_enemy_die, 0.9),
    "hurt": (_sfx_hurt, 0.9), "block": (_sfx_block, 0.9), "heal": (_sfx_heal, 0.85),
    "dash": (_sfx_dash, 0.85), "clone": (_sfx_clone, 0.85), "fireball": (_sfx_fireball, 0.95),
    "boss_warn": (_sfx_boss_warn, 0.6), "boss_skill": (_sfx_boss_skill, 0.95),
    "boss_appear": (_sfx_boss_appear, 0.95), "boss_die": (_sfx_boss_die, 0.95),
    "player_die": (_sfx_player_die, 0.95), "wave": (_sfx_wave, 0.9), "enemy_shoot": (_sfx_enemy_shoot, 0.4),
    "menu_move": (_sfx_menu_move, 0.4), "menu_select": (_sfx_menu_select, 0.8), "deny": (_sfx_deny, 0.5),
}


# --------------------------------------------------------------- nhac nen
def _phrase(rng, prob, steps, start_deg, cadence=False):
    out, deg = [], start_deg
    for s in range(steps):
        strong = s % 4 == 0 and rng.random() < 0.9
        if strong or rng.random() < prob:
            deg = max(-2, min(8, deg + rng.choice((-2, -1, -1, 0, 1, 1, 2))))
            out.append((s, deg, rng.choice((2, 3, 4))))
    if cadence:
        out = [n for n in out if n[0] < steps - 4]
        out.append((steps - 4, 0, 8))
    return out


def build_music(spec):
    rng = random.Random(spec["seed"])
    step = 60.0 / spec["bpm"] / 2.0                  # 1 nua phach
    bars = spec["bars"]
    n = int(round(bars * 8 * step * SR))
    buf = np.zeros(n)
    scale, root = spec["scale"], spec["root"]

    def dm(d):
        octave, idx = divmod(d, len(scale))
        return root + 12 * octave + scale[idx]

    chords = (0, 3, 0, 4)
    two_bars = 16 * step
    for c in range(bars // 2):
        d = chords[c % 4]
        start = int(c * two_bars * SR)
        for dd, g in ((d, 1.0), (d + 2, 0.7), (d + 4, 0.55)):
            _add(buf, start, _pad(_freq(dm(dd)), two_bars + 0.9), spec["pad"] * g * 0.2)
        _add(buf, start, _pad(_freq(dm(d) - 12), two_bars + 0.9), spec["pad"] * 0.25)

    if spec["mel_gain"] > 0:
        a = _phrase(rng, spec["prob"], 32, 2)
        tail = [(s + 24, d, u) for s, d, u in _phrase(rng, spec["prob"], 8, 2, cadence=True)]
        b = [x for x in a if x[0] < 24] + tail
        phrases = [a, b]
        for p in range((bars * 8) // 32):
            for s, deg, dur in phrases[p % 2]:
                f = _freq(dm(deg + spec["mel_off"]))
                length = dur * step + 0.6
                tone = _bell(f, length) if spec["mel"] == "bell" else _pluck(f, length)
                _add(buf, int((p * 32 + s) * step * SR), tone, spec["mel_gain"] * 0.42)

    drums = spec["drums"]
    for bar in range(bars):
        pattern = drums[bar % len(drums)]
        for i, ch in enumerate(pattern):
            at = int((bar * 8 + i) * step * SR)
            if ch == "X":
                _add(buf, at, _taiko(root_pitch(root), 0.55), spec["drum_gain"])
            elif ch == "o":
                _add(buf, at, _taiko(root_pitch(root) * 1.8, 0.3), spec["drum_gain"] * 0.55)
            elif ch == "h":
                _add(buf, at, _hat(), spec["drum_gain"] * 0.5)
        if spec.get("bass"):
            d = chords[(bar // 2) % 4]
            for i in range(0, 8, 2):
                _add(buf, int((bar * 8 + i) * step * SR), _pluck(_freq(dm(d) - 12), step * 2 + 0.2, 0.7),
                     spec["bass"] * 0.55)

    return _norm(buf, 0.8)


def root_pitch(midi):
    return max(48.0, min(80.0, _freq(midi) * 0.5))


def _jingle_win():
    out = np.zeros(int(4.6 * SR))
    for t0, midi in ((0.0, 62), (0.26, 67), (0.52, 69), (0.78, 71), (1.04, 74)):
        _add(out, int(t0 * SR), _pluck(_freq(midi), 1.4), 0.5)
    for midi in (74, 79, 81):
        _add(out, int(1.5 * SR), _pad(_freq(midi - 12), 3.0), 0.5)
        _add(out, int(1.5 * SR), _bell(_freq(midi), 2.8), 0.3)
    _add(out, 0, _taiko(60, 0.6), 0.9)
    _add(out, int(1.5 * SR), _taiko(60, 0.8), 1.0)
    return _norm(out, 0.8)


def _jingle_gameover():
    out = np.zeros(int(6.0 * SR))
    for t0, midi in ((0.0, 69), (0.7, 67), (1.4, 62), (2.1, 60), (3.0, 57)):
        _add(out, int(t0 * SR), _pluck(_freq(midi), 1.6, 0.7), 0.5)
        _add(out, int(t0 * SR), _bell(_freq(midi - 12), 2.0), 0.25)
    _add(out, int(3.0 * SR), _pad(_freq(45), 3.0), 0.6)
    _add(out, int(3.0 * SR), _pad(_freq(52), 3.0), 0.4)
    _add(out, int(3.0 * SR), _taiko(48, 0.9), 0.9)
    return _norm(out, 0.8)


MUSIC_SPECS = {
    # Menu: cham, huyen ao, khong trong.
    "menu": dict(bpm=66, root=45, scale=HIRAJOSHI, bars=8, mel="bell", prob=0.30, mel_off=5, mel_gain=0.9,
                 pad=1.0, drums=["........"], drum_gain=0.0, seed=11),
    # Man 1: Rung tre - nhip vua, dan koto, trong nhe.
    "stage_1": dict(bpm=96, root=50, scale=HIRAJOSHI, bars=8, mel="pluck", prob=0.45, mel_off=5, mel_gain=1.0,
                    pad=0.7, drums=["X.......", "..o...o.", "X...o...", "..o.o.o."], drum_gain=0.55,
                    bass=0.6, seed=21),
    # Man 2: Lang tuyet - thua, chuong bang gia.
    "stage_2": dict(bpm=80, root=55, scale=YO, bars=8, mel="bell", prob=0.38, mel_off=5, mel_gain=1.0,
                    pad=1.0, drums=["o.......", "........", "o...h...", "........"], drum_gain=0.45, seed=31),
    # Man 3: Nui lua - nang, trong don dap.
    "stage_3": dict(bpm=112, root=43, scale=INSEN, bars=8, mel="pluck", prob=0.5, mel_off=5, mel_gain=0.9,
                    pad=0.9, drums=["X.o.X.o.", "X.o.XoXo", "X.o.X.o.", "XooXXoXo"], drum_gain=0.8,
                    bass=0.8, seed=41),
    # Boss: nhanh, don dap day dac.
    "boss_1": dict(bpm=132, root=50, scale=HIRAJOSHI, bars=8, mel="pluck", prob=0.62, mel_off=5, mel_gain=1.0,
                   pad=0.6, drums=["XhohXhoh", "XhohXoXo"], drum_gain=0.85, bass=0.9, seed=51),
    "boss_2": dict(bpm=126, root=52, scale=INSEN, bars=8, mel="bell", prob=0.6, mel_off=5, mel_gain=1.0,
                   pad=0.8, drums=["XhohXhoh", "XhohXoXo"], drum_gain=0.85, bass=0.9, seed=61),
    "boss_3": dict(bpm=140, root=43, scale=INSEN, bars=8, mel="pluck", prob=0.66, mel_off=5, mel_gain=1.0,
                   pad=0.8, drums=["XoXoXoXo", "XhoXXhoX"], drum_gain=1.0, bass=1.0, seed=71),
}
MUSIC_EXTRA = {"win": _jingle_win, "gameover": _jingle_gameover}


# --------------------------------------------------------------- ghi file
def _save(path, x):
    data = (np.clip(x, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(data.tobytes())


def expected_files(folder):
    files = [os.path.join(folder, "sfx", f"{name}.wav") for name in SFX]
    files += [os.path.join(folder, "music", f"{name}.wav") for name in list(MUSIC_SPECS) + list(MUSIC_EXTRA)]
    return files


def missing_files(folder):
    return [p for p in expected_files(folder) if not os.path.isfile(p)]


def generate_all(folder, force=False, verbose=True):
    os.makedirs(os.path.join(folder, "sfx"), exist_ok=True)
    os.makedirs(os.path.join(folder, "music"), exist_ok=True)
    for name, (fn, peak) in SFX.items():
        path = os.path.join(folder, "sfx", f"{name}.wav")
        if force or not os.path.isfile(path):
            _save(path, _norm(fn(), peak))
    for name, spec in MUSIC_SPECS.items():
        path = os.path.join(folder, "music", f"{name}.wav")
        if force or not os.path.isfile(path):
            if verbose:
                print(f"[Audio] Dang tao nhac: {name}")
            _save(path, build_music(spec))
    for name, fn in MUSIC_EXTRA.items():
        path = os.path.join(folder, "music", f"{name}.wav")
        if force or not os.path.isfile(path):
            _save(path, fn())
    if verbose:
        print("[Audio] Hoan tat:", folder)


if __name__ == "__main__":
    target = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "audio")
    generate_all(target, force="--force" in sys.argv)
