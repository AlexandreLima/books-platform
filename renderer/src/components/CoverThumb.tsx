import React from "react";
import { Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Cover, Theme } from "../schema";

// Miniatura da capa num canto, como referência de resenha (o espectador reconhece o livro).
// Entra com giro 3D e um brilho que passa uma vez. Pequena, por poucos segundos (janelas vindas do pipeline) e sem alterar a imagem: nunca vira fundo.
const Card: React.FC<{ src: string; duration: number; theme: Theme; height: number }> = ({ src, duration, theme, height }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  // Entrada: gira em 3D de -55° até uma leve inclinação de livro em pé (-8°) e cresce com mola.
  const enter = spring({ frame, fps, config: { damping: 13, mass: 0.8 } });
  const exitStart = Math.max(0, duration - 12);
  const exit = interpolate(frame, [exitStart, duration], [0, 1], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  const rotateY = interpolate(enter, [0, 1], [-55, -8]) + exit * 50;
  const scale = interpolate(enter, [0, 1], [0.7, 1]) - exit * 0.15;
  const opacity = Math.min(interpolate(enter, [0, 0.35], [0, 1], { extrapolateRight: "clamp" }), 1 - exit);
  // Brilho: uma faixa de luz atravessa a capa uma vez, logo depois de ela assentar (~0,4 s a 1,2 s).
  const shine = interpolate(frame, [12, 36], [-60, 160], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ perspective: 900, opacity }}>
      <div style={{
        transform: `rotateY(${rotateY}deg) scale(${scale})`, transformOrigin: "right center",
        padding: 6, background: theme.surface, borderRadius: 10,
        boxShadow: `${-12 + enter * 4}px 16px 36px rgba(0,0,0,0.45)`,
        position: "relative", overflow: "hidden",
      }}>
        <Img src={staticFile(src)} style={{ height, width: "auto", display: "block", borderRadius: 6 }} />
        <div style={{
          position: "absolute", inset: 0, pointerEvents: "none",
          background: `linear-gradient(105deg, transparent ${shine - 25}%, rgba(255,255,255,0.55) ${shine}%, transparent ${shine + 25}%)`,
          mixBlendMode: "screen",
        }} />
      </div>
    </div>
  );
};

export const CoverThumb: React.FC<{ cover?: Cover | null; theme: Theme; vertical?: boolean }> = ({
  cover, theme, vertical = false,
}) => {
  if (!cover) return null;
  // 16:9: canto superior direito, abaixo da barra de progresso. 9:16: à direita, abaixo da faixa do livro.
  const pos: React.CSSProperties = vertical ? { top: 230, right: 50 } : { top: 44, right: 56 };
  return (
    <>
      {cover.windows.map(([from, duration]) => (
        <Sequence key={from} from={from} durationInFrames={duration} name="miniatura da capa" layout="none">
          <div style={{ position: "absolute", ...pos }}>
            <Card src={cover.src} duration={duration} theme={theme} height={vertical ? 340 : 290} />
          </div>
        </Sequence>
      ))}
    </>
  );
};
