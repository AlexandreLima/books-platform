import React from "react";
import { useCurrentFrame } from "remotion";
import { Theme, TimelineScene } from "../schema";

// Legenda palavra a palavra: mostra uma janela de ~7 palavras e destaca a palavra atual.
export const KaraokeCaption: React.FC<{ words: TimelineScene["words"]; theme: Theme; big?: boolean }> = ({
  words, theme, big = false,
}) => {
  const frame = useCurrentFrame();
  if (words.length === 0) return null;
  // Última palavra já iniciada: nas pausas entre palavras a legenda fica onde estava (não volta ao começo).
  let current = 0;
  for (let i = 0; i < words.length && words[i].start_frame <= frame; i++) current = i;
  const speaking = frame >= words[current].start_frame && frame < words[current].end_frame;
  const start = Math.floor(current / 7) * 7;
  const windowWords = words.slice(start, start + 7);
  return (
    <div style={{
      position: "absolute", left: "8%", right: "8%", bottom: big ? "24%" : "7%", textAlign: "center",
      fontFamily: theme.font_body, fontWeight: 800, fontSize: big ? 68 : 52, lineHeight: 1.25,
      color: theme.text, textShadow: "0 4px 18px rgba(0,0,0,.45)",
    }}>
      {windowWords.map((w, i) => {
        const active = speaking && start + i === current;
        return (
          <span key={`${w.start_frame}-${i}`} style={{
            color: active ? theme.primary : theme.text, marginRight: "0.28em",
            display: "inline-block", transform: active ? "scale(1.08)" : "none",
          }}>{w.text}</span>
        );
      })}
    </div>
  );
};
