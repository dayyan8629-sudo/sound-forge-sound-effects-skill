#!/usr/bin/env python3
"""Sound Forge engine: study video, render layered recipes, measure, mux."""
import argparse, csv, hashlib, io, json, re, subprocess, sys, urllib.parse, urllib.request, wave
from pathlib import Path
import numpy as np

SR = 48000
db = lambda x: 20 * np.log10(np.maximum(x, 1e-9))
amp = lambda d: 10 ** (d / 20)


def ff(*args, **kw):
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], capture_output=True, **kw)
    if r.returncode:
        sys.exit("ffmpeg failed: " + r.stderr.decode(errors="replace")[-800:])
    return r.stdout


def load(path, start=0, dur=None):
    a = ["-ss", start] + (["-t", dur] if dur else []) + ["-i", path, "-f", "f32le", "-ac", 2, "-ar", SR, "-"]
    return np.frombuffer(ff(*a), np.float32).reshape(-1, 2).T.astype(float)


def save(path, x):
    y = (np.clip(x, -1, 1) * 32767 + np.random.default_rng(0).uniform(-.5, .5, x.shape)).round()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.clip(y, -32768, 32767).astype("<i2").T.tobytes())


# ---------- helpers ----------
def curve(v, n, log=False):
    if isinstance(v, (int, float)):
        return np.full(n, float(v))
    t, y = np.array(v, float).T
    if log:
        return np.exp(np.interp(np.arange(n) / SR, t, np.log(np.maximum(y, 1e-3))))
    return np.interp(np.arange(n) / SR, t, y)


def norm(x):
    p = np.abs(x).max() if x.size else 0
    return x / p if p > 1e-9 else x


def butter(x, fc, kind, order=4):
    """Causal Butterworth, applied as a frequency response."""
    n = x.shape[-1]; size = 1 << int(np.ceil(np.log2(n + SR // 2)))
    f = np.fft.rfftfreq(size, 1 / SR); fc = min(max(fc, 5), SR * .49)
    s = 1j * np.tan(np.pi * np.minimum(f, SR * .4999) / SR) / np.tan(np.pi * fc / SR)
    if kind == "high":
        s = 1 / np.where(s == 0, 1e-12j, s)
    h = np.ones_like(s)
    for k in range(order):
        h = h / (s - np.exp(1j * np.pi * (2 * k + order + 1) / (2 * order)))
    return np.fft.irfft(np.fft.rfft(x, size) * h, size)[..., :n]


def sweep(x, fc, kind, order=4):
    """Filter whose cutoff moves over time (short-time spectra)."""
    N, H = 1024, 256; n = x.shape[-1]; w = np.sqrt(np.hanning(N + 1)[:N])
    p = np.pad(x, ((0, 0), (N, N + H))); out = np.zeros_like(p); f = np.fft.rfftfreq(N, 1 / SR)
    for i in range(0, p.shape[1] - N, H):
        c = fc[min(max(i - N // 2, 0), n - 1)]
        r = (f / c) if kind == "low" else c / np.maximum(f, 1e-6)
        g = 1 / np.sqrt(1 + np.minimum(r, 1e6) ** (2 * order))
        out[:, i:i + N] += np.fft.irfft(np.fft.rfft(p[:, i:i + N] * w) * g, N) * w
    return out[:, N:N + n] / 2


def filt(x, fc, kind):
    if isinstance(fc, (int, float)):
        return butter(x, fc, kind)
    return sweep(x, curve(fc, x.shape[1], True), kind)


def resample(x, st):
    if not st:
        return x
    n = max(2, int(x.shape[1] / 2 ** (st / 12))); t = np.linspace(0, x.shape[1] - 1, n)
    if st > 0:
        x = butter(x, SR * .47 / 2 ** (st / 12), "low", 8)
    return np.stack([np.interp(t, np.arange(x.shape[1]), c) for c in x])


def convolve(x, ir):
    n = x.shape[1] + ir.shape[1]; size = 1 << int(np.ceil(np.log2(n)))
    return np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:, :n]


# ---------- sources ----------
MODES = {"metal": ([1, 1.51, 2.08, 2.76, 3.6, 5.4, 6.9, 8.93], .25), "glass": ([1, 2.32, 4.25, 6.63, 9.38], .5),
         "wood": ([1, 2.57, 4.1, 5.9], 1.4), "stone": ([1, 1.34, 1.9, 2.4, 3.3, 4.7], 1.0)}


def noise(rng, n, color="white", ch=2):
    s = np.fft.rfft(rng.standard_normal((ch, n))); f = np.fft.rfftfreq(n, 1 / SR); f[0] = 1e9
    s *= np.maximum(f, 20) ** -{"white": 0, "pink": .5, "brown": 1}[color]
    return norm(np.fft.irfft(s, n))


def source(s, rng, base):
    g = s["gen"]
    if g == "sample":
        x = load((base / s["path"]).resolve(), s.get("start", 0), s.get("dur"))
        return resample(x, s.get("pitch_st", 0))
    dur = s.get("dur", s.get("decay", 1) * 1.2); n = max(int(dur * SR), 64); t = np.arange(n) / SR
    if g == "noise":
        return noise(rng, n, s.get("color", "white"))
    if g == "tone":
        f = curve(s["freq"], n, True); v = s.get("voices", 1); out = np.zeros((2, n)); wv = s.get("wave", "sine")
        for i in range(v):
            pos = (i / (v - 1) * 2 - 1) if v > 1 else 0
            fi = f * 2 ** (pos * s.get("detune", 12) / 1200)
            ph = 2 * np.pi * np.cumsum(fi) / SR + (rng.uniform(0, 6.28) if v > 1 else 0)
            if wv == "sine":
                y = np.sin(ph)
            else:  # additive, so nothing aliases
                y = np.zeros(n)
                for k in range(1, 41):
                    if wv != "saw" and k % 2 == 0:
                        continue
                    a = {"saw": 1 / k, "square": 1 / k, "tri": (-1) ** ((k - 1) // 2) / k ** 2}[wv]
                    y += a * np.sin(k * ph) * (fi * k < SR * .45)
            out += y * np.array([[1 - .6 * max(pos, 0)], [1 + .6 * min(pos, 0)]])
        return norm(out)
    if g == "fm":
        ph = 2 * np.pi * np.cumsum(curve(s["freq"], n, True)) / SR
        y = np.sin(ph + curve(s.get("index", 3), n) * np.sin(ph * s.get("ratio", 1.41)))
        return np.stack([y, y])
    if g == "modal":
        ratios, damp = MODES[s.get("material", "metal")]; out = np.zeros((2, n))
        for i, r in enumerate(ratios):
            f = s["freq"] * r * rng.uniform(.995, 1.005)
            if f > SR * .45:
                break
            y = np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-6.9 * t / (s.get("decay", 1) / r ** damp)) / (i + 1) ** .7
            p = rng.uniform(-.3, .3); out += y * np.array([[1 - p], [1 + p]])
        return norm(out * np.minimum(t / .0005, 1))
    if g == "grains":
        out = np.zeros((2, n + SR)); rate = curve(s.get("rate", 40), n); lo, hi = s.get("low", 800), s.get("high", 6000)
        for i in np.flatnonzero(rng.random(n) < rate / SR):
            m = max(int(s.get("size", .02) * rng.uniform(.4, 1.6) * SR), 32); tt = np.arange(m) / SR
            f = np.exp(rng.uniform(np.log(lo), np.log(hi))); y = np.sin(2 * np.pi * f * tt + rng.uniform(0, 6.28))
            if s.get("kind", "noise") == "noise":  # noise ring-modulated to the grain's pitch
                y = y * np.repeat(rng.standard_normal(m // 6 + 1), 6)[:m]
            y *= np.exp(-6 * tt / tt[-1]) * np.minimum(tt / .0005, 1) * rng.uniform(.15, 1) ** 2
            e = min(i + m, n + SR); p = rng.uniform(0, 1)
            out[:, i:e] += y[:e - i] * np.array([[np.cos(p * 1.57)], [np.sin(p * 1.57)]])
        return norm(out[:, :n + int(s.get("size", .02) * 1.6 * SR)])
    sys.exit(f"unknown source gen: {g}")


# ---------- chain ----------
def apply(x, o, rng):
    k = o["op"]; n = x.shape[1]; t = np.arange(n) / SR
    if k == "env": return x * curve(o["points"], n)
    if k == "decay":
        a = max(o.get("attack", .001), 1e-4)
        return x * np.minimum(t / a, 1) * np.exp(-6.9 * np.maximum(t - a, 0) / o["time"])
    if k == "lowpass": return filt(x, o["freq"], "low")
    if k == "highpass": return filt(x, o["freq"], "high")
    if k == "bandpass": return filt(filt(x, o["low"], "high"), o["high"], "low")
    if k == "drive": return np.tanh(norm(x) * o.get("amount", 3))
    if k == "crush":
        q = 2 ** (o.get("bits", 8) - 1); return np.round(norm(x) * q) / q
    if k == "tremolo": return x * (1 - o.get("depth", .5) * (.5 + .5 * np.sin(2 * np.pi * np.cumsum(curve(o["rate"], n)) / SR)))
    if k == "reverse": return x[:, ::-1]
    if k == "pitch": return resample(x, o["st"])
    if k == "widen":
        d = int(.011 * SR); a = o.get("amount", .5); s = np.pad(x.mean(0), (d, 0))[:n] * a * .5
        return x + np.stack([s, -s])  # cancels in mono
    if k == "fade":
        i, u = o.get("in", 0), o.get("out", 0); e = np.ones(n)
        if i: e *= np.minimum(t / i, 1)
        if u: e *= np.clip((n / SR - t) / u, 0, 1)
        return x * e
    if k == "delay":
        d = int(o["time"] * SR); fb = min(o.get("feedback", .4), .95); r = int(np.ceil(np.log(.001) / np.log(max(fb, .01))))
        out = np.pad(x, ((0, 0), (0, d * r)))
        for i in range(1, r + 1):
            out[:, i * d:i * d + n] += x * o.get("mix", .4) * fb ** (i - 1)
        return out
    if k == "reverb":
        d = o.get("decay", 1.5); m = int(d * SR); tt = np.arange(m) / SR; w = noise(rng, m)
        lo = butter(w, o.get("dark", 4000), "low", 2)
        ir = lo * np.exp(-6.9 * tt / d) + (w - lo) * np.exp(-6.9 * tt / (d * .35))
        ir = butter(np.pad(ir, ((0, 0), (int(.012 * SR), 0))), 150, "high", 2)
        wet = convolve(x, ir / np.sqrt((ir ** 2).sum(1, keepdims=True))); mix = o.get("mix", .3)
        wet *= np.sqrt((x ** 2).sum() / max((wet ** 2).sum(), 1e-12))
        return np.pad(x, ((0, 0), (0, wet.shape[1] - n))) * (1 - mix) + wet * mix * 1.5
    sys.exit(f"unknown chain op: {k}")


# ---------- measuring ----------
def smooth(x, sec):
    m = max(int(sec * SR), 1); c = np.cumsum(np.pad((x ** 2).mean(0), (m, 0)))
    return np.sqrt(np.maximum((c[m:] - c[:-m]) / m, 0))


def loudness(x):
    """(integrated, max momentary) LUFS, ITU-R BS.1770 K-weighting at 48 kHz."""
    n = max(x.shape[1], int(.4 * SR)); x = np.pad(x, ((0, 0), (0, n - x.shape[1])))
    size = 1 << int(np.ceil(np.log2(n + SR))); z = np.exp(-2j * np.pi * np.fft.rfftfreq(size))
    h = (1.53512485958697 - 2.69169618940638 * z + 1.19839281085285 * z**2) / (1 - 1.69065929318241 * z + .73248077421585 * z**2)
    h = h * (1 - 2 * z + z**2) / (1 - 1.99004745483398 * z + .99007225036621 * z**2)
    y = np.fft.irfft(np.fft.rfft(x, size) * h, size)[:, :n]
    c = np.cumsum(np.pad((y ** 2).sum(0), (1, 0))); W = int(.4 * SR); i = np.arange(0, n - W + 1, SR // 10)
    p = (c[i + W] - c[i]) / W; L = lambda v: -.691 + 10 * np.log10(max(v, 1e-12))
    g = p[p > 10 ** ((-70 + .691) / 10)]
    if not len(g): return -120., -120.
    g = g[g > g.mean() * .1]
    return float(L(g.mean())), float(L(p.max()))


def true_peak(x):
    n = x.shape[1]; size = 1 << int(np.ceil(np.log2(n + 1024))); s = np.fft.rfft(x, size)
    return np.abs(np.fft.irfft(s, size * 4)).max() * 4


def limit(x, ceil):
    W = 241; need = np.minimum(1, ceil / np.maximum(np.abs(x).max(0), 1e-9)); p = np.pad(need, W, mode="edge")
    m = np.lib.stride_tricks.sliding_window_view(p, W).min(1); k = np.hanning(W + 2)[1:-1]; k /= k.sum()
    g = np.convolve(m, k, "valid"); o = (len(g) - x.shape[1]) // 2
    return x * g[o:o + x.shape[1]], -db(g.min())


def bands(x):
    p = (np.abs(np.fft.rfft(x)) ** 2).sum(0); f = np.fft.rfftfreq(x.shape[1], 1 / SR); tot = p.sum() or 1
    e = [20, 90, 300, 1500, 6000, 20000]; names = ["sub", "low", "mid", "high", "air"]
    return {k: round(float(100 * p[(f >= a) & (f < b)].sum() / tot), 1) for k, a, b in zip(names, e, e[1:])}


def onset(x, at, win=.1):
    """Offset in ms from `at` to the steepest loudness rise near it, and the size of the rise."""
    e = smooth(x, .004); h = int(.006 * SR); a = max(int((at - win) * SR), 0); b = min(int((at + win) * SR), x.shape[1] - h)
    if b <= a: return None, 0
    r = e[a + h:b + h] - e[a:b]; i = int(r.argmax()); before = e[max(a + i - h, 0):a + i + 1].mean()
    return round((a + i + h / 2) / SR * 1000 - at * 1000, 1), float(db(e[a + i + 2 * h if a + i + 2 * h < len(e) else -1]) - db(before))


# ---------- render ----------
def when(v, beats):
    if isinstance(v, (int, float)): return float(v)
    m = re.fullmatch(r"\s*([A-Za-z_]\w*)\s*([+-]\s*[\d.]+)?\s*", v)
    if not m or m[1] not in beats: sys.exit(f"unknown time {v!r}; beats are {list(beats)}")
    return beats[m[1]] + float((m[2] or "0").replace(" ", ""))


def build(R, base, var):
    n = int(R["duration"] * SR); beats = R.get("beats", {}); stems = {}
    for i, L in enumerate(R["layers"]):
        if L["name"] in stems: sys.exit(f"two layers are named {L['name']!r}")
        rng = np.random.default_rng([R.get("seed", 1), i, var])
        x = source(L["source"], rng, base)
        if var: x = resample(x, rng.uniform(-.7, .7))
        for o in L.get("chain", []): x = apply(x, o, rng)
        x = norm(x); m = x.shape[1]; e = min(96, m)
        x[:, -e:] *= np.linspace(1, 0, e)
        pan = np.clip(curve(L.get("pan", 0), m), -1, 1)
        x = x * np.stack([np.minimum(1, 1 - pan), np.minimum(1, 1 + pan)]) * amp(L.get("gain_db", 0) + (rng.uniform(-1, 1) if var else 0))
        al = L.get("align", "start"); off = {"start": 0, "end": m}.get(al)
        if off is None: off = max(int(smooth(x, .005).argmax()) - int(.0025 * SR), 0)
        s = int(when(L.get("at", 0), beats) * SR) - off; out = np.zeros((2, n)); a, b = max(s, 0), min(s + m, n)
        if b > a: out[:, a:b] = x[:, a - s:b - s]
        if "duck" in L:
            d = L["duck"]; t = np.arange(n) / SR - when(d["at"], beats); r = d.get("release", .3)
            out *= amp(-d.get("db", 9) * np.interp(t, [-.02, 0, r * .3, r], [0, 1, 1, 0]))
        stems[L["name"]] = out
    return stems


def master(mix, M):
    x = butter(mix, 25, "high", 2); target = M.get("target_lufs", -14); idx = 0 if M.get("measure", "momentary") == "integrated" else 1
    if M.get("drive", 1) > 1: x = np.tanh(norm(x) * M["drive"])
    if M.get("loop"):
        f = min(int(M.get("crossfade", 1) * SR), x.shape[1] // 3); r = np.sqrt(np.linspace(0, 1, f))
        head = x[:, :f] * r + x[:, -f:] * r[::-1]; x = np.concatenate([head, x[:, f:-f]], 1)
    else:
        f = min(int(.01 * SR), x.shape[1]); x[:, -f:] *= np.linspace(1, 0, f)
    ceil = amp(M.get("ceiling_db", -1)); src, gain, red = x, amp(target - loudness(x)[idx]), 0
    for _ in range(4):
        x, red = limit(src * gain, ceil * .97); gain *= amp(np.clip(target - loudness(x)[idx], -6, 3))
        if red > 9: break
    tp = true_peak(x)
    return x * min(1, ceil / tp), float(red)


def render(a):
    rp = Path(a.recipe); R = json.loads(rp.read_text()); out = Path(a.out); (out / "stems").mkdir(parents=True, exist_ok=True)
    M = R.get("master", {}); stems = build(R, rp.parent, 0); mix = sum(stems.values())
    if np.abs(mix).max() < 1e-6: sys.exit("the mix is silent; check layer times and duration")
    x, red = master(mix, M); save(out / "mix.wav", x)
    for k, s in stems.items(): save(out / "stems" / (re.sub(r"[^\w-]", "_", k) + ".wav"), s / max(1, np.abs(mix).max()))
    ff("-i", out / "mix.wav", "-b:a", "256k", out / "mix.mp3")
    ff("-i", out / "mix.wav", "-c:a", "libvorbis", "-q:a", 6, out / "mix.ogg")
    ff("-i", out / "mix.wav", "-lavfi", "showspectrumpic=s=1200x500:mode=combined:scale=log:fscale=log", "-frames:v", 1, out / "spectrogram.png")
    for v in range(1, R.get("variations", 0) + 1):
        y, _ = master(sum(build(R, rp.parent, v).values()), M); save(out / f"variation_{v}.wav", y)
        ff("-i", out / f"variation_{v}.wav", "-c:a", "libvorbis", "-q:a", 6, out / f"variation_{v}.ogg")
    I, Mo = loudness(x); tp = float(db(true_peak(x))); got = I if M.get("measure") == "integrated" else Mo; checks = []
    chk = lambda name, ok, detail: checks.append({"check": name, "pass": bool(ok), "detail": detail})
    tgt = M.get("target_lufs", -14)
    chk("loudness on target", abs(got - tgt) <= 1, f"{got:.1f} LUFS, target {tgt}")
    chk("true peak under ceiling", tp <= M.get("ceiling_db", -1) + .1, f"{tp:.2f} dBTP")
    chk("limiter not crushing", red <= 6, f"{red:.1f} dB at most")
    mono = float(db(np.sqrt((x.mean(0) ** 2).mean())) - db(np.sqrt((x ** 2).mean())))
    chk("survives mono", mono > -4, f"{mono:.1f} dB change")
    if not M.get("loop"):
        end = float(db(smooth(x, .02)[-int(.03 * SR):].max() / max(smooth(x, .02).max(), 1e-9)))
        chk("tail finishes", end < -35, f"{end:.0f} dB relative to peak at the end")
        for b, t in R.get("beats", {}).items():
            ms, rise = onset(x, t); ok = ms is not None and abs(ms) <= 20 and rise > 3
            chk(f"beat {b} on time", ok, f"steepest rise {ms} ms from {t}s, {rise:.0f} dB")
    for k, s in stems.items():
        es, em = smooth(s, .05), smooth(mix, .05); i = int(es.argmax())
        full = float(db(es[i]) - db(em[i])); chk(f"layer {k} audible", full > -26, f"{full:.0f} dB vs mix at its loudest")
    rep = {"name": R.get("name"), "duration": round(x.shape[1] / SR, 3), "integrated_lufs": round(I, 2), "max_momentary_lufs": round(Mo, 2),
           "true_peak_db": round(tp, 2), "energy_percent": bands(x), "layers": len(stems), "checks": checks}
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    print({k: v for k, v in rep.items() if k != "checks"}); print(f"checks passed: {sum(c['pass'] for c in checks)}/{len(checks)}")
    for c in checks:
        if not c["pass"]: print("  FIX?", c["check"], "-", c["detail"])


# ---------- video and library ----------
def probe(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate:format=duration", "-of", "json", str(p)], capture_output=True)
    d = json.loads(r.stdout or "{}")
    if not d.get("streams"): sys.exit(f"no video stream in {p}")
    a, b = map(int, d["streams"][0]["avg_frame_rate"].split("/")); return a / max(b, 1), float(d["format"]["duration"])


def study(a):
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); fps, dur = probe(a.video); t0 = a.start; t1 = min(a.end or dur, dur)
    rate = fps if a.end else min(fps, max(4, min(12, 120 / dur))); cols, rows = 6, 5
    print(f"{fps:.3f} fps, {dur:.3f}s. Sheets run {t0:.3f}-{t1:.3f}s, {cols} per row, left to right, one frame every {1/rate:.4f}s")
    tag = f"sheet_{t0:.2f}-{t1:.2f}".replace(".", "_")
    ff("-ss", t0, "-t", t1 - t0, "-i", a.video, "-vf", f"fps={rate}:round=down,scale=320:-2,tile={cols}x{rows}:padding=4", out / f"{tag}_%02d.jpg")
    for i, f in enumerate(sorted(out.glob(tag + "_*.jpg"))):
        print(f, "| rows start at", [round(t0 + (i * rows + r) * cols / rate, 3) for r in range(rows) if t0 + (i * rows + r) * cols / rate < t1])
    v = np.frombuffer(ff("-i", a.video, "-vf", f"fps={fps},scale=64:36,format=gray", "-f", "rawvideo", "-"), np.uint8).reshape(-1, 36, 64).astype(float)
    m = np.r_[0, np.abs(np.diff(v, axis=0)).mean((1, 2))]; j = np.r_[0, np.diff(m)]; b = np.r_[0, np.diff(v.mean((1, 2)))]
    thr = max(j.mean() + 2 * j.std(), 1); picks = []
    for i in np.argsort(-j):
        if j[i] < thr or len(picks) >= 20: break
        if all(abs(i - p) > .12 * fps for p in picks): picks.append(int(i))
    print("candidate moments (hints, check them on the sheets):")
    for i in sorted(picks): print(f"  {i / fps:.3f}s  frame {i}  motion {m[i]:.1f}  brightness {b[i]:+.1f}")


def library(a):
    for p in sorted(Path(a.folder).rglob("*")):
        if p.suffix.lower() not in {".wav", ".mp3", ".ogg", ".flac", ".aif", ".aiff", ".m4a"}: continue
        x = load(p)
        if x.shape[1] < 100: continue
        print(json.dumps({"file": str(p), "dur": round(x.shape[1] / SR, 2), "peak_at": round(int(smooth(x, .005).argmax()) / SR, 3),
                          "momentary_lufs": round(loudness(x)[1], 1), "energy_percent": bands(x)}))


# Real CC0 recordings, pinned to one commit so results never change underneath a recipe.
PACK = "https://raw.githubusercontent.com/zhuxu317/game-sfx-skill/7da7706b1afaed7a0620878203c302c022c3be18/"


def fetch(path):
    try:
        with urllib.request.urlopen(PACK + urllib.parse.quote(path), timeout=30) as r: return r.read()
    except OSError as e:
        sys.exit(f"could not download recordings ({e}). Without network access, ask the user for recordings instead.")


def find(a):
    rows = [r for r in csv.DictReader(io.StringIO(fetch("catalog.csv").decode("utf-8-sig"))) if r["license"] == "CC0-1.0"]
    hits = []
    for r in rows:
        name, text = r["event_id"].lower(), " ".join([r["event_id"], r["tags"], r["original"]]).lower()
        score = sum(2 * (w in name) + (w in text) for w in map(str.lower, a.words))
        if score: hits.append((score, r))
    hits = [r for _, r in sorted(hits, key=lambda h: (-h[0], h[1]["path"]))][:a.max]
    if not hits: print("nothing found; try simpler or related words (cup -> plate, glass, dish)")
    for r in hits: print(f"{Path(r['path']).name}  {float(r['duration_s']):.2f}s  by {r['authors']}  ({r['original'][:60]})")
    if not a.get or not hits: return
    out = Path(a.get); out.mkdir(parents=True, exist_ok=True); log = out / "SOURCES.csv"
    known = {r["file"] for r in csv.DictReader(log.open(encoding="utf-8"))} if log.exists() else set()
    with log.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if not known and not log.stat().st_size: w.writerow(["file", "author", "licence", "source"])
        for r in hits:
            n = Path(r["path"]).name
            if n in known and (out / n).exists(): continue
            data = fetch(r["path"])
            if hashlib.sha256(data).hexdigest() != r["sha256"]: sys.exit(f"{n} does not match the catalogue; not saved")
            (out / n).write_bytes(data)
            if n not in known: w.writerow([n, r["authors"], r["license"], r["source_pages"]])
    print(f"saved to {out}, sources in {log}")


def mux(a):
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); w = out / "with_sound.mp4"; _, dur = probe(a.video)
    ff("-i", a.video, "-i", a.audio, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-crf", 18, "-pix_fmt", "yuv420p", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
       "-af", "apad", "-t", dur, "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", w)
    ff("-i", w, "-filter_complex", "[0:v]split[a][b];[0:a]asplit[c][d];[c]volume=0[m];[a][m][b][d]concat=n=2:v=1:a=1[v][s]", "-map", "[v]", "-map", "[s]",
       "-crf", 18, "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out / "before_after.mp4")
    print(w, out / "before_after.mp4")


if __name__ == "__main__":
    P = argparse.ArgumentParser(description=__doc__); S = P.add_subparsers(required=True)
    p = S.add_parser("study"); p.add_argument("video"); p.add_argument("--out", default="work"); p.add_argument("--from", dest="start", type=float, default=0); p.add_argument("--to", dest="end", type=float); p.set_defaults(f=study)
    p = S.add_parser("render"); p.add_argument("recipe"); p.add_argument("--out", default="out"); p.set_defaults(f=render)
    p = S.add_parser("library"); p.add_argument("folder"); p.set_defaults(f=library)
    p = S.add_parser("find"); p.add_argument("words", nargs="+"); p.add_argument("--get"); p.add_argument("--max", type=int, default=15); p.set_defaults(f=find)
    p = S.add_parser("mux"); p.add_argument("video"); p.add_argument("audio"); p.add_argument("--out", default="out"); p.set_defaults(f=mux)
    a = P.parse_args(); a.f(a)
