import React from "react";
import { Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Cover, Theme } from "../schema";

// Miniatura da capa num canto, como referência de resenha (o espectador reconhece o livro).
// Pequena, por poucos segundos (janelas vindas do pipeline) e sem alterar a imagem: nunca vira fundo.
const Card: React.FC<{ src: string; duration: number; theme: Theme; height: number }> = ({ src, duration, theme, height }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 14 } });
  const exit = interpolate(frame, [Math.max(0, duration - 10), duration], [1, 0], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  return (
    <div style={{
      opacity: Math.min(enter, exit), transform: `translateY(${(1 - enter) * -30}px)`,
      padding: 6, background: theme.surface, borderRadius: 10, boxShadow: "0 10px 30px rgba(0,0,0,0.35)",
    }}>
      <Img src={staticFile(src)} style={{ height, width: "auto", display: "block", borderRadius: 6 }} />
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
            <Card src={cover.src} duration={duration} theme={theme} height={vertical ? 300 : 250} />
          </div>
        </Sequence>
      ))}
    </>
  );
};
