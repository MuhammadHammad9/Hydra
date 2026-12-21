import React from "react";
import {Audio} from "@remotion/media";
import {AbsoluteFill, Composition, staticFile} from "remotion";
import {linearTiming, TransitionSeries} from "@remotion/transitions";
import {fade} from "@remotion/transitions/fade";
import {slide} from "@remotion/transitions/slide";
import {wipe} from "@remotion/transitions/wipe";
import {
  Admin,
  Architecture,
  Battle,
  Block,
  Cost,
  FinaleChart,
  Healing,
  HealingDetail,
  IaC,
  Idea,
  Intro,
  Join,
  LoopsDiagram,
  Monitoring,
  Outro,
  Quality,
  ResultScreens,
  SavePipeline,
  Security,
  TapSequence,
  Tuning,
} from "./scenes";
import timeline from "./timeline.json";
import {Banner, Grain, ProgressBar, Subtitles, Warp} from "./ui";

type Item = {
  id: string;
  kind: "scene" | "banner";
  start: number;
  dur: number;
  banner?: string[];
  warp?: number[][];
};

const TL = timeline as unknown as {
  fps: number;
  transition: number;
  total: number;
  items: Item[];
  words: {w: string; t0: number; t1: number}[];
};

const SCENES: Record<string, React.FC> = {
  intro: Intro,
  idea: Idea,
  architecture: Architecture,
  block: Block,
  tapsequence: TapSequence,
  iac: IaC,
  join: Join,
  admin: Admin,
  battle: Battle,
  results: ResultScreens,
  save: SavePipeline,
  tuning: Tuning,
  finale: FinaleChart,
  loopsdiagram: LoopsDiagram,
  healing: Healing,
  healingdetail: HealingDetail,
  monitoring: Monitoring,
  security: Security,
  quality: Quality,
  cost: Cost,
  outro: Outro,
};

const BANNERS = TL.items.filter((i) => i.kind === "banner").length;

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const transitionFor = (from: Item, to: Item): any => {
  if (to.kind === "banner") return wipe({direction: "from-left"});
  if (from.kind === "banner") return fade();
  return slide({direction: "from-right"});
};

const Demo: React.FC = () => {
  const nodes: React.ReactNode[] = [];
  TL.items.forEach((it, i) => {
    if (i > 0) {
      nodes.push(
        <TransitionSeries.Transition
          key={it.id + "-t"}
          presentation={transitionFor(TL.items[i - 1], it)}
          timing={linearTiming({durationInFrames: TL.transition})}
        />,
      );
    }
    let el: React.ReactNode;
    if (it.kind === "banner" && it.banner) {
      el = <Banner index={it.banner[0]} of={BANNERS} title={it.banner[1]} subtitle={it.banner[2]} />;
    } else {
      const Scene = SCENES[it.id];
      el = (
        <Warp points={it.warp ?? [[0, 0], [1, 1]]}>
          <Scene />
        </Warp>
      );
    }
    nodes.push(
      <TransitionSeries.Sequence key={it.id} durationInFrames={it.dur} name={it.id}>
        {el}
      </TransitionSeries.Sequence>,
    );
  });
  const marks = TL.items.filter((i) => i.kind === "banner").map((i) => i.start);
  const intro = TL.items[0];
  const outro = TL.items[TL.items.length - 1];
  return (
    <AbsoluteFill style={{background: "#0a0b0d"}}>
      <TransitionSeries>{nodes}</TransitionSeries>
      <Subtitles words={TL.words} />
      <ProgressBar total={TL.total} marks={marks} hideBefore={intro.dur - TL.transition} hideAfter={outro.start + 30} />
      <Grain />
      <Audio src={staticFile("audio/soundtrack.wav")} />
    </AbsoluteFill>
  );
};

export const RemotionRoot: React.FC = () => (
  <Composition id="TapStormDemo" component={Demo} durationInFrames={TL.total} fps={TL.fps} width={1920} height={1080} />
);
