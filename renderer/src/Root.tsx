import React from "react";
import { CalculateMetadataFunction, Composition, Still } from "remotion";
import { MainVideo } from "./compositions/MainVideo";
import { Short } from "./compositions/Short";
import { Thumbnail, thumbnailSchema } from "./compositions/Thumbnail";
import { sampleMain, sampleShort } from "./sample";
import { Timeline, timelineSchema } from "./schema";

// Duração e tamanho vêm do timeline.json passado com --props.
const fromTimeline: CalculateMetadataFunction<Timeline> = ({ props }) => ({
  durationInFrames: props.duration_frames,
  fps: props.fps,
  width: props.width,
  height: props.height,
});

export const Root: React.FC = () => (
  <>
    <Composition
      id="MainVideo"
      component={MainVideo}
      schema={timelineSchema}
      defaultProps={sampleMain}
      calculateMetadata={fromTimeline}
      durationInFrames={sampleMain.duration_frames}
      fps={30}
      width={1920}
      height={1080}
    />
    <Composition
      id="Short"
      component={Short}
      schema={timelineSchema}
      defaultProps={sampleShort}
      calculateMetadata={fromTimeline}
      durationInFrames={sampleShort.duration_frames}
      fps={30}
      width={1080}
      height={1920}
    />
    <Still
      id="Thumbnail"
      component={Thumbnail}
      schema={thumbnailSchema}
      defaultProps={{ title: "Vencer sem lutar", subtitle: "A Arte da Guerra", variant: 0, theme: sampleMain.theme, emphasis: "lutar", badge: "Resumo em 4 min" }}
      width={1280}
      height={720}
    />
  </>
);
