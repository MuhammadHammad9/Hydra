"""Turn the screencast frames in rec-raw/ into constant 30 fps MP4 clips in public/rec/.

Each frame is held until the next one arrived, so the clip keeps real time.
Also writes public/rec/events.json with times relative to the start of the clips.
"""

import json
import subprocess
from pathlib import Path

RAW = Path("rec-raw")
OUT = Path("public/rec")
OUT.mkdir(parents=True, exist_ok=True)

events = json.loads((RAW / "events.json").read_text())
t0 = next(e["t"] for e in events if e["kind"] == "recording")
t_end = next(e["t"] for e in events if e["kind"] == "stopped")

for cam in ("phone", "board", "admin"):
    d = RAW / cam
    frames = json.loads((d / "frames.json").read_text())
    lines = ["ffconcat version 1.0"]
    for i, f in enumerate(frames):
        start = t0 if i == 0 else f["t"]
        nxt = frames[i + 1]["t"] if i + 1 < len(frames) else t_end
        dur = max(nxt - start, 0.001)
        lines += [f"file '{f['file']}'", f"duration {dur:.4f}"]
    lines.append(f"file '{frames[-1]['file']}'")
    (d / "list.txt").write_text("\n".join(lines), encoding="utf-8")
    out = OUT / f"{cam}.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(d / "list.txt"),
            "-vf",
            "fps=30,scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-movflags",
            "+faststart",
            str(out),
        ],
        check=True,
    )
    print(cam, out, round(t_end - t0, 1), "s")

rel = [{**e, "t": round(e["t"] - t0, 3)} for e in events if e["kind"] not in ("recording",)]
(OUT / "events.json").write_text(json.dumps(rel, indent=1))
