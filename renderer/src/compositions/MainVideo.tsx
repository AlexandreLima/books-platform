import React from "react";
import { AbsoluteFill } from "remotion";
import { Music } from "../components/Music";
import { ProgressBar } from "../components/ProgressBar";
import { SceneTrack } from "../components/SceneTrack";
import { Timeline } from "../schema";

// Vídeo principal 16:9 (1920x1080).
export const MainVideo: React.FC<Timeline> = ({ theme, scenes, chapters, music_src, ducking_db }) => (
  <AbsoluteFill style={{ background: theme.background }}>
    <Music src={music_src} duckingDb={ducking_db} />
    <SceneTrack scenes={scenes} theme={theme} />
    <ProgressBar chapters={chapters} theme={theme} />
  </AbsoluteFill>
);
