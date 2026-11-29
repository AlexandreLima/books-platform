import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile } from "remotion";
import { Theme, TimelineScene } from "../schema";
import { SceneView } from "../scenes/SceneView";
import { CameraMove } from "./CameraMove";
import { Fade } from "./Fade";
import { Sfx } from "./Sfx";
import { KaraokeCaption } from "./KaraokeCaption";

// Renderiza todas as cenas em sequência (usado pelo vídeo principal e pelos Shorts).
export const SceneTrack: React.FC<{ scenes: TimelineScene[]; theme: Theme; vertical?: boolean }> = ({
  scenes, theme, vertical = false,
}) => (
  <>
    {scenes.map((scene, index) => (
      <Sequence key={scene.id} from={scene.start_frame} durationInFrames={scene.duration_frames} name={`${scene.id} · ${scene.type}`}>
        <AbsoluteFill>
          <Fade duration={scene.duration_frames}>
            {/* movimento contínuo: nenhuma tela fica parada (a legenda fica fora, sempre legível) */}
            <CameraMove duration={scene.duration_frames} seed={index + scene.layout_variant}>
              <SceneView scene={scene} theme={theme} vertical={vertical} />
            </CameraMove>
          </Fade>
          {index > 0 && <Sfx name="whoosh" />}
          {scene.audio_src && <Audio src={staticFile(scene.audio_src)} />}
          {/* words têm frames absolutos no timeline; convertemos para o frame local da Sequence */}
          {/* no vertical, o quiz ocupa a tela inteira e já mostra a pergunta: a legenda ficaria por cima das opções */}
          {!(vertical && scene.type === "quiz") && <KaraokeCaption
            theme={theme}
            big={vertical}
            words={scene.words.map((w) => ({
              ...w,
              start_frame: w.start_frame - scene.start_frame,
              end_frame: w.end_frame - scene.start_frame,
            }))}
          />}
        </AbsoluteFill>
      </Sequence>
    ))}
  </>
);
