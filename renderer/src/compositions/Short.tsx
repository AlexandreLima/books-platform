import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { Music } from "../components/Music";
import { SceneTrack } from "../components/SceneTrack";
import { Timeline } from "../schema";

// Short vertical 9:16 (1080x1920, ≤ 59 s). O pipeline monta o timeline: gancho + cenas escolhidas + CTA.
export const Short: React.FC<Timeline> = ({ theme, scenes, music_src, ducking_db, title }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const ctaOpacity = interpolate(frame, [durationInFrames - 3 * fps, durationInFrames - 2 * fps], [0, 1], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  return (
    <AbsoluteFill style={{ background: theme.background }}>
      <Music src={music_src} duckingDb={ducking_db} />
      <SceneTrack scenes={scenes} theme={theme} vertical />
      {/* faixa superior com o livro (área segura: evita os 15% inferiores, onde fica a UI do YouTube) */}
      <div style={{
        position: "absolute", top: 120, left: 60, right: 60, textAlign: "center", fontFamily: theme.font_heading,
        fontSize: 44, fontWeight: 700, color: theme.primary, letterSpacing: 2, textTransform: "uppercase",
      }}>{title}</div>
      <div style={{
        position: "absolute", top: 210, left: 60, right: 60, opacity: ctaOpacity, textAlign: "center",
        background: theme.primary, color: theme.background, borderRadius: 28, padding: "28px 20px",
        fontFamily: theme.font_body, fontSize: 52, fontWeight: 800,
      }}>Resumo completo no canal ▶</div>
    </AbsoluteFill>
  );
};
