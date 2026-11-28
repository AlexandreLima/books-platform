import React from "react";
import { AbsoluteFill } from "remotion";
import { Music } from "../components/Music";
import { SceneTrack } from "../components/SceneTrack";
import { Timeline } from "../schema";

// Short vertical 9:16 (1080x1920, ≤ 59 s). O pipeline monta o timeline: gancho + cenas escolhidas + CTA
// (a cena de CTA traz o "Resumo completo no canal", então não há faixa sobreposta aqui).
export const Short: React.FC<Timeline> = ({ theme, scenes, music_src, ducking_db, title }) => (
  <AbsoluteFill style={{ background: theme.background }}>
    <Music src={music_src} duckingDb={ducking_db} />
    <SceneTrack scenes={scenes} theme={theme} vertical />
    {/* faixa superior com o livro (área segura: evita os 15% inferiores, onde fica a UI do YouTube) */}
    <div style={{
      position: "absolute", top: 120, left: 60, right: 60, textAlign: "center", fontFamily: theme.font_heading,
      fontSize: 44, fontWeight: 700, color: theme.primary, letterSpacing: 2, textTransform: "uppercase",
    }}>{title}</div>
  </AbsoluteFill>
);
