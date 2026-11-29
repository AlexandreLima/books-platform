import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { Theme } from "../schema";

// Palavra em destaque com grifo que se desenha por baixo (marca-texto animado).
export const Highlight: React.FC<{ word: string; theme: Theme; size: number; delay?: number }> = ({
  word, theme, size, delay = 6,
}) => {
  const frame = useCurrentFrame();
  const grow = interpolate(frame, [delay, delay + 14], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const rise = interpolate(frame, [0, 10], [30, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const opacity = interpolate(frame, [0, 8], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ position: "relative", display: "inline-block", opacity, transform: `translateY(${rise}px)` }}>
      <div style={{
        position: "absolute", left: "-4%", bottom: "8%", height: "34%", width: `${grow * 1.08}%`,
        background: theme.accent, opacity: 0.45, borderRadius: size * 0.08,
      }} />
      <span style={{
        position: "relative", fontFamily: theme.font_heading, fontSize: size, fontWeight: 800, color: theme.text,
        lineHeight: 1.05, textAlign: "center",
      }}>{word}</span>
    </div>
  );
};
