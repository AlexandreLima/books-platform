import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";

// Movimento contínuo de "câmera" (zoom lento + deslocamento): nada fica parado na tela.
// A direção muda com `seed` para que cenas seguidas não se mexam igual. Só transform: custo de render baixo.
export const CameraMove: React.FC<{ duration: number; seed: number; children: React.ReactNode }> = ({
  duration, seed, children,
}) => {
  const frame = useCurrentFrame();
  const t = interpolate(frame, [0, Math.max(1, duration)], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const zoomIn = seed % 2 === 0;
  const scale = zoomIn ? 1 + 0.06 * t : 1.06 - 0.06 * t;
  const dirs = [[1, 0], [-1, 0], [0, 1], [0, -1]];
  const [dx, dy] = dirs[seed % dirs.length];
  const shift = 24 * (t - 0.5);
  return (
    <AbsoluteFill style={{ transform: `translate(${dx * shift}px, ${dy * shift}px) scale(${scale})` }}>
      {children}
    </AbsoluteFill>
  );
};
