import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";

// Fade de entrada/saída de uma cena (8 frames).
export const Fade: React.FC<{ duration: number; children: React.ReactNode }> = ({ duration, children }) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 8, Math.max(9, duration - 8), Math.max(10, duration)], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return <AbsoluteFill style={{ opacity }}>{children}</AbsoluteFill>;
};
