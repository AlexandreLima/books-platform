import React from "react";
import { AbsoluteFill, Img, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { ShortCoverProps, Theme } from "../schema";

// Capa do Short: o 1º quadro precisa parar o scroll no feed (e é a thumbnail do Short).
// Fundo navy do personagem, 2–4 palavras ENORMES em caixa alta (fonte sem serifa, peso 900) com contorno preto (a última na cor de destaque),
// o nome do livro numa faixa branca e o personagem do canal grande embaixo. Sem fade de entrada: o quadro 0 já
// está completo. Só um zoom lento e, no fim do gancho, um corte rápido para as cenas.
const BG = "#0C111F";
const OUT_FRAMES = 6;

const fontSize = (text: string) => {
  const longest = Math.max(...text.split(" ").map((w) => w.length));
  const base = text.length <= 10 ? 200 : text.length <= 16 ? 172 : text.length <= 24 ? 148 : 124;
  return Math.min(base, Math.floor(1280 / Math.max(longest, 1))); // a palavra mais longa cabe numa linha
};

const Inner: React.FC<{ cover: ShortCoverProps; theme: Theme }> = ({ cover, theme }) => {
  const frame = useCurrentFrame();
  const d = cover.duration_frames;
  const zoom = interpolate(frame, [0, d], [1, 1.07], { extrapolateRight: "clamp" });
  const out = interpolate(frame, [d - OUT_FRAMES, d], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const words = cover.text.toUpperCase().split(/\s+/).filter(Boolean);
  const size = fontSize(cover.text);
  const stroke = Math.round(size / 16);
  const hasCharacter = Boolean(cover.character_src);
  return (
    <AbsoluteFill style={{ background: BG, opacity: out }}>
      <AbsoluteFill style={{
        background: `radial-gradient(circle at 50% 72%, ${theme.primary}88 0%, ${theme.primary}00 55%), radial-gradient(circle at 50% 18%, ${cover.accent}33 0%, ${cover.accent}00 45%)`,
      }} />
      {hasCharacter && (
        <Img src={staticFile(cover.character_src!)} style={{
          position: "absolute", width: 1240, height: 1240, left: -80, bottom: -120, mixBlendMode: "lighten",
          transform: `scale(${zoom})`, transformOrigin: "50% 100%",
        }} />
      )}
      <div style={{
        position: "absolute", left: 50, right: 50, top: hasCharacter ? 170 : 560, display: "flex", flexDirection: "column",
        alignItems: "center", gap: 34, transform: `scale(${2 - zoom})`, transformOrigin: "50% 0%",
      }}>
        <div style={{
          fontFamily: theme.font_body, fontWeight: 900, fontSize: size, lineHeight: 0.95, letterSpacing: -4,
          textAlign: "center", WebkitTextStroke: `${stroke}px #000000`, paintOrder: "stroke fill",
          textShadow: `0 ${stroke}px ${stroke * 3}px rgba(0,0,0,.6)`,
        }}>
          {words.map((w, i) => (
            <span key={i} style={{ color: i === words.length - 1 ? cover.accent : "#FFFFFF" }}>{w}{" "}</span>
          ))}
        </div>
        <div style={{
          background: "#FFFFFF", color: BG, fontFamily: theme.font_heading, fontWeight: 900, fontSize: cover.book.length > 26 ? 40 : 50,
          padding: "14px 34px", borderRadius: 14, letterSpacing: 1, textTransform: "uppercase", maxWidth: 960,
          whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", boxShadow: `10px 10px 0 ${cover.accent}`,
        }}>{cover.book}</div>
      </div>
    </AbsoluteFill>
  );
};

export const ShortCover: React.FC<{ cover?: ShortCoverProps | null; theme: Theme }> = ({ cover, theme }) =>
  cover ? (
    <Sequence from={0} durationInFrames={cover.duration_frames} layout="none">
      <Inner cover={cover} theme={theme} />
    </Sequence>
  ) : null;
