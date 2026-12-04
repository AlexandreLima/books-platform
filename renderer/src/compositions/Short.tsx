import React from "react";
import { AbsoluteFill } from "remotion";
import { CoverThumb } from "../components/CoverThumb";
import { Music } from "../components/Music";
import { SceneTrack } from "../components/SceneTrack";
import { ShortCover } from "../components/ShortCover";
import { Timeline } from "../schema";

// Short vertical 9:16 (1080x1920, ≤ 59 s). O pipeline monta o timeline: gancho + cenas escolhidas + CTA
// (a cena de CTA traz o "Resumo completo no canal", então não há faixa sobreposta aqui).
// "Hábitos Atômicos: um método fácil..." -> "Hábitos Atômicos" (timelines antigos ainda trazem o subtítulo).
const bookName = (title: string) => title.split(/:| — | – | - | \| /)[0].trim() || title;

export const Short: React.FC<Timeline> = ({ theme, scenes, music_src, ducking_db, title, cover, short_cover }) => (
  <AbsoluteFill style={{ background: theme.background }}>
    <Music src={music_src} duckingDb={ducking_db} />
    <SceneTrack scenes={scenes} theme={theme} vertical />
    {/* faixa superior com o livro, sempre numa linha só (o conteúdo das cenas começa em 300 px) */}
    <div style={{
      position: "absolute", top: 130, left: 60, right: 60, textAlign: "center", fontFamily: theme.font_heading,
      fontSize: 40, fontWeight: 700, color: theme.primary, letterSpacing: 2, textTransform: "uppercase",
      whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
    }}>{bookName(title)}</div>
    {/* capa do Short durante o gancho: o quadro 0 é a thumbnail no feed */}
    <ShortCover cover={short_cover} theme={theme} />
    <CoverThumb cover={cover} theme={theme} vertical />
  </AbsoluteFill>
);
