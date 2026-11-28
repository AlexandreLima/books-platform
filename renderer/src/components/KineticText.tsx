import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../schema";

// Texto de destaque (on_screen_text): entra palavra por palavra com mola.
export const KineticText: React.FC<{ text: string; theme: Theme; emphasis?: string[]; size?: number }> = ({
  text, theme, emphasis = [], size = 110,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = text.split(" ").filter(Boolean);
  const isEmph = (t: string) => emphasis.some((e) => t.toLowerCase().includes(e.toLowerCase()));
  return (
    <div style={{ fontFamily: theme.font_heading, fontSize: size, fontWeight: 800, textAlign: "center", lineHeight: 1.1 }}>
      {tokens.map((t, i) => {
        const s = spring({ frame: frame - i * 4, fps, config: { damping: 14 } });
        return (
          <span key={i} style={{
            display: "inline-block", marginRight: "0.25em", opacity: s,
            transform: `translateY(${(1 - s) * 40}px)`, color: isEmph(t) ? theme.primary : theme.text,
          }}>{t}</span>
        );
      })}
    </div>
  );
};
