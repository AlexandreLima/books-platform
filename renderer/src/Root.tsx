import React from "react";
import { CalculateMetadataFunction, Composition, Still } from "remotion";
import { MainVideo } from "./compositions/MainVideo";
import { CarouselSlide, carouselSchema } from "./compositions/Carousel";
import { Short } from "./compositions/Short";
import { Story, storySchema } from "./compositions/Story";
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

const THUMB = { title: "Vencer sem lutar", subtitle: "A Arte da Guerra", variant: 0, theme: sampleMain.theme, emphasis: "lutar", badge: "Resumo em 4 min" };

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
      defaultProps={THUMB}
      width={1280}
      height={720}
    />
    {/* Instagram (lem instagram prepare): slides do carrossel 4:5 e Story 9:16 */}
    <Still
      id="Carousel"
      component={CarouselSlide}
      schema={carouselSchema}
      defaultProps={{ kind: "lesson", index: 2, total: 6, title: "Vença sem precisar lutar", text: "A melhor vitória é a que evita o conflito: entenda o terreno e o outro lado antes de agir.", book: "A Arte da Guerra", author: "Sun Tzu", handle: "@falandosobrelivros", theme: sampleMain.theme }}
      width={1080}
      height={1350}
    />
    <Still
      id="Story"
      component={Story}
      schema={storySchema}
      defaultProps={{ headline: "Vídeo novo no canal!", footer: "Link na bio", handle: "@falandosobrelivros", thumbnail: THUMB }}
      width={1080}
      height={1920}
    />
  </>
);
