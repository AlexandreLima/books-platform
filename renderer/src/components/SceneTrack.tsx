import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile } from "remotion";
import { Theme, TimelineScene } from "../schema";
import { SceneView } from "../scenes/SceneView";
import { Fade } from "./Fade";
import { KaraokeCaption } from "./KaraokeCaption";

// Renderiza todas as cenas em sequência (usado pelo vídeo principal e pelos Shorts).
export const SceneTrack: React.FC<{ scenes: TimelineScene[]; theme: Theme; vertical?: boolean }> = ({
  scenes, theme, vertical = false,
}) => (
  <>
    {scenes.map((scene) => (
      <Sequence key={scene.id} from={scene.start_frame} durationInFrames={scene.duration_frames} name={`${scene.id} · ${scene.type}`}>
        <AbsoluteFill>
          <Fade duration={scene.duration_frames}>
            <SceneView scene={scene} theme={theme} vertical={vertical} />
          </Fade>
          {scene.audio_src && <Audio src={staticFile(scene.audio_src)} />}
          {/* words têm frames absolutos no timeline; convertemos para o frame local da Sequence */}
          <KaraokeCaption
            theme={theme}
            big={vertical}
            words={scene.words.map((w) => ({
              ...w,
              start_frame: w.start_frame - scene.start_frame,
              end_frame: w.end_frame - scene.start_frame,
            }))}
          />
        </AbsoluteFill>
      </Sequence>
    ))}
  </>
);
