"""Original synthesized background track (royalty-free, made from scratch). Usage: music.py out.wav seconds"""
import sys, wave
import numpy as np

SR = 44100
SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 7
rng = np.random.default_rng(SEED)
BPM = [104, 108, 112, 116, 120, 124][SEED % 6]
BEAT = 60 / BPM
BAR = BEAT * 4
PROGS = [
    [(57, [57, 60, 64, 69]), (53, [53, 57, 60, 65]), (48, [52, 55, 60, 64]), (55, [55, 59, 62, 67])],  # Am F C G
    [(48, [48, 52, 55, 60]), (55, [55, 59, 62, 67]), (57, [57, 60, 64, 69]), (53, [53, 57, 60, 65])],  # C G Am F
    [(50, [50, 53, 57, 62]), (46, [46, 50, 53, 58]), (53, [53, 57, 60, 65]), (48, [48, 52, 55, 60])],  # Dm Bb F C
    [(52, [52, 55, 59, 64]), (48, [48, 52, 55, 60]), (55, [55, 59, 62, 67]), (50, [50, 54, 57, 62])],  # Em C G D
    [(53, [53, 57, 60, 64]), (55, [55, 59, 62, 65]), (52, [52, 55, 59, 62]), (57, [57, 60, 64, 67])],  # Fmaj7 G7 Em7 Am7
]
TRANSPOSE = [0, 2, -2, 3, -3][(SEED // 6) % 5]


def note(n):  # midi -> Hz
    return 440 * 2 ** ((n - 69) / 12)


def lowpass(x, cutoff):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, len(x))


def highpass(x, cutoff):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (cutoff / np.maximum(f, 1)) ** 4)
    return np.fft.irfft(X, len(x))


def saw(freq, t, phase=0):
    return 2 * ((freq * t + phase) % 1) - 1


def build(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    L = np.zeros(n); R = np.zeros(n)
    # Am - F - C - G (midi roots) with voicings
    prog = [(r + TRANSPOSE, [x + TRANSPOSE for x in c]) for r, c in PROGS[SEED % len(PROGS)]]
    nbars = int(np.ceil(dur / BAR)) + 1

    # ---- pad ----
    pad = np.zeros(n)
    for b in range(nbars):
        root, chord = prog[b % 4]
        s0 = int(b * BAR * SR); s1 = min(n, int((b + 1) * BAR * SR + 0.3 * SR))
        if s0 >= n:
            break
        tt = t[s0:s1] - b * BAR
        seg = np.zeros(s1 - s0)
        for m in chord:
            for det in (-0.12, 0.0, 0.12):
                seg += saw(note(m) * 2 ** (det / 12), tt, rng.random())
        env = np.minimum(1, tt / 0.35) * np.minimum(1, np.maximum(0, (BAR + 0.3 - tt) / 0.3))
        pad[s0:s1] += seg * env
    pad = lowpass(pad, 2200) * 0.08
    # ---- sub bass with sidechain ----
    bass = np.zeros(n)
    for b in range(nbars):
        root, _ = prog[b % 4]
        for k in range(8):  # eighth notes
            st = b * BAR + k * BEAT / 2
            s0 = int(st * SR)
            if s0 >= n:
                break
            ln = int(BEAT / 2 * SR * 0.92)
            tt = np.arange(min(ln, n - s0)) / SR
            f = note(root - 12)
            env = np.exp(-tt * 3) * np.minimum(1, tt / 0.01)
            bass[s0:s0 + len(tt)] += (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(4 * np.pi * f * tt)) * env
    bass = lowpass(bass, 300) * 0.22
    # ---- kick, hats, clap ----
    kick = np.zeros(n); hats = np.zeros(n); clap = np.zeros(n)
    side = np.ones(n)
    start_drums = BAR * 1  # intro bar without drums
    nb = int(dur / BEAT) + 1
    for i in range(nb):
        st = i * BEAT
        s0 = int(st * SR)
        if s0 >= n:
            break
        if st >= start_drums - 1e-6:
            ln = min(int(0.45 * SR), n - s0)
            tt = np.arange(ln) / SR
            fr = 45 + 95 * np.exp(-tt * 28)
            ph = 2 * np.pi * np.cumsum(fr) / SR
            kick[s0:s0 + ln] += np.sin(ph) * np.exp(-tt * 7)
            sc = 1 - 0.75 * np.exp(-tt * 9)
            side[s0:s0 + ln] = np.minimum(side[s0:s0 + ln], sc)
            if i % 2 == 1:
                ln2 = min(int(0.25 * SR), n - s0)
                tt2 = np.arange(ln2) / SR
                clap[s0:s0 + ln2] += rng.standard_normal(ln2) * np.exp(-tt2 * 22)
        # off-beat hats
        h0 = int((st + BEAT / 2) * SR)
        if st >= start_drums / 2 and h0 < n:
            ln = min(int(0.07 * SR), n - h0)
            hats[h0:h0 + ln] += rng.standard_normal(ln) * np.exp(-np.arange(ln) / SR * 60)
    hats = highpass(hats, 7000) * 0.10
    clap = highpass(lowpass(clap, 5000), 900) * 0.16
    kick *= 0.45
    # ---- arpeggio pluck with stereo delay ----
    arp = np.zeros(n)
    for b in range(nbars):
        _, chord = prog[b % 4]
        if b < 1:
            continue
        pattern = [chord[0] + 12, chord[1] + 12, chord[2] + 12, chord[3] + 12, chord[2] + 12, chord[1] + 12, chord[3] + 12, chord[2] + 24]
        for k in range(16):
            st = b * BAR + k * BEAT / 4
            s0 = int(st * SR)
            if s0 >= n:
                break
            m = pattern[k % 8]
            ln = min(int(0.22 * SR), n - s0)
            tt = np.arange(ln) / SR
            f = note(m)
            tri = 2 * np.abs(2 * ((f * tt) % 1) - 1) - 1
            arp[s0:s0 + ln] += tri * np.exp(-tt * 18) * (0.8 if k % 4 == 0 else 0.55)
    arp = lowpass(arp, 4500) * 0.13
    dl = int(BEAT * 0.75 * SR)
    arpL = arp.copy(); arpR = arp.copy()
    arpL[dl:] += 0.4 * arp[:-dl]
    arpR[dl * 2 // 3:] += 0.4 * arp[:-(dl * 2 // 3)]
    # ---- riser into bar 1 and shimmer ----
    rz = np.zeros(n)
    r0, r1 = int(max(0, (BAR - 1.4)) * SR), int(BAR * SR)
    tt = np.linspace(0, 1, r1 - r0)
    noise = rng.standard_normal(r1 - r0)
    rz[r0:r1] = highpass(noise, 2000) * tt ** 2 * 0.06
    # mix
    padS = pad * side
    bassS = bass * side
    L = padS * 1.0 + bassS + kick + hats * 0.8 + clap + arpL + rz
    R = padS * 0.95 + bassS + kick + hats * 1.2 + clap + arpR + rz
    # fades
    fi = np.minimum(1, t / 0.4)
    fo = np.minimum(1, np.maximum(0, (dur - t) / 1.6))
    L *= fi * fo; R *= fi * fo
    st = np.stack([L, R], 1)
    st = np.tanh(st * 1.4) / np.tanh(1.4)
    st *= 0.85 / np.max(np.abs(st))
    return st


if __name__ == "__main__":
    out, dur = sys.argv[1], float(sys.argv[2])
    st = build(dur)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())
