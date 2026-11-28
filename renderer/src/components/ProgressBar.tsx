import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../schema";

// Barra de progresso no topo com marcadores de capítulo.
export const ProgressBar: React.FC<{ chapters: [number, string][]; theme: Theme }> = ({ chapters, theme }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  return (
    <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 10, background: theme.surface }}>
      <div style={{ width: `${(frame / durationInFrames) * 100}%`, height: "100%", background: theme.primary }} />
      {chapters.map(([f]) => (
        <div key={f} style={{
          position: "absolute", top: 0, left: `${(f / durationInFrames) * 100}%`, width: 4, height: "100%",
          background: theme.background,
        }} />
      ))}
    </div>
  );
};
