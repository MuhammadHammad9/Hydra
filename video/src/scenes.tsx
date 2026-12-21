import React from "react";
import {Video} from "@remotion/media";
import {AbsoluteFill, Easing, Img, interpolate, Sequence, spring, staticFile, useVideoConfig} from "remotion";
import finale from "./finale.json";
import term from "./term.json";
import {BODY, C, HEAD, MONO} from "./theme";
import {
  Backdrop,
  BotBadge,
  BrowserFrame,
  Camera,
  Caption,
  ClickLayer,
  Count,
  Fade,
  Kicker,
  PhoneFrame,
  Sfx,
  Terminal,
  TLine,
  useFrame,
} from "./ui";

const clamp = {extrapolateLeft: "clamp", extrapolateRight: "clamp"} as const;
const ease = Easing.bezier(0.65, 0, 0.35, 1);
const URL = "tapstorm-alb-474866790.us-east-1.elb.amazonaws.com";
const board = staticFile("rec/board.mp4");
const phone = staticFile("rec/phone.mp4");
const admin = staticFile("rec/admin.mp4");

/* =========================================================== INTRO */
export const Intro: React.FC = () => {
  const f = useFrame();
  const {fps} = useVideoConfig();
  const letters = "TAP STORM".split("");
  const bar = interpolate(f, [32, 62], [0, 1], {...clamp, easing: ease});
  const zoom = interpolate(f, [0, 300], [1.15, 1.0]);
  return (
    <AbsoluteFill style={{background: C.bg}}>
      <AbsoluteFill style={{transform: `scale(${zoom})`, filter: "blur(7px) brightness(0.32) saturate(1.2)"}}>
        <Video src={board} trimBefore={1500} muted style={{width: "100%", height: "100%"}} />
      </AbsoluteFill>
      <AbsoluteFill style={{background: "radial-gradient(circle at 50% 50%, transparent 0, #0a0b0d 85%)"}} />
      <AbsoluteFill style={{justifyContent: "center", alignItems: "center"}}>
        <Fade from={6}>
          <Kicker>CE-408 · Cloud and Distributed Computing · Final project</Kicker>
        </Fade>
        <div style={{display: "flex", marginTop: 26}}>
          {letters.map((l, i) => {
            const p = spring({frame: f - 22 - i * 2, fps, config: {damping: 12, mass: 0.6}});
            const dx = 18 * (1 - p);
            return (
              <div
                key={i}
                style={{
                  fontFamily: HEAD,
                  fontSize: 250,
                  lineHeight: 1,
                  color: i < 3 ? C.ink : C.accent,
                  width: l === " " ? 80 : undefined,
                  transform: `translateY(${(1 - p) * -160}px) scale(${0.6 + 0.4 * p})`,
                  opacity: p,
                  textShadow: `${dx}px 0 #ff2d55aa, ${-dx}px 0 #22d3eeaa, 0 20px 60px #000`,
                }}
              >
                {l}
              </div>
            );
          })}
        </div>
        <div style={{height: 10, width: 1180 * bar, background: C.accent, marginTop: 10}} />
        <Fade from={62}>
          <div style={{fontFamily: BODY, fontWeight: 800, fontSize: 64, color: C.ink, marginTop: 34, letterSpacing: -1}}>
            Crowd vs Cloud
          </div>
        </Fade>
        <Fade from={78}>
          <div style={{fontFamily: BODY, fontSize: 38, color: C.muted, marginTop: 12}}>
            A crowd-powered autoscaling game, live on AWS
          </div>
        </Fade>
        <Fade from={110}>
          <div style={{fontFamily: MONO, fontSize: 26, color: C.muted, marginTop: 70, letterSpacing: 3}}>
            MUHAMMAD HAMMAD · AHMAD MURTAZA
          </div>
        </Fade>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* =========================================================== THE IDEA */
const IdeaCard: React.FC<{at: number; n: string; big: string; small: string; color: string}> = ({at, n, big, small, color}) => {
  const f = useFrame();
  const {fps} = useVideoConfig();
  const p = spring({frame: f - at, fps, config: {damping: 16}});
  return (
    <div
      style={{
        flex: 1,
        background: C.panel,
        border: `1px solid ${C.line}`,
        borderTop: `8px solid ${color}`,
        padding: "44px 44px 50px",
        opacity: p,
        transform: `translateY(${(1 - p) * 80}px)`,
      }}
    >
      <div style={{fontFamily: MONO, fontSize: 26, color}}>{n}</div>
      <div style={{fontFamily: HEAD, fontSize: 64, color: C.ink, lineHeight: 1.05, marginTop: 18}}>{big}</div>
      <div style={{fontFamily: BODY, fontSize: 32, color: C.muted, marginTop: 20, lineHeight: 1.35}}>{small}</div>
    </div>
  );
};

export const Idea: React.FC = () => {
  const f = useFrame();
  const line = interpolate(f, [210, 240], [0, 1], clamp);
  return (
    <AbsoluteFill>
      <Backdrop />
      <AbsoluteFill style={{padding: "120px 130px"}}>
        <Fade from={0}>
          <Kicker>The idea</Kicker>
          <div style={{fontFamily: HEAD, fontSize: 92, color: C.ink, marginTop: 14, lineHeight: 1}}>
            Your thumb is the load test.
          </div>
        </Fade>
        <div style={{display: "flex", gap: 40, marginTop: 70}}>
          <IdeaCard at={40} n="01" color={C.blue} big="1 tap = 1 request" small="Every press is a real POST /api/fire through the AWS load balancer." />
          <IdeaCard at={80} n="02" color={C.yellow} big="50 ms of CPU" small="Each request burns real CPU inside a Kubernetes pod. A crowd melts it." />
          <IdeaCard at={120} n="03" color={C.accent} big="p95 ≥ 500 ms for 40 s" small="Keep the cloud that slow and the players win. Otherwise the cloud wins." />
        </div>
        <div style={{opacity: line, marginTop: 70, fontFamily: BODY, fontSize: 44, color: C.ink, transform: `translateX(${(1 - line) * -40}px)`}}>
          The cloud fights back: <span style={{color: C.green, fontWeight: 800}}>pods in seconds</span>, <span style={{color: C.yellow, fontWeight: 800}}>machines in minutes</span>.
        </div>
      </AbsoluteFill>
      <Sfx name="switch" at={40} volume={0.22} />
      <Sfx name="switch" at={80} volume={0.22} />
      <Sfx name="switch" at={120} volume={0.22} />
    </AbsoluteFill>
  );
};

/* =========================================================== ARCHITECTURE */
export const Architecture: React.FC = () => {
  // image is 1760 x 1152 (the SVG at 1.6x)
  const keys = [
    {f: 0, x: 880, y: 576, k: 0.95},
    {f: 50, x: 880, y: 576, k: 0.95},
    {f: 80, x: 380, y: 340, k: 1.8},
    {f: 140, x: 380, y: 340, k: 1.8},
    {f: 170, x: 820, y: 560, k: 1.6},
    {f: 240, x: 820, y: 560, k: 1.6},
    {f: 270, x: 1210, y: 460, k: 1.7},
    {f: 330, x: 1210, y: 460, k: 1.7},
    {f: 360, x: 1230, y: 760, k: 1.9},
    {f: 420, x: 1230, y: 760, k: 1.9},
    {f: 450, x: 1560, y: 470, k: 1.7},
    {f: 510, x: 1560, y: 470, k: 1.7},
    {f: 540, x: 880, y: 576, k: 0.95},
  ];
  return (
    <AbsoluteFill style={{background: "#fff"}}>
      <Camera vw={1920} vh={1080} srcW={1760} srcH={1152} keys={keys}>
        <Img src={staticFile("img/architecture.png")} style={{width: 1760, height: 1152}} />
      </Camera>
      <Caption from={60} dur={85} kicker="ENTRY" title="Application Load Balancer" text="Port 80 to every node. Health check on /api/health." side="right" />
      <Caption from={150} dur={95} kicker="CONTROL PLANE" title="k3s server · t3.small" text="Traefik, the board, Redis and the first API pods." side="right" />
      <Caption from={250} dur={85} kicker="ELASTICITY" title="Worker Auto Scaling Group" text="1 to 3 machines, target 60 % CPU." side="left" />
      <Caption from={340} dur={85} kicker="SERVERLESS" title="S3 → Lambda" text="Every saved round triggers a function that updates the season table." side="left" />
      <Caption from={430} dur={85} kicker="OBSERVABILITY" title="CloudWatch + SNS" text="Live dashboard and four alarms by e-mail." side="left" />
    </AbsoluteFill>
  );
};

/* =========================================================== INFRASTRUCTURE AS CODE */
const applyLines: TLine[] = [
  {at: 0, cmd: true, text: "terraform -chdir=infra apply"},
  ...term.apply.map((t: string, i: number) => ({at: 55 + i * 7, text: t, color: "#9aa3ae"})),
  {at: 180, text: term.applyDone, color: C.green, bold: true},
  {at: 205, cmd: true, text: "kubectl get nodes -o custom-columns=NAME,STATUS,VERSION"},
  {at: 262, text: "agent-i-06039c0ad6985ce87   Ready   v1.37.4+k3s1", color: C.ink},
  {at: 265, text: "storm-server                Ready   v1.37.4+k3s1", color: C.ink},
  {at: 280, cmd: true, text: "kubectl -n storm get pods -o custom-columns=NAME,READY,NODE"},
  {at: 322, text: "redis-6fc84cd7cf-zhmqx            true   storm-server", color: C.ink},
  {at: 325, text: "server-reserve-776bc6d55b-nwcw5   true   storm-server", color: C.ink},
  {at: 328, text: "storm-api-67b878c597-2m6ml        true   storm-server", color: C.ink},
  {at: 331, text: "storm-api-67b878c597-pg66v        true   agent-i-06039c0ad6985ce87", color: C.ink},
  {at: 334, text: "storm-board-667755bc88-b4rf5      true   storm-server", color: C.ink},
  {at: 337, text: "storm-bots-5586b9cc54-dcp4k       true   agent-i-06039c0ad6985ce87", color: C.ink},
];

const Stat: React.FC<{at: number; value: React.ReactNode; label: string; color?: string}> = ({at, value, label, color = C.accent}) => (
  <Fade from={at} style={{borderLeft: `6px solid ${color}`, padding: "6px 0 6px 26px", marginBottom: 46}}>
    <div style={{fontFamily: HEAD, fontSize: 96, color: C.ink, lineHeight: 1}}>{value}</div>
    <div style={{fontFamily: BODY, fontSize: 30, color: C.muted, marginTop: 8}}>{label}</div>
  </Fade>
);

export const IaC: React.FC = () => (
  <AbsoluteFill>
    <Backdrop />
    <Terminal title="operator laptop — PowerShell / Git Bash" lines={applyLines} w={1180} h={900} fontSize={22} style={{position: "absolute", left: 90, top: 90}} />
    <div style={{position: "absolute", left: 1350, top: 150, width: 500}}>
      <Stat at={180} value={<Count from={180} to={42} />} label="resources (38 in AWS)" />
      <Stat at={196} value={<><Count from={196} to={180} /> s</>} label="terraform apply, start to finish" color={C.green} />
      <Stat at={212} value="1" label="command to tear it all down" color={C.blue} />
    </div>
    <Sfx name="ding" at={180} volume={0.25} />
  </AbsoluteFill>
);

/* =========================================================== JOIN */
export const Join: React.FC = () => {
  // phone clip 0..10 s; clicks at 2.506 s (name) and 4.21 s (join)
  const boardKeys = [
    {f: 0, x: 960, y: 540, k: 0.53},
    {f: 120, x: 960, y: 540, k: 0.53},
    {f: 170, x: 560, y: 330, k: 1.0},
    {f: 300, x: 560, y: 330, k: 1.0},
  ];
  return (
    <AbsoluteFill>
      <Backdrop />
      <div style={{position: "absolute", left: 150, top: 70}}>
        <PhoneFrame w={430} h={930}>
          <Camera vw={430} vh={930} srcW={390} srcH={844} keys={[{f: 0, x: 195, y: 422, k: 1.1}, {f: 300, x: 195, y: 422, k: 1.1}]}>
            <Video src={phone} trimBefore={0} muted style={{width: 390, height: 844}} />
            <ClickLayer start={{x: 300, y: 600}} clicks={[{f: 75, x: 195, y: 305, label: "Name"}, {f: 126, x: 195, y: 400, label: "Join the fight"}]} />
          </Camera>
        </PhoneFrame>
      </div>
      <div style={{position: "absolute", left: 760, top: 150}}>
        <BrowserFrame w={1020} h={574} url={URL + "/board"}>
          <Camera vw={1020} vh={574} srcW={1920} srcH={1080} keys={boardKeys}>
            <Video src={board} trimBefore={0} muted style={{width: 1920, height: 1080}} />
          </Camera>
        </BrowserFrame>
      </div>
      <Caption from={10} dur={110} kicker="STEP 1" title="Scan, type a name, join." text="No app, no account. The phone page is served by the cluster." side="right" bottom={180} />
      <Caption from={150} dur={140} kicker="PROJECTOR" title="The lobby wall updates live" text="Ayesha appears next to the labeled bots as soon as she joins." side="right" bottom={180} />
    </AbsoluteFill>
  );
};

/* =========================================================== ADMIN */
export const Admin: React.FC = () => {
  // admin and board clips from 6.5 s (frame 195); clicks converted to scene frames
  const adminKeys = [
    {f: 0, x: 490, y: 450, k: 1.4},
    {f: 110, x: 490, y: 450, k: 1.4},
    {f: 128, x: 490, y: 579, k: 1.4},
    {f: 380, x: 490, y: 579, k: 1.4},
    {f: 405, x: 490, y: 321, k: 1.4},
    {f: 480, x: 490, y: 321, k: 1.4},
  ];
  const boardKeys = [
    {f: 0, x: 960, y: 540, k: 0.51},
    {f: 300, x: 960, y: 540, k: 0.51},
    {f: 330, x: 960, y: 880, k: 1.0},
    {f: 410, x: 960, y: 880, k: 1.0},
    {f: 440, x: 700, y: 80, k: 1.3},
    {f: 480, x: 700, y: 80, k: 1.3},
  ];
  return (
    <AbsoluteFill>
      <Backdrop />
      <div style={{position: "absolute", left: 70, top: 80}}>
        <BrowserFrame w={860} h={868} url={URL + "/admin"}>
          <Camera vw={860} vh={868} srcW={1600} srcH={900} keys={adminKeys}>
            <Video src={admin} trimBefore={195} muted style={{width: 1600, height: 900}} />
            <ClickLayer
              start={{x: 600, y: 600}}
              clicks={[
                {f: 25, x: 354, y: 450, label: "12 bots"},
                {f: 52, x: 355, y: 450, label: "Set bots"},
                {f: 133, x: 446, y: 697, label: "Announcement"},
                {f: 307, x: 724, y: 697, label: "Send"},
                {f: 432, x: 355, y: 269, label: "Start round"},
              ]}
            />
          </Camera>
        </BrowserFrame>
      </div>
      <div style={{position: "absolute", left: 980, top: 80}}>
        <BrowserFrame w={880} h={495} url={URL + "/board"}>
          <Camera vw={880} vh={495} srcW={1920} srcH={1080} keys={boardKeys}>
            <Video src={board} trimBefore={195} muted style={{width: 1920, height: 1080}} />
          </Camera>
        </BrowserFrame>
      </div>
      <Sequence from={55} layout="none">
        <BotBadge count={12} />
      </Sequence>
      <Caption from={20} dur={95} kicker="ADMIN · BOTS" title="Fill the room with labeled bots" text="0 to 250 bots, always named BOT-crew-NNN." side="right" bottom={190} />
      <Caption from={140} dur={175} kicker="ADMIN · ANNOUNCE" title="Talk to every screen at once" text="The message appears on the projector and on every phone." side="right" bottom={190} />
      <Caption from={400} dur={80} kicker="ADMIN · START" title="Start the round" text="15 s warm-up, then a 60 s battle." side="right" bottom={190} />
    </AbsoluteFill>
  );
};

/* =========================================================== BATTLE */
const PhoneInset: React.FC<{trim: number; rate: number; holds: {from: number; to: number; x: number; y: number}[]; clicks: {f: number; x: number; y: number; label?: string}[]}> = ({
  trim,
  rate,
  holds,
  clicks,
}) => (
  <div style={{position: "absolute", right: 60, bottom: 50, zIndex: 20}}>
    <PhoneFrame w={300} h={649}>
      <Camera vw={300} vh={649} srcW={390} srcH={844} keys={[{f: 0, x: 195, y: 422, k: 0.77}, {f: 9999, x: 195, y: 422, k: 0.77}]}>
        <Video src={phone} trimBefore={trim} playbackRate={rate} muted style={{width: 390, height: 844}} />
        <ClickLayer start={{x: 195, y: 388}} holds={holds} clicks={clicks} />
      </Camera>
    </PhoneFrame>
  </div>
);

export const Battle: React.FC = () => {
  const segB = [
    {f: 0, x: 960, y: 540, k: 1},
    {f: 50, x: 960, y: 540, k: 1},
    {f: 80, x: 1180, y: 70, k: 2.0},
    {f: 180, x: 1180, y: 70, k: 2.0},
    {f: 210, x: 520, y: 140, k: 1.9},
    {f: 300, x: 520, y: 140, k: 1.9},
    {f: 330, x: 560, y: 280, k: 1.7},
    {f: 440, x: 560, y: 280, k: 1.7},
    {f: 470, x: 1600, y: 380, k: 1.6},
    {f: 600, x: 1600, y: 380, k: 1.6},
    {f: 640, x: 960, y: 540, k: 1},
  ];
  const segC = [
    {f: 0, x: 960, y: 540, k: 1},
    {f: 30, x: 620, y: 280, k: 1.6},
    {f: 240, x: 620, y: 280, k: 1.6},
  ];
  const segD = [
    {f: 0, x: 620, y: 280, k: 1.6},
    {f: 40, x: 960, y: 540, k: 1},
    {f: 140, x: 960, y: 540, k: 1},
    {f: 170, x: 960, y: 140, k: 1.6},
    {f: 235, x: 960, y: 140, k: 1.6},
    {f: 262, x: 960, y: 540, k: 1},
  ];
  const kubectl: TLine[] = [
    {at: 0, cmd: true, text: "kubectl -n storm delete pod storm-api-67b878c597-x5x5f"},
    {at: 40, text: 'pod "storm-api-67b878c597-x5x5f" deleted', color: C.red},
    {at: 70, text: "# the Deployment starts a replacement;", color: C.muted},
    {at: 74, text: "# the round keeps running", color: C.muted},
  ];
  return (
    <AbsoluteFill style={{background: C.bg}}>
      {/* A: warm-up, 2x */}
      <Sequence durationInFrames={217} name="Warm-up">
        <Video src={board} trimBefore={645} playbackRate={2} muted style={{width: 1920, height: 1080}} />
        <PhoneInset trim={645} rate={2} holds={[{from: 0, to: 217, x: 195, y: 388}]} clicks={[]} />
        <Caption from={6} dur={200} kicker="WARM-UP · 15 S · 2× SPEED" title="Phones out, fingers down" text="Taps already reach the pods, but nothing counts yet." />
      </Sequence>
      {/* B: battle, 1x */}
      <Sequence from={217} durationInFrames={660} name="Battle">
        <Camera vw={1920} vh={1080} srcW={1920} srcH={1080} keys={segB}>
          <Video src={board} trimBefore={1080} muted style={{width: 1920, height: 1080}} />
        </Camera>
        <PhoneInset
          trim={1080}
          rate={1}
          holds={[{from: 0, to: 345, x: 195, y: 388}, {from: 371, to: 660, x: 195, y: 305}]}
          clicks={[{f: 355, x: 195, y: 494, label: "Power-up ×5"}]}
        />
        <Caption from={70} dur={120} kicker="LIVE NUMBERS" title="p95 latency · requests/s · pods" text="Measured inside the API, streamed to the projector 4 times a second." />
        <Caption from={205} dur={105} kicker="THE RULE" title="The breach counter" text="Every second p95 stays above 500 ms fills the bar. 40 s wins it for the crowd." />
        <Caption from={325} dur={125} kicker="POD LOOP" title="The autoscaler reacts" text="The HPA asks for more pods; new ones appear as STARTING, then turn ready." />
        <Caption from={465} dur={140} kicker="LEADERBOARD · HPA" title="Who is breaking the cloud" text="Top 5, the p95 sparkline and the HPA's own decision: 2 → 5 pods." />
      </Sequence>
      {/* C: chaos, delete a pod */}
      <Sequence from={877} durationInFrames={240} name="Delete a pod">
        <Camera vw={1920} vh={1080} srcW={1920} srcH={1080} keys={segC}>
          <Video src={board} trimBefore={1740} muted style={{width: 1920, height: 1080}} />
        </Camera>
        <Terminal title="kubectl — chaos test" lines={kubectl} w={1000} h={250} fontSize={24} style={{position: "absolute", left: 70, bottom: 150}} />
        <Sfx name="switch" at={36} volume={0.5} />
      </Sequence>
      {/* D: final push */}
      <Sequence from={1117} durationInFrames={800} name="Final push">
        <Camera vw={1920} vh={1080} srcW={1920} srcH={1080} keys={segD}>
          <Video src={board} trimBefore={1980} muted style={{width: 1920, height: 1080}} />
        </Camera>
        <Caption from={170} dur={90} kicker="BREACH BAR" title="The streak is almost full" text="Every second above 500 ms counts. 40 in a row ends the round." />
        <Caption from={285} dur={130} kicker="40 / 40" title="Players win" text="The crowd kept p95 above 500 ms for 40 seconds in a row." />
        <Sfx name="ding" at={272} volume={0.3} />
      </Sequence>
      <BotBadge count={12} />
    </AbsoluteFill>
  );
};

/* =========================================================== RESULTS */
export const ResultScreens: React.FC = () => (
  <AbsoluteFill>
    <Backdrop />
    <div style={{position: "absolute", left: 80, top: 110}}>
      <BrowserFrame w={1180} h={664} url={URL + "/board"}>
        <Camera vw={1180} vh={664} srcW={1920} srcH={1080} keys={[{f: 0, x: 960, y: 540, k: 0.615}, {f: 60, x: 960, y: 540, k: 0.615}, {f: 110, x: 760, y: 420, k: 1.05}, {f: 330, x: 760, y: 420, k: 1.05}]}>
          <Video src={board} trimBefore={2400} muted style={{width: 1920, height: 1080}} />
        </Camera>
      </BrowserFrame>
    </div>
    <div style={{position: "absolute", right: 120, top: 50}}>
      <PhoneFrame w={420} h={909}>
        <Camera vw={420} vh={909} srcW={390} srcH={844} keys={[{f: 0, x: 195, y: 422, k: 1.077}, {f: 400, x: 195, y: 422, k: 1.077}]}>
          <Video src={phone} trimBefore={3180} muted style={{width: 390, height: 844}} />
        </Camera>
      </PhoneFrame>
    </div>
    <Caption from={120} dur={260} kicker="OVER" title="Podium, awards, personal rank" text="A human always beats a bot to an award." bottom={190} />
  </AbsoluteFill>
);

export const SavePipeline: React.FC = () => {
  const f = useFrame();
  const step = (at: number) => interpolate(f, [at, at + 18], [0, 1], {...clamp, easing: ease});
  const Node: React.FC<{at: number; title: string; sub: string; color: string}> = ({at, title, sub, color}) => (
    <div style={{opacity: step(at), transform: `scale(${0.8 + 0.2 * step(at)})`, background: C.panel, border: `2px solid ${color}`, padding: "26px 30px", width: 400, boxShadow: `0 0 ${40 * step(at)}px ${color}33`}}>
      <div style={{fontFamily: HEAD, fontSize: 44, color: C.ink}}>{title}</div>
      <div style={{fontFamily: MONO, fontSize: 22, color, marginTop: 10}}>{sub}</div>
    </div>
  );
  const Arrow: React.FC<{at: number}> = ({at}) => (
    <div style={{width: 120, height: 6, background: C.accent, transformOrigin: "0 50%", transform: `scaleX(${step(at)})`, position: "relative"}}>
      <div style={{position: "absolute", right: -4, top: -9, borderLeft: `18px solid ${C.accent}`, borderTop: "12px solid transparent", borderBottom: "12px solid transparent", opacity: step(at)}} />
    </div>
  );
  return (
    <AbsoluteFill>
      <Backdrop />
      <AbsoluteFill style={{padding: "130px 110px"}}>
        <Kicker>Event-driven, serverless</Kicker>
        <div style={{fontFamily: HEAD, fontSize: 80, color: C.ink, marginTop: 12}}>One click saves the round.</div>
        <div style={{display: "flex", alignItems: "center", gap: 26, marginTop: 110}}>
          <Node at={20} title="Save to S3" sub="admin console · node role" color={C.accent} />
          <Arrow at={45} />
          <Node at={60} title="S3 bucket" sub="results/round-3-1797832162.json" color={C.green} />
          <Arrow at={85} />
          <Node at={100} title="Lambda" sub="triggered by the S3 event" color="#e879f9" />
        </div>
        <div style={{display: "flex", alignItems: "center", gap: 26, marginTop: 40, marginLeft: 1092}}>
          <div style={{width: 6, height: 70, background: C.accent, transform: `scaleY(${step(125)})`, transformOrigin: "50% 0"}} />
        </div>
        <div style={{marginLeft: 900, marginTop: 10, opacity: step(140), fontFamily: MONO, fontSize: 26, color: C.ink, background: C.panel, border: `1px solid ${C.line}`, padding: "20px 26px", width: 760}}>
          <span style={{color: C.muted}}>season/season.json</span>
          <br />
          {'{ "rounds": 2, "wins": { "players": 2, "cloud": 0 } }'}
        </div>
      </AbsoluteFill>
      <Sfx name="mouse-click" at={20} volume={0.5} />
      <Sfx name="ding" at={145} volume={0.25} />
    </AbsoluteFill>
  );
};

/* =========================================================== TWO LOOPS (animated finale chart) */
export const FinaleChart: React.FC = () => {
  const f = useFrame();
  const W = 1500;
  const H = 560;
  const tMax = 1500; // seconds shown
  const x = (t: number) => (t / tMax) * W;
  const y = (v: number) => H - (v / 22) * H;
  const rows = finale as number[][];
  const draw = interpolate(f, [20, 260], [0, 1], {...clamp, easing: Easing.inOut(Easing.quad)});
  const tNow = draw * tMax;
  const step = (key: 1 | 2) => {
    let d = `M ${x(rows[0][0])} ${y(rows[0][key])}`;
    for (let i = 1; i < rows.length; i++) {
      d += ` H ${x(rows[i][0])} V ${y(rows[i][key])}`;
    }
    return d;
  };
  const nodesNow = rows.filter((r) => r[0] <= tNow).slice(-1)[0]?.[3] ?? 2;
  const readyNow = rows.filter((r) => r[0] <= tNow).slice(-1)[0]?.[1] ?? 2;
  const pendNow = rows.filter((r) => r[0] <= tNow).slice(-1)[0]?.[2] ?? 0;
  const note = (at: number, t: number, v: number, text: string, color: string) => {
    const o = interpolate(f, [at, at + 14], [0, 1], clamp);
    return (
      <div style={{position: "absolute", left: x(t) + 10, top: y(v) - 70, opacity: o, fontFamily: MONO, fontSize: 22, color, background: "#0a0b0dd9", border: `1px solid ${color}`, padding: "6px 12px", whiteSpace: "nowrap"}}>
        {text}
      </div>
    );
  };
  return (
    <AbsoluteFill>
      <Backdrop />
      <div style={{position: "absolute", left: 110, top: 80}}>
        <Kicker>Finale · 100 labeled bots · 10 minutes</Kicker>
        <div style={{fontFamily: HEAD, fontSize: 72, color: C.ink, marginTop: 10}}>Both loops, on real machines.</div>
      </div>
      <div style={{position: "absolute", left: 200, top: 300, width: W, height: H}}>
        <svg width={W} height={H} style={{overflow: "visible"}}>
          {[0, 5, 10, 15, 20].map((v) => (
            <g key={v}>
              <line x1={0} x2={W} y1={y(v)} y2={y(v)} stroke={C.line} />
              <text x={-20} y={y(v) + 8} textAnchor="end" fill={C.muted} fontFamily={MONO} fontSize={22}>
                {v}
              </text>
            </g>
          ))}
          {[0, 5, 10, 15, 20, 25].map((m) => (
            <text key={m} x={x(m * 60)} y={H + 40} textAnchor="middle" fill={C.muted} fontFamily={MONO} fontSize={22}>
              {m} min
            </text>
          ))}
          <rect x={0} y={0} width={x(600)} height={H} fill="#ffc53d14" />
          <defs>
            <clipPath id="reveal">
              <rect x={0} y={-20} width={draw * W} height={H + 40} />
            </clipPath>
          </defs>
          <g clipPath="url(#reveal)">
            <path d={step(2)} fill="none" stroke={C.accent} strokeWidth={5} />
            <path d={step(1)} fill="none" stroke={C.blue} strokeWidth={6} />
          </g>
          <line x1={draw * W} x2={draw * W} y1={0} y2={H} stroke={C.ink} strokeOpacity={0.4} strokeDasharray="6 6" />
        </svg>
        {note(36, 98, 9, "9 pods Pending: the nodes are full", C.accent)}
        {note(71, 321, 11, "a new machine joins (5.3 min)", C.yellow)}
        {note(116, 597, 20, "20 pods on 4 nodes", C.blue)}
        {note(153, 830, 2, "back to 2 pods 3.5 min after the load", C.green)}
      </div>
      <div style={{position: "absolute", left: 200, top: 960, display: "flex", gap: 70, fontFamily: MONO, fontSize: 30}}>
        <span style={{color: C.blue}}>■ ready pods {readyNow}</span>
        <span style={{color: C.accent}}>■ Pending {pendNow}</span>
        <span style={{color: C.green}}>■ nodes {nodesNow}</span>
      </div>
    </AbsoluteFill>
  );
};

export const LoopsDiagram: React.FC = () => (
  <AbsoluteFill style={{background: "#fff"}}>
    <Camera vw={1920} vh={1080} srcW={1760} srcH={688} keys={[{f: 0, x: 880, y: 344, k: 1.05}, {f: 210, x: 880, y: 344, k: 1.13}]}>
      <Img src={staticFile("img/loops.png")} style={{width: 1760, height: 688}} />
    </Camera>
  </AbsoluteFill>
);

/* =========================================================== SELF-HEALING */
export const Healing: React.FC = () => {
  const f = useFrame();
  const rows = [
    {label: "API pod deleted mid-round", sub: "replacement ready", v: 12.8, color: C.blue},
    {label: "Worker machine terminated", sub: "new machine Ready", v: 86, color: C.yellow},
    {label: "Board restarted", sub: "projector back", v: 2.4, color: C.green},
  ];
  return (
    <AbsoluteFill>
      <Backdrop />
      <AbsoluteFill style={{padding: "120px 130px"}}>
        <Kicker>Measured on AWS · 21 Dec 2026</Kicker>
        <div style={{fontFamily: HEAD, fontSize: 80, color: C.ink, marginTop: 12}}>Break it. Watch it heal.</div>
        <div style={{marginTop: 80}}>
          {rows.map((r, i) => {
            const at = 30 + i * 40;
            const w = interpolate(f, [at, at + 40], [0, Math.max(r.v / 86, 0.06)], {...clamp, easing: Easing.out(Easing.cubic)});
            return (
              <div key={i} style={{display: "flex", alignItems: "center", marginBottom: 60}}>
                <div style={{width: 560}}>
                  <div style={{fontFamily: BODY, fontWeight: 800, fontSize: 40, color: C.ink}}>{r.label}</div>
                  <div style={{fontFamily: MONO, fontSize: 24, color: C.muted, marginTop: 6}}>{r.sub}</div>
                </div>
                <div style={{width: 820 * w, height: 54, background: r.color}} />
                <div style={{fontFamily: HEAD, fontSize: 64, color: C.ink, marginLeft: 26, opacity: interpolate(f, [at + 20, at + 40], [0, 1], clamp)}}>
                  <Count from={at} to={r.v} dur={40} decimals={r.v < 20 ? 1 : 0} suffix=" s" />
                </div>
              </div>
            );
          })}
        </div>
        <Fade from={170}>
          <div style={{fontFamily: BODY, fontSize: 36, color: C.muted, maxWidth: 1500}}>
            The board measures each incident itself: time to detect and time to recover, shown live and saved with the round.
          </div>
        </Fade>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* =========================================================== MONITORING */
export const Monitoring: React.FC = () => {
  const f = useFrame();
  const imgs = ["aws-alb-requests", "aws-cpu", "aws-alb-latency", "aws-healthy-hosts"];
  const alarms = ["asg-scaled-out", "alb-unhealthy-hosts", "target-5xx", "season-errors"];
  return (
    <AbsoluteFill>
      <Backdrop tint="#ff9900" />
      <div style={{position: "absolute", left: 90, top: 70}}>
        <Kicker color="#ff9900">Amazon CloudWatch · rendered from the live stack</Kicker>
      </div>
      <div style={{position: "absolute", left: 90, top: 140, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 26}}>
        {imgs.map((n, i) => {
          const p = interpolate(f, [10 + i * 14, 30 + i * 14], [0, 1], {...clamp, easing: ease});
          const kb = interpolate(f, [0, 330], [1, 1.06]);
          return (
            <div key={n} style={{width: 840, height: 330, background: "#fff", overflow: "hidden", opacity: p, transform: `translateY(${(1 - p) * 40}px)`, borderRadius: 10}}>
              <Img src={staticFile(`img/${n}.png`)} style={{width: 840, height: 330, objectFit: "contain", transform: `scale(${kb})`}} />
            </div>
          );
        })}
      </div>
      <div style={{position: "absolute", left: 90, top: 880, display: "flex", gap: 22, alignItems: "center"}}>
        <span style={{fontFamily: MONO, fontSize: 26, color: C.muted, marginRight: 10}}>ALARMS → SNS e-mail</span>
        {alarms.map((a, i) => (
          <Fade key={a} from={90 + i * 12} y={14}>
            <div style={{fontFamily: MONO, fontSize: 24, color: C.ink, border: `2px solid ${C.green}`, padding: "10px 18px"}}>
              <span style={{color: C.green}}>● OK</span> {a}
            </div>
          </Fade>
        ))}
      </div>
    </AbsoluteFill>
  );
};

/* =========================================================== SECURITY */
const proofLines: TLine[] = [
  {at: 0, text: "# proof 1 · S3 least privilege (from the board pod, node role)", color: C.muted},
  {at: 10, cmd: true, text: "kubectl -n storm exec deploy/storm-board -- python -c \"boto3...list_objects_v2(...)\""},
  {at: 90, text: "ClientError: An error occurred (AccessDenied) ... not authorized to perform: s3:ListBucket", color: C.red, bold: true},
  {at: 120, text: "# proof 2 · Redis only talks to the app", color: C.muted},
  {at: 128, cmd: true, text: "kubectl run probe --image=redis:7-alpine -- redis-cli -h redis ping"},
  {at: 190, text: "Could not connect to Redis at redis:6379: Connection refused", color: C.red},
  {at: 193, text: "BLOCKED", color: C.red, bold: true},
  {at: 210, cmd: true, text: "kubectl exec deploy/storm-api -- python -c \"redis.Redis('redis').ping()\""},
  {at: 268, text: "True", color: C.green, bold: true},
  {at: 290, text: "# proof 3 · protected admin", color: C.muted},
  {at: 298, cmd: true, text: "curl /board · /host/start · wrong key · 5 wrong passwords"},
  {at: 345, text: "302 → /admin   403   403   401 401 401 401   429 (locked)", color: C.yellow, bold: true},
  {at: 360, text: "forged X-Forwarded-For → still 429", color: C.yellow},
];

export const Security: React.FC = () => {
  const checks = [
    "IMDSv2 required · hop limit 2",
    "Containers: uid 10001, read-only root",
    "All Linux capabilities dropped",
    "API pods mount no K8s token",
    "SSH / 6443 from two /32s only",
    "S3 public access blocked",
    "pip-audit: no known vulnerabilities",
  ];
  return (
    <AbsoluteFill>
      <Backdrop tint="#ef4444" />
      <Terminal title="three live proofs — on the AWS stack" lines={proofLines} w={1220} h={900} fontSize={23} style={{position: "absolute", left: 70, top: 90}} />
      <div style={{position: "absolute", left: 1340, top: 110, width: 520}}>
        <Kicker>Hardened by default</Kicker>
        <div style={{marginTop: 30}}>
          {checks.map((c, i) => (
            <Fade key={c} from={40 + i * 30} y={16}>
              <div style={{display: "flex", gap: 18, alignItems: "flex-start", marginBottom: 30, fontFamily: BODY, fontSize: 31, color: C.ink, lineHeight: 1.25}}>
                <span style={{color: C.green, fontWeight: 800}}>✓</span>
                {c}
              </div>
            </Fade>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* =========================================================== QUALITY */
export const Quality: React.FC = () => {
  const lines: TLine[] = [
    {at: 0, cmd: true, text: "bash scripts/verify.sh"},
    {at: 30, text: "== check_plan_coverage.py", color: C.muted},
    {at: 34, text: "plan coverage: COMPLETE", color: C.green, bold: true},
    {at: 46, text: "== ruff check · ruff format --check", color: C.muted},
    {at: 50, text: "All checks passed!", color: C.green},
    {at: 62, text: "== pytest -q", color: C.muted},
    ...Array.from({length: 4}, (_, i) => ({at: 68 + i * 10, text: ".".repeat(72), color: C.green})),
    {at: 108, text: ".".repeat(46), color: C.green},
    {at: 118, text: "334 passed in 56.64s", color: C.green, bold: true},
    {at: 134, text: "== terraform fmt -check · validate", color: C.muted},
    {at: 140, text: "Success! The configuration is valid.", color: C.green},
    {at: 154, text: "== kubernetes-validate --strict -k 1.31.0 k8s/*.yaml", color: C.muted},
    {at: 160, text: "19 of 19 objects passed against Kubernetes 1.31", color: C.green},
    {at: 174, text: "== check_secrets.sh", color: C.muted},
    {at: 180, text: "check_secrets: OK", color: C.green},
    {at: 196, text: "exit 0", color: C.green, bold: true},
  ];
  return (
    <AbsoluteFill>
      <Backdrop tint={C.green} />
      <Terminal title="quality gate" lines={lines} w={1180} h={760} fontSize={24} style={{position: "absolute", left: 90, top: 160}} />
      <div style={{position: "absolute", left: 1360, top: 190, width: 480}}>
        <Stat at={118} value={<Count from={118} to={334} />} label="automated tests" color={C.green} />
        <Stat at={150} value="73" label="written design decisions" />
        <Stat at={180} value="19" label="Kubernetes objects schema-checked" color={C.blue} />
      </div>
      <Sfx name="ding" at={118} volume={0.4} />
    </AbsoluteFill>
  );
};

/* =========================================================== OUTRO */
export const Outro: React.FC = () => {
  const f = useFrame();
  const {fps} = useVideoConfig();
  const tiles = [
    {v: "42", l: "resources from code, 38 in AWS"},
    {v: "180 s", l: "to build the AWS stack"},
    {v: "2 → 20", l: "pods under a crowd"},
    {v: "2 → 4", l: "machines, automatically"},
    {v: "12.8 s", l: "to heal a lost pod"},
    {v: "≈$0.10/h", l: "estimated running cost"},
  ];
  const out = interpolate(f, [270, 300], [1, 0], clamp);
  return (
    <AbsoluteFill style={{opacity: out}}>
      <Backdrop />
      <AbsoluteFill style={{padding: "110px 130px"}}>
        <div style={{display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 30}}>
          {tiles.map((t, i) => {
            const p = spring({frame: f - 6 - i * 6, fps, config: {damping: 16}});
            return (
              <div key={i} style={{background: C.panel, border: `1px solid ${C.line}`, borderTop: `6px solid ${C.accent}`, padding: "34px 36px", opacity: p, transform: `scale(${0.85 + 0.15 * p})`}}>
                <div style={{fontFamily: HEAD, fontSize: 86, color: C.ink, lineHeight: 1}}>{t.v}</div>
                <div style={{fontFamily: BODY, fontSize: 30, color: C.muted, marginTop: 12}}>{t.l}</div>
              </div>
            );
          })}
        </div>
        <Fade from={90}>
          <div style={{marginTop: 90, display: "flex", alignItems: "flex-end", justifyContent: "space-between"}}>
            <div>
              <div style={{fontFamily: HEAD, fontSize: 120, color: C.ink, lineHeight: 0.95}}>
                TAP <span style={{color: C.accent}}>STORM</span>
              </div>
              <div style={{fontFamily: BODY, fontSize: 38, color: C.muted, marginTop: 14}}>Thank you for watching.</div>
            </div>
            <div style={{textAlign: "right", fontFamily: MONO, fontSize: 26, color: C.muted, lineHeight: 1.7}}>
              Muhammad Hammad · Ahmad Murtaza
              <br />
              CE-408 Cloud and Distributed Computing
              <br />
              github.com/MuhammadHammad9/Hydra
            </div>
          </div>
        </Fade>
      </AbsoluteFill>
      <Sfx name="whoosh" at={4} volume={0.4} />
    </AbsoluteFill>
  );
};

/* =========================================================== BLOCK DIAGRAM */
export const Block: React.FC = () => (
  <AbsoluteFill style={{background: "#fff"}}>
    <Camera
      vw={1920}
      vh={1080}
      srcW={1760}
      srcH={896}
      keys={[
        {f: 0, x: 880, y: 448, k: 1.08},
        {f: 30, x: 880, y: 448, k: 1.08},
        {f: 55, x: 300, y: 440, k: 1.6},
        {f: 130, x: 300, y: 440, k: 1.6},
        {f: 155, x: 975, y: 290, k: 1.7},
        {f: 230, x: 975, y: 290, k: 1.7},
        {f: 255, x: 975, y: 590, k: 1.6},
        {f: 290, x: 975, y: 590, k: 1.6},
        {f: 310, x: 1490, y: 250, k: 1.6},
        {f: 345, x: 1490, y: 250, k: 1.6},
        {f: 360, x: 880, y: 448, k: 1.08},
      ]}
    >
      <Img src={staticFile("img/block.png")} style={{width: 1760, height: 896}} />
    </Camera>
  </AbsoluteFill>
);

/* =========================================================== THE LIFE OF ONE TAP */
export const TapSequence: React.FC = () => (
  <AbsoluteFill style={{background: "#fff"}}>
    <Camera
      vw={1920}
      vh={1080}
      srcW={1760}
      srcH={896}
      keys={[
        {f: 0, x: 880, y: 448, k: 1.08},
        {f: 25, x: 880, y: 448, k: 1.08},
        {f: 50, x: 520, y: 280, k: 1.6},
        {f: 120, x: 520, y: 280, k: 1.6},
        {f: 145, x: 1090, y: 440, k: 1.6},
        {f: 260, x: 1090, y: 440, k: 1.6},
        {f: 285, x: 1000, y: 570, k: 1.4},
        {f: 320, x: 1000, y: 570, k: 1.4},
        {f: 345, x: 1450, y: 740, k: 1.55},
        {f: 400, x: 1450, y: 740, k: 1.55},
        {f: 420, x: 880, y: 448, k: 1.08},
      ]}
    >
      <Img src={staticFile("img/tap-sequence.png")} style={{width: 1760, height: 896}} />
    </Camera>
  </AbsoluteFill>
);

/* =========================================================== TUNING */
const ResultBar: React.FC<{at: number; label: string; score: string; wins: number; of: number; color: string; who: string}> = ({at, label, score, wins, of, color, who}) => {
  const f = useFrame();
  const p = interpolate(f, [at, at + 40], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
  return (
    <div style={{display: "flex", alignItems: "center", marginBottom: 44, opacity: Math.min(1, p * 3)}}>
      <div style={{width: 520, fontFamily: BODY, fontWeight: 800, fontSize: 38, color: C.ink}}>{label}</div>
      <div style={{display: "flex", gap: 14}}>
        {Array.from({length: of}).map((_, i) => {
          const on = p * of > i;
          return (
            <div
              key={i}
              style={{
                width: 120,
                height: 70,
                background: on ? color : "#ffffff10",
                border: `2px solid ${on ? color : C.line}`,
                transform: `scale(${on ? 1 : 0.9})`,
                boxShadow: on ? `0 0 30px ${color}55` : "none",
              }}
            />
          );
        })}
      </div>
      <div style={{marginLeft: 34, fontFamily: HEAD, fontSize: 56, color: C.ink, opacity: interpolate(f, [at + 30, at + 45], [0, 1], clamp)}}>
        {score} <span style={{fontFamily: MONO, fontSize: 26, color}}>{who} won {Math.round(p * wins)} of {of}</span>
      </div>
    </div>
  );
};

export const Tuning: React.FC = () => {
  const chips = ["THRESHOLD_MS 500", "BREACH_SECONDS 40", "WORK_MS 50", "HEAVY_MULT 5", "15 s warm-up + 60 s battle"];
  return (
    <AbsoluteFill>
      <Backdrop />
      <AbsoluteFill style={{padding: "110px 130px"}}>
        <Fade from={0}>
          <Kicker>Measured on AWS · every round from 2 pods</Kicker>
          <div style={{fontFamily: HEAD, fontSize: 80, color: C.ink, marginTop: 12}}>Close games, by design.</div>
        </Fade>
        <div style={{display: "flex", gap: 16, marginTop: 40, flexWrap: "wrap"}}>
          {chips.map((c, i) => (
            <Fade key={c} from={20 + i * 8} y={12}>
              <div style={{fontFamily: MONO, fontSize: 24, color: C.ink, border: `1px solid ${C.line}`, background: C.panel, padding: "10px 18px"}}>{c}</div>
            </Fade>
          ))}
        </div>
        <div style={{marginTop: 80}}>
          <ResultBar at={120} label="5 bots, no power-ups" score="3–0" wins={3} of={3} color={C.blue} who="cloud" />
          <ResultBar at={200} label="5 bots with power-ups" score="0–4" wins={4} of={4} color={C.accent} who="players" />
        </div>
        <Fade from={280}>
          <div style={{display: "flex", gap: 18, alignItems: "center", fontFamily: BODY, fontSize: 32, color: C.muted, marginTop: 20}}>
            <span style={{fontFamily: MONO, fontSize: 22, color: C.yellow, border: `1px solid ${C.yellow}`, padding: "6px 12px"}}>[M] MODEL</span>
            A flash-sale simulator, calibrated on real rounds, lets us try a change before we pay for it.
          </div>
        </Fade>
      </AbsoluteFill>
      <Sfx name="switch" at={120} volume={0.2} />
      <Sfx name="switch" at={200} volume={0.2} />
    </AbsoluteFill>
  );
};

/* =========================================================== TIME TO DETECT, TIME TO RECOVER */
export const HealingDetail: React.FC = () => {
  const f = useFrame();
  const rows = [
    {label: "Pod deleted", tc: "TC-K-10", detect: 3.1, recover: 12.8},
    {label: "Worker terminated", tc: "TC-L-09", detect: 2.0, recover: 29.6},
    {label: "Board restarted", tc: "TC-U-16", detect: 0, recover: 2.4},
  ];
  const max = 32;
  const W = 950;
  const hi = interpolate(f, [150, 165], [0, 1], clamp);
  return (
    <AbsoluteFill>
      <Backdrop tint={C.blue} />
      <AbsoluteFill style={{padding: "110px 130px"}}>
        <Fade from={0}>
          <Kicker color={C.blue}>Measured by the board · from the moment Kubernetes reports it</Kicker>
          <div style={{fontFamily: HEAD, fontSize: 80, color: C.ink, marginTop: 12}}>Time to detect. Time to recover.</div>
        </Fade>
        <div style={{marginTop: 90}}>
          {rows.map((r, i) => {
            const at = 30 + i * 30;
            const p = interpolate(f, [at, at + 40], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
            const focus = i === 1 ? 1 : 1 - 0.55 * hi;
            return (
              <div key={r.label} style={{display: "flex", alignItems: "center", marginBottom: 54, opacity: focus}}>
                <div style={{width: 420}}>
                  <div style={{fontFamily: BODY, fontWeight: 800, fontSize: 38, color: C.ink}}>{r.label}</div>
                  <div style={{fontFamily: MONO, fontSize: 22, color: C.muted, marginTop: 4}}>{r.tc}</div>
                </div>
                <div style={{position: "relative", width: W, height: 64, background: "#ffffff08"}}>
                  <div style={{position: "absolute", left: 0, top: 0, height: 64, width: (W * r.recover * p) / max, background: "#93c5fd55"}} />
                  <div style={{position: "absolute", left: 0, top: 0, height: 64, width: (W * r.detect * p) / max, background: C.blue}} />
                </div>
                <div style={{marginLeft: 28, fontFamily: HEAD, fontSize: 54, color: C.ink, opacity: p, whiteSpace: "nowrap"}}>
                  <Count from={at} to={r.recover} dur={40} decimals={1} suffix=" s" />
                </div>
              </div>
            );
          })}
        </div>
        <div style={{display: "flex", gap: 40, fontFamily: MONO, fontSize: 26, color: C.muted, marginLeft: 420}}>
          <span>
            <span style={{color: C.blue}}>■</span> time to detect
          </span>
          <span>
            <span style={{color: "#93c5fd"}}>■</span> time to recover
          </span>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* =========================================================== COST AND LESSONS */
export const Cost: React.FC = () => {
  const limits = [
    ["One control plane", "the k3s server is a single machine"],
    ["Plain HTTP", "no certificate or domain on the load balancer"],
    ["One Redis, in memory", "a restart keeps players, not the round"],
    ["One role for all nodes", "it can only write results/ in S3"],
  ];
  return (
    <AbsoluteFill>
      <Backdrop />
      <div style={{position: "absolute", left: 130, top: 120, width: 720}}>
        <Fade from={20}>
          <Kicker>Running cost (estimate)</Kicker>
          <div style={{fontFamily: HEAD, fontSize: 108, color: C.ink, lineHeight: 1.05, marginTop: 10, whiteSpace: "nowrap"}}>
            ≈ $0.10<span style={{fontSize: 50, color: C.muted}}> / hour</span>
          </div>
        </Fade>
        <Fade from={90} style={{marginTop: 70}}>
          <Kicker color={C.green}>terraform destroy</Kicker>
          <div style={{fontFamily: HEAD, fontSize: 120, color: C.ink, lineHeight: 1.05, marginTop: 10}}>
            42 <span style={{color: C.accent}}>→</span> 0
          </div>
          <div style={{fontFamily: BODY, fontSize: 30, color: C.muted, marginTop: 10}}>resources; every empty-list check prints []</div>
        </Fade>
      </div>
      <div style={{position: "absolute", left: 900, top: 120, width: 900}}>
        <Fade from={170}>
          <Kicker color={C.yellow}>Honest limits · conscious trade-offs</Kicker>
        </Fade>
        <div style={{marginTop: 34}}>
          {limits.map(([a, b], i) => (
            <Fade key={a} from={180 + i * 22} y={18}>
              <div style={{borderLeft: `6px solid ${C.yellow}`, background: C.panel, padding: "18px 26px", marginBottom: 20}}>
                <div style={{fontFamily: BODY, fontWeight: 800, fontSize: 36, color: C.ink}}>{a}</div>
                <div style={{fontFamily: BODY, fontSize: 26, color: C.muted, marginTop: 4}}>{b}</div>
              </div>
            </Fade>
          ))}
        </div>
        <Fade from={300}>
          <div style={{fontFamily: MONO, fontSize: 24, color: C.muted, marginTop: 14}}>Each one is a decision record in decision.md, with its reason.</div>
        </Fade>
      </div>
    </AbsoluteFill>
  );
};
