import React from "react";
import { AbsoluteFill } from "remotion";
import { IconBadge } from "../components/IconBadge";
import { KineticText } from "../components/KineticText";
import { Theme, TimelineScene } from "../schema";
import { ChecklistScene } from "./ChecklistScene";
import { QuizScene } from "./QuizScene";

// Escolhe o visual da cena pelo tipo + layout_variant (variação entre vídeos, SDD §7).
export const SceneView: React.FC<{ scene: TimelineScene; theme: Theme; vertical?: boolean }> = ({
  scene, theme, vertical = false,
}) => {
  // No vertical o conteúdo sobe para deixar espaço à legenda (24% inferior) e à UI do YouTube.
  const center: React.CSSProperties = vertical
    ? { alignItems: "center", justifyContent: "flex-start", padding: "300px 60px 0" }
    : { alignItems: "center", justifyContent: "center", padding: 120 };

  if (scene.type === "quiz" && scene.quiz) {
    return <AbsoluteFill style={center}><QuizScene scene={scene} theme={theme} vertical={vertical} /></AbsoluteFill>;
  }
  if (scene.checklist && scene.checklist.length > 0) {
    return <AbsoluteFill style={center}><ChecklistScene scene={scene} theme={theme} /></AbsoluteFill>;
  }

  const split = !vertical && scene.layout_variant % 2 === 1;
  return (
    <AbsoluteFill style={{ ...center, flexDirection: vertical ? "column" : split ? "row-reverse" : "column", gap: 70 }}>
      <IconBadge src={scene.asset_src} query={scene.visual.query} theme={theme} size={vertical ? 420 : 340} />
      {scene.on_screen_text && (
        <KineticText text={scene.on_screen_text} theme={theme} emphasis={scene.emphasis_words} size={vertical ? 96 : 104} />
      )}
    </AbsoluteFill>
  );
};
