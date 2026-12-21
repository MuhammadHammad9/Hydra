import React, {createContext, useContext} from "react";
import {Audio} from "@remotion/media";
import {
  AbsoluteFill,
  Easing,
  interpolate,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {BODY, C, HEAD, MONO} from "./theme";

const ease = Easing.bezier(0.65, 0, 0.35, 1);
const clamp = {extrapolateLeft: "clamp", extrapolateRight: "clamp"} as const;

/* ---------- time warp: a scene is drawn in its own "base" frames ----------
 * points are [real frame, base frame] pairs from src/timeline.json. A scene stretched
 * to fit its narration keeps every animation, slowed so key moments land on the words
 * that name them. Footage scenes use the identity [[0,0],[1,1]].                   */
type Pts = number[][];
const WarpCtx = createContext<Pts>([
  [0, 0],
  [1, 1],
]);

const lerpPts = (pts: Pts, x: number, from: 0 | 1, to: 0 | 1) => {
  for (let i = 0; i < pts.length - 1; i++) {
    const a = pts[i];
    const b = pts[i + 1];
    if (x <= b[from] || i === pts.length - 2) {
      const t = (x - a[from]) / (b[from] - a[from]);
      return a[to] + t * (b[to] - a[to]);
    }
  }
  return x;
};

export const Warp: React.FC<{points: Pts; children: React.ReactNode}> = ({points, children}) => (
  <WarpCtx.Provider value={points}>{children}</WarpCtx.Provider>
);

/** The scene's own frame (base time). Use instead of useCurrentFrame inside scenes. */
export const useFrame = () => {
  const real = useCurrentFrame();
  const pts = useContext(WarpCtx);
  return Math.max(0, lerpPts(pts, real, 0, 1));
};

/** Convert a base frame of the current scene to a real frame. */
export const useToReal = () => {
  const pts = useContext(WarpCtx);
  return (base: number) => Math.round(lerpPts(pts, base, 1, 0));
};

export const Sfx: React.FC<{name: string; at: number; volume?: number}> = ({name, at, volume = 0.5}) => {
  const toReal = useToReal();
  return (
    <Sequence from={Math.max(0, toReal(at))} durationInFrames={60} layout="none">
      <Audio src={staticFile(`sfx/${name}.wav`)} volume={volume} />
    </Sequence>
  );
};

/* ---------- backdrop ---------- */
export const Backdrop: React.FC<{tint?: string}> = ({tint = C.accent}) => {
  const f = useCurrentFrame();
  const shift = (f * 0.6) % 80;
  return (
    <AbsoluteFill style={{background: C.bg, overflow: "hidden"}}>
      <AbsoluteFill
        style={{
          backgroundImage: `linear-gradient(${C.line}55 1px, transparent 1px), linear-gradient(90deg, ${C.line}55 1px, transparent 1px)`,
          backgroundSize: "80px 80px",
          backgroundPosition: `${shift}px ${shift}px`,
          opacity: 0.55,
        }}
      />
      <AbsoluteFill
        style={{
          background: `radial-gradient(1200px 700px at ${70 + 8 * Math.sin(f / 90)}% 18%, ${tint}22, transparent 60%), radial-gradient(900px 600px at 10% 100%, #3b82f622, transparent 60%)`,
        }}
      />
      <AbsoluteFill style={{boxShadow: "inset 0 0 260px 60px #000"}} />
    </AbsoluteFill>
  );
};

/* ---------- section card ---------- */
export const Banner: React.FC<{index: string; of: number; title: string; subtitle: string}> = ({index, of, title, subtitle}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const sweep = interpolate(f, [0, 14], [0, 100], {...clamp, easing: ease});
  const sweepOut = interpolate(f, [10, 26], [0, 100], {...clamp, easing: ease});
  const words = title.split(" ");
  const longest = Math.max(...words.map((w) => w.length));
  const size = Math.min(150, Math.floor(1560 / (longest * 0.92)));
  const line = interpolate(f, [18, 44], [0, 1], {...clamp, easing: ease});
  const sub = interpolate(f, [30, 46], [0, 1], clamp);
  const idx = spring({frame: f - 8, fps, config: {damping: 200}});
  const flash = interpolate(f, [0, 9], [0.45, 0], clamp);
  const shake = interpolate(f, [0, 14], [1, 0], clamp);
  const sx = Math.sin(f * 2.7) * 14 * shake;
  const sy = Math.cos(f * 3.3) * 10 * shake;
  const streak = interpolate(f, [12, 60], [-40, 140], clamp);
  return (
    <AbsoluteFill>
      <Backdrop />
      <AbsoluteFill style={{transform: `translate(${sx}px, ${sy}px)`}}>
        {/* colour sweep */}
        <AbsoluteFill style={{background: C.accent, clipPath: `inset(0 ${100 - sweep}% 0 ${sweepOut}%)`}} />
        {/* light streak */}
        <AbsoluteFill
          style={{
            background: `linear-gradient(105deg, transparent ${streak - 12}%, #ffffff10 ${streak - 4}%, #ffffff22 ${streak}%, #ffffff10 ${streak + 4}%, transparent ${streak + 12}%)`,
          }}
        />
        <div style={{position: "absolute", left: 160, top: 110, fontFamily: MONO, fontSize: 26, color: C.muted, letterSpacing: 6, opacity: sub}}>
          {index} / {String(of).padStart(2, "0")}
        </div>
        <AbsoluteFill style={{padding: "0 160px", justifyContent: "center"}}>
          <div
            style={{
              fontFamily: HEAD,
              fontSize: 420,
              lineHeight: 0.8,
              color: "transparent",
              WebkitTextStroke: `3px ${C.accent}`,
              position: "absolute",
              right: 120,
              top: 120,
              opacity: 0.55 * idx,
              transform: `translateY(${(1 - idx) * 80}px)`,
            }}
          >
            {index}
          </div>
          <div style={{fontFamily: MONO, fontSize: 30, letterSpacing: 8, color: C.accent, opacity: sub, marginBottom: 26}}>SECTION {index}</div>
          <div style={{display: "flex", flexWrap: "wrap", gap: "0 34px", maxWidth: 1600}}>
            {words.map((w, i) => {
              const p = spring({frame: f - 12 - i * 4, fps, config: {damping: 18, mass: 0.7}});
              const dx = 14 * (1 - p);
              return (
                <div key={i} style={{overflow: "hidden", paddingBottom: 8}}>
                  <div
                    style={{
                      fontFamily: HEAD,
                      fontSize: size,
                      lineHeight: 1.02,
                      color: C.ink,
                      transform: `translateY(${(1 - p) * 110}%)`,
                      textTransform: "uppercase",
                      textShadow: `${dx}px 0 #ff2d55aa, ${-dx}px 0 #22d3eeaa`,
                    }}
                  >
                    {w}
                  </div>
                </div>
              );
            })}
          </div>
          <div style={{height: 8, width: 520 * line, background: C.accent, margin: "30px 0 34px", boxShadow: `0 0 30px ${C.accent}`}} />
          <div style={{fontFamily: BODY, fontSize: 46, color: C.muted, opacity: sub, maxWidth: 1300, fontWeight: 400}}>{subtitle}</div>
        </AbsoluteFill>
      </AbsoluteFill>
      <AbsoluteFill style={{background: "#fff", opacity: flash, mixBlendMode: "screen"}} />
      <Sequence durationInFrames={60} layout="none">
        <Audio src={staticFile("sfx/whoosh.wav")} volume={0.22} />
      </Sequence>
    </AbsoluteFill>
  );
};

/* ---------- caption (lower third) ---------- */
export const Caption: React.FC<{
  from: number;
  dur: number;
  kicker?: string;
  title: string;
  text?: string;
  side?: "left" | "right";
  bottom?: number;
}> = ({from, dur, kicker, title, text, side = "left", bottom = 160}) => {
  const f = useFrame() - from;
  if (f < 0 || f > dur) return null;
  const inn = interpolate(f, [0, 14], [0, 1], {...clamp, easing: ease});
  const out = interpolate(f, [dur - 12, dur], [1, 0], clamp);
  const o = Math.min(inn, out);
  return (
    <div
      style={{
        position: "absolute",
        bottom,
        [side]: 70,
        maxWidth: 860,
        background: "rgba(10,11,13,0.88)",
        borderLeft: `8px solid ${C.accent}`,
        padding: "20px 32px 22px",
        opacity: o,
        transform: `translateX(${(side === "left" ? -1 : 1) * (1 - inn) * 60}px)`,
        backdropFilter: "blur(6px)",
        boxShadow: "0 20px 60px #000a",
        zIndex: 30,
      }}
    >
      {kicker && <div style={{fontFamily: MONO, fontSize: 22, color: C.accent, letterSpacing: 4, marginBottom: 8}}>{kicker}</div>}
      <div style={{fontFamily: HEAD, fontSize: 44, color: C.ink, lineHeight: 1.08}}>{title}</div>
      {text && <div style={{fontFamily: BODY, fontSize: 28, color: "#c9cdd3", marginTop: 10, lineHeight: 1.35}}>{text}</div>}
    </div>
  );
};

/* ---------- labeled bots badge (D-023: say when bots run) ---------- */
export const BotBadge: React.FC<{count: number}> = ({count}) => {
  const f = useCurrentFrame();
  const blink = 0.45 + 0.55 * Math.abs(Math.sin(f / 9));
  return (
    <div
      style={{
        position: "absolute",
        bottom: 40,
        left: 40,
        display: "flex",
        alignItems: "center",
        gap: 12,
        background: "rgba(10,11,13,0.9)",
        border: `2px solid ${C.yellow}`,
        padding: "9px 16px",
        fontFamily: MONO,
        fontSize: 19,
        color: C.yellow,
        letterSpacing: 1.5,
        zIndex: 50,
      }}
    >
      <div style={{width: 12, height: 12, borderRadius: 6, background: C.yellow, opacity: blink}} />
      BOTS RUNNING · {count} labeled BOT-crew
    </div>
  );
};

/* ---------- camera: zoom and pan over a source ---------- */
type Key = {f: number; x: number; y: number; k: number};
const CamCtx = createContext(1);
export const useCamScale = () => useContext(CamCtx);

export const camAt = (keys: Key[], f: number) => {
  if (f <= keys[0].f) return keys[0];
  for (let i = 0; i < keys.length - 1; i++) {
    const a = keys[i];
    const b = keys[i + 1];
    if (f <= b.f) {
      const t = interpolate(f, [a.f, b.f], [0, 1], {...clamp, easing: ease});
      return {f, x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, k: a.k + (b.k - a.k) * t};
    }
  }
  return keys[keys.length - 1];
};

export const Camera: React.FC<{
  vw: number;
  vh: number;
  srcW: number;
  srcH: number;
  keys: Key[];
  children: React.ReactNode;
  style?: React.CSSProperties;
}> = ({vw, vh, srcW, srcH, keys, children, style}) => {
  const f = useFrame();
  const c = camAt(keys, f);
  // a slow drift keeps held shots alive
  const drift = 1 + 0.012 * Math.sin(f / 70);
  const k = c.k * drift;
  return (
    <div style={{position: "relative", width: vw, height: vh, overflow: "hidden", ...style}}>
      <div
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          width: srcW,
          height: srcH,
          transformOrigin: "0 0",
          transform: `translate(${vw / 2 - c.x * k}px, ${vh / 2 - c.y * k}px) scale(${k})`,
        }}
      >
        <CamCtx.Provider value={k}>{children}</CamCtx.Provider>
      </div>
    </div>
  );
};

/* ---------- cursor with click ripples (inside a Camera) ---------- */
export type Click = {f: number; x: number; y: number; label?: string};
export type Hold = {from: number; to: number; x: number; y: number};

const CursorSvg: React.FC<{size: number; pressed: boolean}> = ({size, pressed}) => (
  <svg width={size} height={size * 1.25} viewBox="0 0 20 25" style={{transform: `scale(${pressed ? 0.86 : 1})`}}>
    <path d="M1 1 L1 20 L6 15 L9.5 23 L13 21.5 L9.5 14 L16 14 Z" fill="#fff" stroke="#000" strokeWidth="1.6" strokeLinejoin="round" />
  </svg>
);

export const ClickLayer: React.FC<{clicks: Click[]; holds?: Hold[]; start: {x: number; y: number}; sound?: boolean}> = ({
  clicks,
  holds = [],
  start,
  sound = true,
}) => {
  const f = useFrame();
  const k = useCamScale();
  const inv = 1 / k;
  const stops = [...clicks.map((c) => ({f: c.f, x: c.x, y: c.y})), ...holds.map((h) => ({f: h.from, x: h.x, y: h.y}))].sort((a, b) => a.f - b.f);
  let x = start.x;
  let y = start.y;
  let px = start.x;
  let py = start.y;
  for (const s of stops) {
    const t = interpolate(f, [s.f - 16, s.f], [0, 1], {...clamp, easing: ease});
    x = px + (s.x - px) * t;
    y = py + (s.y - py) * t;
    if (f < s.f) break;
    px = s.x;
    py = s.y;
  }
  const pressedClick = clicks.some((c) => f >= c.f && f < c.f + 5);
  const holding = holds.some((h) => f >= h.from && f < h.to);
  return (
    <>
      {clicks.map((c, i) => {
        const r = f - c.f;
        const ring = r >= 0 && r < 22;
        const lab = c.label && r > -6 && r < 46;
        const lo = interpolate(r, [-6, 2, 36, 46], [0, 1, 1, 0], clamp);
        return (
          <React.Fragment key={i}>
            {ring && (
              <>
                <div
                  style={{
                    position: "absolute",
                    left: c.x,
                    top: c.y,
                    width: 120 * inv,
                    height: 120 * inv,
                    marginLeft: -60 * inv,
                    marginTop: -60 * inv,
                    borderRadius: "50%",
                    border: `${5 * inv}px solid ${C.accent}`,
                    transform: `scale(${interpolate(r, [0, 22], [0.2, 1.3])})`,
                    opacity: interpolate(r, [0, 22], [1, 0]),
                  }}
                />
                <div
                  style={{
                    position: "absolute",
                    left: c.x,
                    top: c.y,
                    width: 40 * inv,
                    height: 40 * inv,
                    marginLeft: -20 * inv,
                    marginTop: -20 * inv,
                    borderRadius: "50%",
                    background: C.accent,
                    opacity: interpolate(r, [0, 10], [0.55, 0], clamp),
                  }}
                />
              </>
            )}
            {lab && (
              <div
                style={{
                  position: "absolute",
                  left: c.x + 26 * inv,
                  top: c.y + 34 * inv,
                  fontFamily: MONO,
                  fontWeight: 700,
                  fontSize: 22 * inv,
                  padding: `${8 * inv}px ${14 * inv}px`,
                  background: C.accent,
                  color: "#160600",
                  whiteSpace: "nowrap",
                  opacity: lo,
                  boxShadow: `0 ${8 * inv}px ${24 * inv}px #0008`,
                }}
              >
                CLICK · {c.label}
              </div>
            )}
            {sound && <Sfx name="mouse-click" at={c.f} volume={0.55} />}
          </React.Fragment>
        );
      })}
      {holds.map((h, i) =>
        f >= h.from && f < h.to ? (
          <div
            key={"h" + i}
            style={{
              position: "absolute",
              left: h.x,
              top: h.y,
              width: 150 * inv,
              height: 150 * inv,
              marginLeft: -75 * inv,
              marginTop: -75 * inv,
              borderRadius: "50%",
              border: `${4 * inv}px solid ${C.yellow}`,
              opacity: 0.5 + 0.5 * Math.abs(Math.sin((f - h.from) / 5)),
              transform: `scale(${0.8 + 0.2 * Math.abs(Math.sin((f - h.from) / 5))})`,
            }}
          />
        ) : null,
      )}
      <div style={{position: "absolute", left: x - 3 * inv, top: y - 2 * inv, transformOrigin: "0 0", transform: `scale(${inv})`, filter: "drop-shadow(0 4px 8px #000a)"}}>
        <CursorSvg size={38} pressed={pressedClick || holding} />
      </div>
    </>
  );
};

/* ---------- phone frame ---------- */
export const PhoneFrame: React.FC<{w: number; h: number; children: React.ReactNode; style?: React.CSSProperties}> = ({w, h, children, style}) => (
  <div
    style={{
      width: w + 36,
      height: h + 36,
      borderRadius: 64,
      background: "linear-gradient(145deg,#2b2f36,#0d0e11)",
      padding: 18,
      boxShadow: "0 40px 120px #000c, inset 0 0 0 2px #3a3f48",
      position: "relative",
      ...style,
    }}
  >
    <div style={{width: w, height: h, borderRadius: 48, overflow: "hidden", position: "relative", background: "#000"}}>{children}</div>
    <div style={{position: "absolute", top: 30, left: "50%", width: 120, height: 32, marginLeft: -60, borderRadius: 16, background: "#000"}} />
  </div>
);

/* ---------- browser frame ---------- */
export const BrowserFrame: React.FC<{w: number; h: number; url: string; children: React.ReactNode; style?: React.CSSProperties}> = ({w, h, url, children, style}) => (
  <div style={{width: w, borderRadius: 16, overflow: "hidden", boxShadow: "0 40px 120px #000c", border: `1px solid ${C.line}`, ...style}}>
    <div style={{height: 52, background: "#1d2026", display: "flex", alignItems: "center", gap: 10, padding: "0 20px"}}>
      {["#ff5f57", "#febc2e", "#28c840"].map((c) => (
        <div key={c} style={{width: 14, height: 14, borderRadius: 7, background: c}} />
      ))}
      <div style={{marginLeft: 18, flex: 1, height: 32, borderRadius: 8, background: "#0f1115", color: C.muted, fontFamily: MONO, fontSize: 17, display: "flex", alignItems: "center", padding: "0 14px"}}>
        {url}
      </div>
    </div>
    <div style={{width: w, height: h, position: "relative", overflow: "hidden", background: "#000"}}>{children}</div>
  </div>
);

/* ---------- terminal ---------- */
export type TLine = {at: number; text: string; cmd?: boolean; color?: string; bold?: boolean};
export const Terminal: React.FC<{title: string; lines: TLine[]; w: number; h: number; fontSize?: number; style?: React.CSSProperties}> = ({
  title,
  lines,
  w,
  h,
  fontSize = 24,
  style,
}) => {
  const f = useFrame();
  const shown = lines.filter((l) => f >= l.at);
  const lh = fontSize * 1.45;
  const maxLines = Math.floor((h - 90) / lh);
  const visible = shown.slice(-maxLines);
  return (
    <div style={{width: w, height: h, background: "#0c0e12f2", borderRadius: 16, border: `1px solid ${C.line}`, boxShadow: "0 40px 120px #000c", overflow: "hidden", ...style}}>
      <div style={{height: 50, background: "#181b21", display: "flex", alignItems: "center", padding: "0 20px", gap: 10}}>
        {["#ff5f57", "#febc2e", "#28c840"].map((c) => (
          <div key={c} style={{width: 13, height: 13, borderRadius: 7, background: c}} />
        ))}
        <div style={{marginLeft: 16, fontFamily: MONO, fontSize: 18, color: C.muted}}>{title}</div>
      </div>
      <div style={{padding: "18px 26px", fontFamily: MONO, fontSize, lineHeight: `${lh}px`}}>
        {visible.map((l, i) => {
          const isLast = i === visible.length - 1;
          let text = l.text;
          if (l.cmd) {
            const n = Math.floor((f - l.at) * 1.6);
            text = l.text.slice(0, n);
          }
          const typing = l.cmd && text.length < l.text.length;
          return (
            <div key={i} style={{color: l.color ?? (l.cmd ? C.ink : "#aab1bb"), fontWeight: l.bold ? 700 : 400, whiteSpace: "pre-wrap", wordBreak: "break-all"}}>
              {l.cmd && <span style={{color: C.green}}>$ </span>}
              {text}
              {(typing || (isLast && l.cmd)) && (
                <span style={{display: "inline-block", width: fontSize * 0.55, height: fontSize, background: C.ink, marginLeft: 2, verticalAlign: "-3px", opacity: Math.floor(f / 8) % 2 ? 1 : 0.2}} />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* ---------- small helpers ---------- */
export const Fade: React.FC<{from: number; dur?: number; children: React.ReactNode; y?: number; style?: React.CSSProperties}> = ({from, dur = 16, children, y = 30, style}) => {
  const f = useFrame();
  const p = interpolate(f, [from, from + dur], [0, 1], {...clamp, easing: ease});
  return <div style={{opacity: p, transform: `translateY(${(1 - p) * y}px)`, ...style}}>{children}</div>;
};

export const Count: React.FC<{from: number; to: number; dur?: number; decimals?: number; prefix?: string; suffix?: string}> = ({
  from,
  to,
  dur = 40,
  decimals = 0,
  prefix = "",
  suffix = "",
}) => {
  const f = useFrame();
  const v = interpolate(f, [from, from + dur], [0, to], {...clamp, easing: Easing.out(Easing.cubic)});
  return (
    <>
      {prefix}
      {v.toLocaleString("en-US", {minimumFractionDigits: decimals, maximumFractionDigits: decimals})}
      {suffix}
    </>
  );
};

export const Kicker: React.FC<{children: React.ReactNode; color?: string}> = ({children, color = C.accent}) => (
  <div style={{fontFamily: MONO, fontSize: 26, letterSpacing: 6, color, textTransform: "uppercase"}}>{children}</div>
);

/* ---------- global overlays ---------- */
type Word = {w: string; t0: number; t1: number};

const chunkWords = (words: Word[]) => {
  const chunks: Word[][] = [];
  let cur: Word[] = [];
  words.forEach((w, i) => {
    const prev = words[i - 1];
    if (cur.length && prev && w.t0 - prev.t1 > 0.6) {
      chunks.push(cur);
      cur = [];
    }
    cur.push(w);
    const punct = /[.,?!:;]$/.test(w.w);
    if ((punct && cur.length >= 3) || cur.length >= 7 || /[.?!]$/.test(w.w)) {
      chunks.push(cur);
      cur = [];
    }
  });
  if (cur.length) chunks.push(cur);
  return chunks;
};

export const Subtitles: React.FC<{words: Word[]}> = ({words}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps;
  const chunks = React.useMemo(() => chunkWords(words), [words]);
  const idx = chunks.findIndex((c, i) => {
    const start = c[0].t0 - 0.08;
    const next = chunks[i + 1];
    const end = Math.min(c[c.length - 1].t1 + 0.5, next ? next[0].t0 - 0.08 : Infinity);
    return t >= start && t < end;
  });
  if (idx < 0) return null;
  const c = chunks[idx];
  const age = t - (c[0].t0 - 0.08);
  const o = Math.min(1, age / 0.12);
  return (
    <div style={{position: "absolute", left: 0, right: 0, bottom: 44, display: "flex", justifyContent: "center", zIndex: 60, pointerEvents: "none"}}>
      <div
        style={{
          maxWidth: 1000,
          textAlign: "center",
          background: "rgba(8,9,11,0.80)",
          border: "1px solid #ffffff14",
          borderRadius: 14,
          padding: "12px 28px 14px",
          fontFamily: BODY,
          fontWeight: 600,
          fontSize: 36,
          lineHeight: 1.3,
          opacity: o,
          transform: `translateY(${(1 - o) * 10}px)`,
          boxShadow: "0 12px 40px #0009",
        }}
      >
        {c.map((w, i) => {
          const said = t >= w.t0;
          const now = t >= w.t0 && t < w.t1 + 0.05;
          return (
            <span key={i} style={{color: now ? C.accent : said ? C.ink : "#8b919a"}}>
              {w.w}
              {i < c.length - 1 ? " " : ""}
            </span>
          );
        })}
      </div>
    </div>
  );
};

export const Grain: React.FC = () => {
  const f = useCurrentFrame();
  // pseudo-random offset per frame, deterministic
  const r = (n: number) => ((Math.sin(n * 12.9898) * 43758.5453) % 1 + 1) % 1;
  return (
    <AbsoluteFill
      style={{
        backgroundImage: `url(${staticFile("img/grain.png")})`,
        backgroundPosition: `${Math.floor(r(f) * 256)}px ${Math.floor(r(f + 7) * 256)}px`,
        opacity: 0.07,
        mixBlendMode: "overlay",
        pointerEvents: "none",
        zIndex: 90,
      }}
    />
  );
};

export const ProgressBar: React.FC<{total: number; marks: number[]; hideBefore: number; hideAfter: number}> = ({total, marks, hideBefore, hideAfter}) => {
  const f = useCurrentFrame();
  const o = interpolate(f, [hideBefore, hideBefore + 15, hideAfter - 15, hideAfter], [0, 1, 1, 0], clamp);
  return (
    <div style={{position: "absolute", left: 0, right: 0, bottom: 0, height: 6, background: "#ffffff14", opacity: o, zIndex: 80}}>
      <div style={{height: "100%", width: `${(f / total) * 100}%`, background: C.accent, boxShadow: `0 0 12px ${C.accent}`}} />
      {marks.map((m) => (
        <div key={m} style={{position: "absolute", left: `${(m / total) * 100}%`, top: 0, width: 3, height: 6, background: "#0a0b0d"}} />
      ))}
    </div>
  );
};
