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

export const Sfx: React.FC<{name: string; at: number; volume?: number}> = ({name, at, volume = 0.6}) => (
  <Sequence from={Math.max(0, Math.round(at))} durationInFrames={60} layout="none">
    <Audio src={staticFile(`sfx/${name}.wav`)} volume={volume} />
  </Sequence>
);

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
          background: `radial-gradient(1200px 700px at 78% 18%, ${tint}22, transparent 60%), radial-gradient(900px 600px at 10% 100%, #3b82f622, transparent 60%)`,
        }}
      />
      <AbsoluteFill style={{boxShadow: "inset 0 0 260px 60px #000"}} />
    </AbsoluteFill>
  );
};

/* ---------- section banner ---------- */
export const Banner: React.FC<{index: string; title: string; subtitle: string}> = ({index, title, subtitle}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const sweep = interpolate(f, [0, 14], [0, 100], {...clamp, easing: ease});
  const sweepOut = interpolate(f, [10, 26], [0, 100], {...clamp, easing: ease});
  const words = title.split(" ");
  const line = interpolate(f, [18, 44], [0, 1], {...clamp, easing: ease});
  const sub = interpolate(f, [30, 46], [0, 1], clamp);
  const idx = spring({frame: f - 8, fps, config: {damping: 200}});
  return (
    <AbsoluteFill>
      <Backdrop />
      {/* colour sweep */}
      <AbsoluteFill style={{background: C.accent, clipPath: `inset(0 ${100 - sweep}% 0 ${sweepOut}%)`}} />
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
        <div style={{fontFamily: MONO, fontSize: 30, letterSpacing: 8, color: C.accent, opacity: sub, marginBottom: 26}}>
          SECTION {index}
        </div>
        <div style={{display: "flex", flexWrap: "wrap", gap: "0 34px", maxWidth: 1400}}>
          {words.map((w, i) => {
            const p = spring({frame: f - 12 - i * 4, fps, config: {damping: 18, mass: 0.7}});
            return (
              <div key={i} style={{overflow: "hidden", paddingBottom: 8}}>
                <div
                  style={{
                    fontFamily: HEAD,
                    fontSize: 150,
                    lineHeight: 1.02,
                    color: C.ink,
                    transform: `translateY(${(1 - p) * 110}%)`,
                    textTransform: "uppercase",
                  }}
                >
                  {w}
                </div>
              </div>
            );
          })}
        </div>
        <div style={{height: 8, width: 520 * line, background: C.accent, margin: "30px 0 34px"}} />
        <div style={{fontFamily: BODY, fontSize: 46, color: C.muted, opacity: sub, maxWidth: 1300, fontWeight: 400}}>
          {subtitle}
        </div>
      </AbsoluteFill>
      <Sfx name="whoosh" at={0} volume={0.45} />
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
}> = ({from, dur, kicker, title, text, side = "left", bottom = 70}) => {
  const f = useCurrentFrame() - from;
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
        maxWidth: 900,
        background: "rgba(10,11,13,0.88)",
        borderLeft: `8px solid ${C.accent}`,
        padding: "22px 34px 24px",
        opacity: o,
        transform: `translateX(${(side === "left" ? -1 : 1) * (1 - inn) * 60}px)`,
        backdropFilter: "blur(6px)",
        boxShadow: "0 20px 60px #000a",
      }}
    >
      {kicker && (
        <div style={{fontFamily: MONO, fontSize: 22, color: C.accent, letterSpacing: 4, marginBottom: 8}}>
          {kicker}
        </div>
      )}
      <div style={{fontFamily: HEAD, fontSize: 48, color: C.ink, lineHeight: 1.08}}>{title}</div>
      {text && <div style={{fontFamily: BODY, fontSize: 30, color: "#c9cdd3", marginTop: 10, lineHeight: 1.35}}>{text}</div>}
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
        top: 40,
        right: 44,
        display: "flex",
        alignItems: "center",
        gap: 14,
        background: "rgba(10,11,13,0.9)",
        border: `2px solid ${C.yellow}`,
        padding: "12px 22px",
        fontFamily: MONO,
        fontSize: 24,
        color: C.yellow,
        letterSpacing: 2,
        zIndex: 50,
      }}
    >
      <div style={{width: 14, height: 14, borderRadius: 7, background: C.yellow, opacity: blink}} />
      BOTS RUNNING · {count} × BOT-crew (labeled)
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
  const f = useCurrentFrame();
  const c = camAt(keys, f);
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
          transform: `translate(${vw / 2 - c.x * c.k}px, ${vh / 2 - c.y * c.k}px) scale(${c.k})`,
        }}
      >
        <CamCtx.Provider value={c.k}>{children}</CamCtx.Provider>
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
  const f = useCurrentFrame();
  const k = useCamScale();
  const inv = 1 / k;
  // cursor path: rest at start, glide to each click/hold point
  const stops = [
    ...clicks.map((c) => ({f: c.f, x: c.x, y: c.y})),
    ...holds.map((h) => ({f: h.from, x: h.x, y: h.y})),
  ].sort((a, b) => a.f - b.f);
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
            {sound && <Sfx name="mouse-click" at={c.f} volume={0.8} />}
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
export const BrowserFrame: React.FC<{w: number; h: number; url: string; children: React.ReactNode; style?: React.CSSProperties}> = ({
  w,
  h,
  url,
  children,
  style,
}) => (
  <div style={{width: w, borderRadius: 16, overflow: "hidden", boxShadow: "0 40px 120px #000c", border: `1px solid ${C.line}`, ...style}}>
    <div style={{height: 52, background: "#1d2026", display: "flex", alignItems: "center", gap: 10, padding: "0 20px"}}>
      {["#ff5f57", "#febc2e", "#28c840"].map((c) => (
        <div key={c} style={{width: 14, height: 14, borderRadius: 7, background: c}} />
      ))}
      <div
        style={{
          marginLeft: 18,
          flex: 1,
          height: 32,
          borderRadius: 8,
          background: "#0f1115",
          color: C.muted,
          fontFamily: MONO,
          fontSize: 17,
          display: "flex",
          alignItems: "center",
          padding: "0 14px",
        }}
      >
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
  const f = useCurrentFrame();
  const shown = lines.filter((l) => f >= l.at);
  const lh = fontSize * 1.45;
  const maxLines = Math.floor((h - 90) / lh);
  const visible = shown.slice(-maxLines);
  return (
    <div
      style={{
        width: w,
        height: h,
        background: "#0c0e12f2",
        borderRadius: 16,
        border: `1px solid ${C.line}`,
        boxShadow: "0 40px 120px #000c",
        overflow: "hidden",
        ...style,
      }}
    >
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
export const Fade: React.FC<{from: number; dur?: number; children: React.ReactNode; y?: number; style?: React.CSSProperties}> = ({
  from,
  dur = 16,
  children,
  y = 30,
  style,
}) => {
  const f = useCurrentFrame();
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
  const f = useCurrentFrame();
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
