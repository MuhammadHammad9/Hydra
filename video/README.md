# Demo video

The demo video of Tap Storm, built with [Remotion](https://www.remotion.dev/) (React components rendered to MP4). The finished file is `video/out/tap-storm-demo.mp4` (local file, kept out of Git): about 7 minutes, with voice-over, subtitles and music.

## What is in it

| Section | Content | Source |
|---|---|---|
| Intro | Title over blurred footage of the projector | `public/rec/board.mp4` |
| 01 The idea | One tap = one request, 50 ms of CPU, the win rule | — |
| 02 Architecture | Camera over the architecture diagram, the block diagram and the life of one tap | `docs/report/figures/*.png` |
| 03 Infrastructure as code | Real `terraform apply` and `kubectl` output | `src/term.json` |
| 04 Join the game | Phone joins, lobby wall updates; admin sets bots, announces, starts | `public/rec/*.mp4`, `events.json` |
| 05 The battle | Warm-up at 2×, battle with zooms, a pod deleted mid-round, players win | recording |
| 06 Results | Result screens, S3 → Lambda → season file | recording, S3 |
| 07 Tuning the game | Rounds won by each side after tuning (D-068) | `plan.md` Measurements |
| 08 Two scaling loops | Animated chart of the 100-bot finale | `evidence/T-061-finale3.log` → `src/finale.json` |
| 09 Self-healing | Measured recovery times, time to detect and to recover | `plan.md` Measurements |
| 10 Monitoring | CloudWatch graphs and the four alarms | `docs/report/figures/aws-*.png` |
| 11 Security | The three proofs, output captured from the stack (account id masked) | `scripts/term/` |
| 12 Quality | `bash scripts/verify.sh` (334 tests) | `scripts/term/verify.txt` |
| 13 Cost and lessons | Cost estimate, teardown, the known limits (PRD 3.4) | `decision.md` |

A yellow "BOTS RUNNING" badge is on screen whenever the labeled bots play (D-023). No key, password, account id or public IP address is shown.

## Sound

- **Voice-over:** the narration in `narration.json`, spoken by a Microsoft neural voice (`en-US-AndrewNeural`, via `edge-tts`). It is a synthetic voice. To use a real recording instead, replace the files in `public/voice/` with your own takes of the same lines (same names) and run the build again; the subtitles then need new word timings.
- **Subtitles:** word by word, from the voice's word timings.
- **Music:** an original score written for this video by `scripts/build_audio.py` (120 BPM, A minor): no third-party music, so no licence or attribution is needed. Every section card starts on a bar, with a riser into it and an impact on it.
- **Mix:** the music dips under the voice.

Build the sound and the timeline (needs `ffmpeg` and the tools in `scripts/requirements-audio.txt`):

```
python scripts/build_audio.py
```

It writes `src/timeline.json` (scene lengths fitted to the voice) and `public/audio/soundtrack.wav`. Scenes without footage are re-timed so their key moments land on the words that name them (`anchors` in `narration.json`).

## Recording and building

1. Start Chrome with `--remote-debugging-port=9222`, log in to `/admin` by hand.
2. `node scripts/film.mjs <base-url> <kubeconfig>` plays a round and records three screens to `rec-raw/` (it deletes one API pod during the battle).
3. `python scripts/encode.py` turns the frames into `public/rec/{phone,board,admin}.mp4` and `events.json` (needs ffmpeg).
4. `npm install`, then `npx remotion studio` to preview or `npx remotion render TapStormDemo out/tap-storm-demo.mp4` to render.

Click times in `src/scenes.tsx` are converted from `public/rec/events.json` (seconds × 30, minus where the clip starts).
