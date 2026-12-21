import React from "react";
import {Composition} from "remotion";
import {linearTiming, TransitionSeries} from "@remotion/transitions";
import {fade} from "@remotion/transitions/fade";
import {slide} from "@remotion/transitions/slide";
import {wipe} from "@remotion/transitions/wipe";
import {
  Admin,
  Architecture,
  Battle,
  Healing,
  IaC,
  Idea,
  Intro,
  Join,
  Loops,
  Monitoring,
  Outro,
  Quality,
  Results,
  Security,
} from "./scenes";
import {Banner} from "./ui";

const T = 18; // transition length in frames
const BANNER = 84;

const SCENES: {banner?: [string, string, string]; dur: number; el: React.ReactNode}[] = [
  {banner: ["01", "The idea", "A game where the audience is the load test."], dur: 270, el: <Idea />},
  {banner: ["02", "Architecture", "Everything the game runs on, inside one AWS VPC."], dur: 570, el: <Architecture />},
  {banner: ["03", "Infrastructure as code", "Terraform builds it. kubectl deploys it."], dur: 360, el: <IaC />},
  {banner: ["04", "Join the game", "Real phones, real requests, live on AWS."], dur: 300, el: <Join />},
  {dur: 480, el: <Admin />},
  {banner: ["05", "The battle", "A crowd against a Kubernetes autoscaler."], dur: 1537, el: <Battle />},
  {banner: ["06", "Results", "Awards on screen, the round saved to S3."], dur: 600, el: <Results />},
  {banner: ["07", "Two scaling loops", "Pods in seconds. Machines in minutes."], dur: 510, el: <Loops />},
  {banner: ["08", "Self-healing", "We broke it on purpose and timed the recovery."], dur: 300, el: <Healing />},
  {banner: ["09", "Monitoring", "CloudWatch dashboard and e-mail alarms."], dur: 330, el: <Monitoring />},
  {banner: ["10", "Security", "Least privilege, isolated data, a locked admin."], dur: 420, el: <Security />},
  {banner: ["11", "Quality", "Every claim backed by a test or a log."], dur: 300, el: <Quality />},
];

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const presentations: (() => any)[] = [
  () => wipe({direction: "from-left"}),
  () => slide({direction: "from-right"}),
  () => fade(),
];

const Demo: React.FC = () => {
  const items: React.ReactNode[] = [];
  let i = 0;
  const push = (key: string, dur: number, el: React.ReactNode) => {
    if (items.length) {
      const p = presentations[i++ % presentations.length]();
      items.push(<TransitionSeries.Transition key={key + "-t"} presentation={p} timing={linearTiming({durationInFrames: T})} />);
    }
    items.push(
      <TransitionSeries.Sequence key={key} durationInFrames={dur}>
        {el}
      </TransitionSeries.Sequence>,
    );
  };
  push("intro", 240, <Intro />);
  SCENES.forEach((s, n) => {
    if (s.banner) push("b" + n, BANNER, <Banner index={s.banner[0]} title={s.banner[1]} subtitle={s.banner[2]} />);
    push("s" + n, s.dur, s.el);
  });
  push("outro", 300, <Outro />);
  return <TransitionSeries>{items}</TransitionSeries>;
};

const banners = SCENES.filter((s) => s.banner).length;
const sceneCount = 2 + SCENES.length + banners;
export const TOTAL = 240 + 300 + SCENES.reduce((a, s) => a + s.dur, 0) + banners * BANNER - (sceneCount - 1) * T;

export const RemotionRoot: React.FC = () => (
  <Composition id="TapStormDemo" component={Demo} durationInFrames={TOTAL} fps={30} width={1920} height={1080} />
);
