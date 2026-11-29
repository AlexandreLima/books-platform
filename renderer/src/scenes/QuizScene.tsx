import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme, TimelineScene } from "../schema";

// Pergunta -> opções entram em sequência -> contagem de 5 s -> revelação da resposta.
// O pipeline insere 5 s de silêncio entre a pergunta e a revelação narrada: a revelação na tela
// acontece na primeira palavra depois dessa pausa (maior intervalo entre palavras, se ≥ 3 s).
const revealFrame = (scene: TimelineScene, fps: number): number | null => {
  let best = { gap: 0, at: -1 };
  for (let i = 1; i < scene.words.length; i++) {
    const gap = scene.words[i].start_frame - scene.words[i - 1].end_frame;
    if (gap > best.gap) best = { gap, at: scene.words[i].start_frame - scene.start_frame };
  }
  return best.gap >= 3 * fps ? best.at : null;
};

export const QuizScene: React.FC<{ scene: TimelineScene; theme: Theme; vertical?: boolean }> = ({
  scene, theme, vertical = false,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const quiz = scene.quiz!;
  const revealAt = revealFrame(scene, fps) ?? 7 * fps;
  const countdownStart = Math.max(0, revealAt - 5 * fps);
  const secondsLeft = Math.max(0, Math.ceil((revealAt - frame) / fps));
  const revealed = frame >= revealAt;
  const ring = interpolate(frame, [countdownStart, revealAt], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 36, width: vertical ? "86%" : "70%" }}>
      <div style={{
        fontFamily: theme.font_heading, fontWeight: 800, color: theme.text, textAlign: "center", lineHeight: 1.12,
        fontSize: vertical ? (quiz.question.length > 70 ? 54 : 62) : 64,
      }}>
        {quiz.question}
      </div>
      {quiz.options.map((opt, i) => {
        const s = spring({ frame: frame - 10 - i * 8, fps, config: { damping: 14 } });
        const correct = i === quiz.correct_index;
        const bg = revealed ? (correct ? theme.accent : theme.surface) : theme.surface;
        return (
          <div key={i} style={{
            width: "100%", padding: "26px 36px", borderRadius: 24, background: bg, opacity: revealed && !correct ? 0.45 : s,
            transform: `translateX(${(1 - s) * -80}px)`, fontFamily: theme.font_body, fontSize: vertical ? 48 : 48,
            fontWeight: 700, color: revealed && correct ? theme.background : theme.text,
          }}>
            {String.fromCharCode(65 + i)}) {opt}
          </div>
        );
      })}
      {!revealed && frame >= countdownStart && (
        <svg width={140} height={140} viewBox="0 0 140 140">
          <circle cx={70} cy={70} r={60} stroke={theme.surface} strokeWidth={12} fill="none" />
          <circle cx={70} cy={70} r={60} stroke={theme.primary} strokeWidth={12} fill="none"
            strokeDasharray={2 * Math.PI * 60} strokeDashoffset={(1 - ring) * 2 * Math.PI * 60}
            transform="rotate(-90 70 70)" />
          <text x={70} y={86} textAnchor="middle" fontSize={52} fontWeight={800} fill={theme.text}>{secondsLeft}</text>
        </svg>
      )}
    </div>
  );
};
