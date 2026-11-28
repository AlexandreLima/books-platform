import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme, TimelineScene } from "../schema";
import { KineticText } from "../components/KineticText";

// self_check / recap: itens entram um a um com "check".
export const ChecklistScene: React.FC<{ scene: TimelineScene; theme: Theme }> = ({ scene, theme }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const items = scene.checklist ?? [];
  const step = Math.max(12, Math.floor((durationInFrames * 0.7) / Math.max(items.length, 1)));
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 28, width: "70%" }}>
      {scene.on_screen_text && <KineticText text={scene.on_screen_text} theme={theme} size={72} />}
      {items.map((item, i) => {
        const s = spring({ frame: frame - 15 - i * step, fps, config: { damping: 15 } });
        return (
          <div key={i} style={{ display: "flex", alignItems: "center", gap: 24, opacity: s, transform: `scale(${0.9 + s * 0.1})` }}>
            <div style={{ width: 54, height: 54, borderRadius: 14, background: theme.accent, color: theme.background,
              fontSize: 40, fontWeight: 900, display: "flex", alignItems: "center", justifyContent: "center" }}>✓</div>
            <span style={{ fontFamily: theme.font_body, fontSize: 46, color: theme.text, fontWeight: 600 }}>{item}</span>
          </div>
        );
      })}
    </div>
  );
};
