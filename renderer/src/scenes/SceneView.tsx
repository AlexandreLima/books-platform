import React from "react";
import { AbsoluteFill, Sequence, useVideoConfig } from "remotion";
import { Highlight } from "../components/Highlight";
import { IconBadge } from "../components/IconBadge";
import { KineticText } from "../components/KineticText";
import { Sfx } from "../components/Sfx";
import { Theme, TimelineScene } from "../schema";
import { ChecklistScene } from "./ChecklistScene";
import { QuizScene } from "./QuizScene";

// Ritmo de cortes (SDD §7): dentro de uma cena o visual muda a cada ~4 s ("batidas"), alternando
// composições. A 1ª batida mostra sempre o on_screen_text inteiro (no hook, ele espelha a thumbnail).
export const BEAT_SECONDS = 4;

type Beat = { from: number; duration: number; kind: Composition };
type Composition = "stack" | "split" | "focus";

export const sceneBeats = (scene: TimelineScene, fps: number, vertical: boolean): Beat[] => {
  const n = Math.max(1, Math.round(scene.duration_frames / (BEAT_SECONDS * fps)));
  const cycle: Composition[] = vertical ? ["focus", "stack"] : ["focus", "split", "stack"];
  const offset = scene.layout_variant % cycle.length;
  const base = Math.floor(scene.duration_frames / n);
  const kinds: Composition[] = [!vertical && scene.layout_variant % 2 === 1 ? "split" : "stack"];
  for (let i = 1, k = offset; i < n; i++, k++) {
    if (cycle[k % cycle.length] === kinds[i - 1]) k++; // nunca a mesma composição duas batidas seguidas
    kinds.push(cycle[k % cycle.length]);
  }
  return kinds.map((kind, i) => ({
    from: i * base,
    duration: i === n - 1 ? scene.duration_frames - i * base : base,
    kind,
  }));
};

// Palavra da batida de foco: alterna as emphasis_words; sem elas, usa o on_screen_text curto.
const focusWord = (scene: TimelineScene, i: number): string | null => {
  if (scene.emphasis_words.length > 0) return scene.emphasis_words[i % scene.emphasis_words.length];
  const words = scene.on_screen_text.split(" ").filter(Boolean);
  return words.length > 0 && words.length <= 3 ? scene.on_screen_text : null;
};

const Composed: React.FC<{
  scene: TimelineScene; theme: Theme; vertical: boolean; kind: Composition; index: number; focusIndex: number;
}> = ({ scene, theme, vertical, kind, index, focusIndex }) => {
  const center: React.CSSProperties = vertical
    ? { alignItems: "center", justifyContent: "flex-start", padding: "300px 60px 0" }
    : { alignItems: "center", justifyContent: "center", padding: 120 };
  const word = kind === "focus" ? focusWord(scene, focusIndex) : null;
  if (word) {
    return (
      <AbsoluteFill style={{ ...center, flexDirection: "column", gap: 50 }}>
        <IconBadge src={scene.asset_src} query={scene.visual.query} theme={theme} size={vertical ? 300 : 220} />
        <Highlight word={word} theme={theme} size={vertical ? 130 : 170} />
      </AbsoluteFill>
    );
  }
  const split = kind === "split" && !vertical;
  return (
    <AbsoluteFill style={{ ...center, flexDirection: split ? (index % 2 ? "row" : "row-reverse") : "column", gap: 70 }}>
      <IconBadge src={scene.asset_src} query={scene.visual.query} theme={theme} size={vertical ? 420 : 340} />
      {scene.on_screen_text && (
        <KineticText text={scene.on_screen_text} theme={theme} emphasis={scene.emphasis_words} size={vertical ? 96 : 104} />
      )}
    </AbsoluteFill>
  );
};

// Escolhe o visual da cena pelo tipo + layout_variant (variação entre vídeos, SDD §7).
export const SceneView: React.FC<{ scene: TimelineScene; theme: Theme; vertical?: boolean }> = ({
  scene, theme, vertical = false,
}) => {
  const { fps } = useVideoConfig();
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

  const beats = sceneBeats(scene, fps, vertical);
  return (
    <>
      {beats.map((beat, i) => (
        <Sequence key={i} from={beat.from} durationInFrames={beat.duration} name={`batida ${i + 1} · ${beat.kind}`}>
          <Composed
            scene={scene} theme={theme} vertical={vertical} kind={beat.kind} index={i}
            focusIndex={beats.slice(0, i).filter((b) => b.kind === "focus").length}
          />
          {i > 0 && <Sfx name="pop" />}
        </Sequence>
      ))}
    </>
  );
};
