"""Build the soundtrack for the demo video.

1. Voice: each narration line in ../narration.json is spoken with a Microsoft neural voice
   (edge-tts) and cached in public/voice/ with its word timings.
2. Timeline: scene lengths follow the voice; every section card starts on a musical bar.
   Written to src/timeline.json, which Root.tsx reads.
3. Score: an original track at 120 BPM (A minor) composed to that timeline: pads, bass,
   drums, arpeggio, risers into each section card and an impact on it.
4. Mix: the voice over the score, with the score ducked under speech.
   Written to public/audio/soundtrack.wav.

Run with a Python that has edge-tts, numpy and scipy (see requirements-audio.txt):
    python scripts/build_audio.py
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

import edge_tts
import numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
SR = 48000
BPM = 120
BEAT = 60 / BPM  # 0.5 s
BAR = 4 * BEAT  # 2 s
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
RNG = np.random.default_rng(408)


# ----------------------------------------------------------------- voice
def norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


async def _speak(text: str, voice: str, rate: str, mp3: Path) -> list[dict]:
    try:
        com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    except TypeError:
        com = edge_tts.Communicate(text, voice, rate=rate)
    words = []
    with open(mp3, "wb") as fh:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                fh.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append(
                    {
                        "w": chunk["text"],
                        "t0": chunk["offset"] / 1e7,
                        "t1": (chunk["offset"] + chunk["duration"]) / 1e7,
                    }
                )
    return words


def decode(path: Path) -> np.ndarray:
    raw = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        check=True,
        capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


MERGE = [(("kube", "control"), "kubectl"), (("p", "ninetyfive"), "p95")]


def align(text: str, tokens: list[dict]) -> list[dict]:
    """Give each spoken token the original word (with punctuation) it belongs to."""
    orig = text.split()
    out: list[dict] = []
    last = -1  # index of the written word the previous token used
    for tok in tokens:
        nt = norm(tok["w"])
        if not nt:
            continue
        hit = None
        for q in range(last + 1, min(len(orig), last + 5)):
            no = norm(orig[q])
            if no == nt or no.startswith(nt) or nt.startswith(no):
                hit = q
                break
        if hit is None and last >= 0 and nt in norm(orig[last]):
            out[-1]["t1"] = tok["t1"]  # second token of one written word
            continue
        if hit is None:
            hit = min(last + 1, len(orig) - 1)
        out.append({"w": orig[hit], "t0": tok["t0"], "t1": tok["t1"], "i": hit})
        last = hit
    # merge words that are spelt differently on screen
    merged: list[dict] = []
    i = 0
    while i < len(out):
        done = False
        for seq, show in MERGE:
            n = len(seq)
            if [norm(w["w"]) for w in out[i : i + n]] == list(seq):
                tail = re.sub(r"[A-Za-z0-9-]", "", out[i + n - 1]["w"])
                merged.append({"w": show + tail, "t0": out[i]["t0"], "t1": out[i + n - 1]["t1"]})
                i += n
                done = True
                break
        if not done:
            merged.append(out[i])
            i += 1
    for w in merged:
        w.pop("i", None)
    return merged


def voice_clip(text: str, voice: str, rate: str) -> tuple[Path, list[dict], float]:
    key = hashlib.sha1(f"{voice}|{rate}|{text}".encode()).hexdigest()[:12]
    vdir = ROOT / "public" / "voice"
    vdir.mkdir(parents=True, exist_ok=True)
    mp3 = vdir / f"{key}.mp3"
    meta = vdir / f"{key}.json"
    if not (mp3.exists() and meta.exists()):
        tokens = asyncio.run(_speak(text, voice, rate, mp3))
        meta.write_text(json.dumps(tokens))
    tokens = json.loads(meta.read_text())
    audio = decode(mp3)
    return mp3, align(text, tokens), len(audio) / SR


# ----------------------------------------------------------------- timeline
def ceil_to(x: int, m: int) -> int:
    return int(math.ceil(x / m) * m)


def build_timeline(cfg: dict) -> dict:
    fps, T, BAN = cfg["fps"], cfg["transition"], cfg["banner"]
    bar_f = int(BAR * fps)
    beat_f = int(BEAT * fps)
    items = []
    for s in cfg["scenes"]:
        if "banner" in s:
            items.append({"id": s["id"], "kind": "banner", "dur": BAN, "banner": s["banner"]})
            continue
        clips = []
        for c in s["clips"]:
            mp3, words, length = voice_clip(c["text"], cfg["voice"], cfg["rate"])
            clips.append({"at": c["at"], "file": mp3.name, "words": words, "len": length})
        for a, b in zip(clips, clips[1:]):
            if a["at"] + a["len"] > b["at"] + 0.05:
                print(
                    f"  ! {s['id']}: line at {a['at']} s runs "
                    f"{a['at'] + a['len'] - b['at']:.2f} s into the next"
                )
        end = max(c["at"] + c["len"] for c in clips)
        need = math.ceil((end + cfg["tail"]) * fps)
        dur = max(s["base"], need)
        if "max" in s and dur > s["max"]:
            print(f"  ! {s['id']}: voice needs {need} frames, footage allows {s['max']}")
            dur = s["max"]
        items.append(
            {
                "id": s["id"],
                "kind": "scene",
                "base": s["base"],
                "dur": ceil_to(dur, beat_f),
                "scale": s["scale"],
                "clips": clips,
                "anchors": s.get("anchors", []),
                "max": s.get("max"),
            }
        )
    # every banner and the outro start on a bar
    start = 0
    for i, it in enumerate(items):
        it["start"] = start
        nxt = items[i + 1] if i + 1 < len(items) else None
        if nxt and (nxt["kind"] == "banner" or nxt["id"] == "outro"):
            gap = (start + it["dur"] - T) % bar_f
            if gap:
                it["dur"] += bar_f - gap
        start = start + it["dur"] - T
    total = items[-1]["start"] + items[-1]["dur"]
    # time warp for scalable scenes: [real frame, base frame] pairs
    for it in items:
        if it["kind"] != "scene":
            continue
        if not it["scale"]:
            it["warp"] = [[0, 0], [1, 1]]
            continue
        flat = [(c["at"], w) for c in it["clips"] for w in c["words"]]
        pts = [[0, 0]]
        pos = 0
        for base_f, word in it["anchors"]:
            t = norm(word)
            hit = None
            for j in range(pos, len(flat)):
                wn = norm(flat[j][1]["w"])
                if wn == t or wn.startswith(t) or (len(wn) >= 4 and t.startswith(wn)):
                    hit = j
                    break
            if hit is None:
                print(f"  ! {it['id']}: anchor word '{word}' not found")
                continue
            pos = hit + 1
            real = round((flat[hit][0] + flat[hit][1]["t0"]) * fps)
            if (
                real <= pts[-1][0]
                or base_f <= pts[-1][1]
                or real >= it["dur"]
                or base_f >= it["base"]
            ):
                print(f"  ! {it['id']}: anchor {base_f}->{word} out of order, skipped")
                continue
            pts.append([real, base_f])
        pts.append([it["dur"], it["base"]])
        it["warp"] = pts
    # absolute voice spans and words
    voice, words = [], []
    for it in items:
        for c in it.get("clips", []):
            t0 = it["start"] / fps + c["at"]
            voice.append({"file": c["file"], "t0": round(t0, 3), "t1": round(t0 + c["len"], 3)})
            for w in c["words"]:
                words.append(
                    {"w": w["w"], "t0": round(t0 + w["t0"], 3), "t1": round(t0 + w["t1"], 3)}
                )
    for it in items:
        for k in ("clips", "anchors"):
            it.pop(k, None)
    return {
        "fps": fps,
        "transition": T,
        "total": total,
        "items": items,
        "voice": voice,
        "words": words,
    }


# ----------------------------------------------------------------- synthesis helpers
def midi(n: float) -> float:
    return 440.0 * 2 ** ((n - 69) / 12)


def saw(phase: np.ndarray) -> np.ndarray:
    return 2.0 * (phase - np.floor(phase + 0.5))


def lp(x: np.ndarray, fc: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, fc, "low", fs=SR, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def hp(x: np.ndarray, fc: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, fc, "high", fs=SR, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def bp(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    sos = signal.butter(2, [lo, hi], "band", fs=SR, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def add(bus: np.ndarray, x: np.ndarray, t: float, pan: float = 0.0, gain: float = 1.0) -> None:
    """Add mono or stereo x into stereo bus at time t (s)."""
    i = int(round(t * SR))
    if i >= len(bus) or i + len(x) <= 0:
        return
    if x.ndim == 1:
        lg = math.cos((pan + 1) * math.pi / 4) * math.sqrt(2)
        rg = math.sin((pan + 1) * math.pi / 4) * math.sqrt(2)
        x = np.stack([x * lg, x * rg], axis=1)
    j = min(len(bus), i + len(x))
    s0 = max(0, -i)
    bus[max(i, 0) : j] += gain * x[s0 : j - i]


def reverb_ir(seconds: float, decay: float) -> np.ndarray:
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = RNG.standard_normal((n, 2)) * np.exp(-t / decay)[:, None]
    ir = lp(ir, 6000)
    return ir / np.sqrt(np.sum(ir**2, axis=0))


def convolve(x: np.ndarray, ir: np.ndarray) -> np.ndarray:
    out = np.zeros_like(x)
    for ch in range(2):
        out[:, ch] = signal.fftconvolve(x[:, ch], ir[:, ch])[: len(x)]
    return out


# chord progression (A minor): Am, F, C, G
CHORDS = [[57, 60, 64, 69], [53, 57, 60, 65], [55, 60, 64, 67], [55, 59, 62, 67]]
ROOTS = [33, 29, 36, 31]


def kick() -> np.ndarray:
    t = np.arange(int(0.45 * SR)) / SR
    f = 44 + 110 * np.exp(-t / 0.028)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.2)
    click = hp(RNG.standard_normal(len(t)), 2500) * np.exp(-t / 0.002) * 0.4
    return np.tanh(1.6 * (body + click)) * 0.9


def clap() -> np.ndarray:
    t = np.arange(int(0.4 * SR)) / SR
    env = np.zeros_like(t)
    for d in (0, 0.009, 0.018):
        m = t >= d
        env[m] += np.exp(-(t[m] - d) / 0.006)
    env += 0.5 * np.exp(-t / 0.13) * (t > 0.02)
    return bp(RNG.standard_normal(len(t)), 900, 3800) * env * 0.8


def hat(open_: bool = False) -> np.ndarray:
    n = int((0.35 if open_ else 0.06) * SR)
    t = np.arange(n) / SR
    return hp(RNG.standard_normal(n), 7500) * np.exp(-t / (0.12 if open_ else 0.018)) * 0.35


def pad_bar(chord: list[int], length: float, bright: float) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for note in chord:
        f = midi(note)
        for ch, dets in enumerate(([-9, 0, 7], [-6, 3, 10])):
            for c in dets:
                ph = f * 2 ** (c / 1200) * t + RNG.random()
                out[:, ch] += saw(ph)
    out = lp(out, 900 + 1800 * bright, order=2)
    env = np.minimum(1, t / 0.35) * np.clip((length - t) / 0.55, 0, 1)
    return out * env[:, None] / (len(chord) * 3)


def pluck(note: int, length: float = 0.22) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n) / SR
    f = midi(note)
    x = 0.6 * saw(f * t) + 0.4 * np.sign(np.sin(2 * np.pi * f * t))
    return lp(x * np.exp(-t / 0.08), 2600)


def bass_note(note: int, length: float) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n) / SR
    f = midi(note)
    x = np.sin(2 * np.pi * f * t) + 0.35 * lp(saw(f * t), 260)
    env = np.minimum(1, t / 0.006) * np.exp(-t / max(0.12, length * 0.7))
    return np.tanh(1.4 * x * env) * 0.8


def riser(seconds: float) -> np.ndarray:
    n = int(seconds * SR)
    t = np.arange(n) / SR
    noise = RNG.standard_normal(n)
    out = np.zeros(n)
    slices = 16
    for k in range(slices):
        lo = 300 * (24 ** (k / slices))
        band = bp(noise, lo, min(lo * 2.2, 20000))
        w = np.clip(1 - np.abs(t / seconds * slices - k - 0.5) / 1.2, 0, 1)
        out += band * w
    sweep = np.sin(2 * np.pi * np.cumsum(180 * (7 ** (t / seconds))) / SR) * 0.25
    return (out * 0.6 + sweep) * (t / seconds) ** 2


def impact() -> np.ndarray:
    n = int(2.2 * SR)
    t = np.arange(n) / SR
    f = 30 + 45 * np.exp(-t / 0.12)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.55)
    crash = hp(RNG.standard_normal(n), 3500) * np.exp(-t / 0.7) * 0.35
    return np.tanh(1.3 * boom) * 0.9 + crash


# ----------------------------------------------------------------- score
ENERGY = {
    "intro": 1,
    "idea": 2,
    "architecture": 2,
    "block": 2,
    "tapsequence": 2,
    "iac": 2,
    "join": 3,
    "admin": 3,
    "battle": 4,
    "results": 3,
    "save": 2,
    "tuning": 3,
    "finale": 3,
    "loopsdiagram": 2,
    "healing": 2,
    "healingdetail": 2,
    "monitoring": 2,
    "security": 3,
    "quality": 2,
    "cost": 2,
    "outro": 3,
}


def compose(tl: dict) -> np.ndarray:
    fps = tl["fps"]
    total_s = tl["total"] / fps
    n = int((total_s + 3) * SR)
    drums = np.zeros((n, 2))
    music = np.zeros((n, 2))  # side-chained bus: pad, bass, arp
    send = np.zeros((n, 2))  # reverb send
    fx = np.zeros((n, 2))

    # which section plays at time t; scene starts include transitions
    spans = []
    for it in tl["items"]:
        a = it["start"] / fps
        spans.append((a, a + it["dur"] / fps, it))

    def at(t: float):
        cur = spans[0][2]
        for a, _b, it in spans:
            if a <= t + 1e-6:
                cur = it
        return cur

    def energy(t: float) -> int:
        it = at(t)
        if it["kind"] == "banner":
            return 0
        if it["id"] == "outro" and t > total_s - 4.0:
            return 0
        return ENERGY.get(it["id"], 2)

    K, CL, H, HO = kick(), clap(), hat(), hat(True)
    kicks = []
    nbars = int(math.ceil(total_s / BAR))
    for b in range(nbars):
        tb = b * BAR
        ch = b % 4
        e_bar = energy(tb + 0.01)
        bright = {0: 0.0, 1: 0.1, 2: 0.3, 3: 0.55, 4: 0.85}[e_bar]
        pad_gain = 0.55 if e_bar == 0 else 0.45
        if tb < total_s - 0.5:
            add(music, pad_bar(CHORDS[ch], BAR + 0.6, bright), tb, gain=pad_gain)
            add(send, pad_bar(CHORDS[ch], BAR + 0.6, bright), tb, gain=pad_gain * 0.25)
        for beat in range(4):
            t = tb + beat * BEAT
            if t >= total_s:
                break
            e = energy(t + 0.01)
            if e >= 2:
                add(drums, K, t, gain=0.85 if e >= 3 else 0.7)
                kicks.append(t)
            if e >= 3 and beat in (1, 3):
                add(drums, CL, t, pan=-0.05, gain=0.55)
                add(send, CL, t, gain=0.35)
            # hats
            steps = 4 if e >= 3 else 2
            for s in range(steps):
                ts = t + s * BEAT / steps
                if e == 1 and s == 0:
                    continue
                if e >= 1:
                    vel = 0.55 if (s % 2) else 0.3
                    if e >= 4 and s == 2:
                        add(drums, HO, ts, pan=0.25, gain=0.35)
                    else:
                        add(drums, H, ts, pan=0.25, gain=vel * (0.8 if e >= 2 else 0.5))
            # bass
            root = ROOTS[ch]
            if e >= 2:
                for s in range(2):
                    note = root + (12 if (beat == 3 and s == 1) else 0)
                    add(music, bass_note(note, BEAT / 2 * 0.95), t + s * BEAT / 2, gain=0.55)
            elif e == 1 and beat == 0:
                add(music, bass_note(root, BAR * 0.95), t, gain=0.35)
            # arpeggio
            if e >= 3:
                tones = [x + 12 for x in CHORDS[ch]]
                pattern = [0, 1, 2, 3, 2, 1, 3, 2] if e >= 4 else [0, 2, 1, 3]
                steps_a = 4 if e >= 4 else 2
                for s in range(steps_a):
                    idx = pattern[(beat * steps_a + s) % len(pattern)]
                    g = 0.16 if e >= 4 else 0.11
                    add(
                        music,
                        pluck(tones[idx]),
                        t + s * BEAT / steps_a,
                        pan=(-0.3 if s % 2 else 0.3),
                        gain=g,
                    )
                    add(send, pluck(tones[idx]), t + s * BEAT / steps_a, gain=g * 0.6)

    # risers into each banner and the outro; impact on them; intro hit at 1 s
    for a, _b, it in spans:
        if it["kind"] == "banner" or it["id"] == "outro":
            add(fx, riser(BAR), a - BAR, gain=0.22)
            add(fx, impact(), a, gain=0.55)
            add(send, impact(), a, gain=0.25)
    add(fx, riser(1.0), 0.0, gain=0.2)
    add(fx, impact(), 1.0, gain=0.6)
    add(send, impact(), 1.0, gain=0.3)
    add(fx, impact(), total_s - 4.0, gain=0.4)

    # side-chain the music bus to the kick
    trig = np.zeros(n)
    for t in kicks:
        trig[min(n - 1, int(t * SR))] = 1.0
    kern = np.exp(-np.arange(int(0.25 * SR)) / SR / 0.11)
    duck = 1 - 0.45 * np.clip(signal.fftconvolve(trig, kern)[:n], 0, 1)
    music *= duck[:, None]

    wet = convolve(send, reverb_ir(2.6, 0.55))
    # delay on the arpeggio lives in the send as a short echo
    echo = np.zeros_like(wet)
    d = int(0.375 * SR)
    echo[d:, 0] = wet[:-d, 1] * 0.25
    echo[d:, 1] = wet[:-d, 0] * 0.25
    mix = drums + music + fx * 0.9 + wet * 0.45 + echo
    mix = hp(mix, 28)
    # fade out the last 3 s
    end = int(total_s * SR)
    fade = np.ones(n)
    fs = int(3.0 * SR)
    fade[end - fs : end] = np.linspace(1, 0, fs) ** 2
    fade[end:] = 0
    mix *= fade[:, None]
    return np.tanh(mix * 0.9)


# ----------------------------------------------------------------- mix
def voice_track(tl: dict, n: int) -> tuple[np.ndarray, np.ndarray]:
    vdir = ROOT / "public" / "voice"
    v = np.zeros(n)
    active = np.zeros(n)
    room = reverb_ir(0.45, 0.09)[:, 0]
    for c in tl["voice"]:
        x = decode(vdir / c["file"])
        x = hp(x, 80)
        rms = np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2)) if np.any(np.abs(x) > 0.01) else 1
        x = x * (0.1 / rms)  # every line at the same level (-20 dBFS RMS)
        x = x + 0.06 * signal.fftconvolve(x, room)[: len(x)]
        i = int(c["t0"] * SR)
        j = min(n, i + len(x))
        v[i:j] += x[: j - i]
        active[i:j] = 1
    # smooth envelope for ducking: 0.12 s attack, 0.5 s release
    env = np.zeros(n)
    a = math.exp(-1 / (0.12 * SR))
    r = math.exp(-1 / (0.5 * SR))
    # run the follower on a 100 Hz grid for speed
    step = SR // 100
    grid = active[::step]
    eg = np.zeros_like(grid)
    prev = 0.0
    a100, r100 = a**step, r**step
    for k, g in enumerate(grid):
        coef = a100 if g > prev else r100
        prev = g + (prev - g) * coef
        eg[k] = prev
    env = np.interp(np.arange(n), np.arange(len(grid)) * step, eg)
    return v, env


def main() -> None:
    cfg = json.loads((ROOT / "narration.json").read_text(encoding="utf-8"))
    print("voice + timeline ...")
    tl = build_timeline(cfg)
    (ROOT / "src" / "timeline.json").write_text(json.dumps(tl, indent=1))
    print(
        f"  total {tl['total']} frames = {tl['total'] / tl['fps']:.1f} s, {len(tl['voice'])} lines"
    )
    for it in tl["items"]:
        print(
            f"  {it['id']:<13} start {it['start']:>5}  dur {it['dur']:>4}  "
            f"warp {it.get('warp', '')}"
        )
    print("score ...")
    score = compose(tl)
    n = len(score)
    v, env = voice_track(tl, n)
    music_gain = 0.36 * (1 - 0.78 * env)
    mix = score * music_gain[:, None] + np.stack([v, v], axis=1) * 1.0
    peak = np.max(np.abs(mix))
    mix = mix / peak * 0.89
    out = ROOT / "public" / "audio"
    out.mkdir(parents=True, exist_ok=True)
    wavfile.write(out / "soundtrack.wav", SR, (mix * 32767).astype(np.int16))
    wavfile.write(
        out / "score-only.wav", SR, (score / np.max(np.abs(score)) * 0.89 * 32767).astype(np.int16)
    )
    print(f"  wrote {out / 'soundtrack.wav'}")


if __name__ == "__main__":
    main()
