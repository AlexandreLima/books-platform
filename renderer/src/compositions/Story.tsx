import React from "react";
import { z } from "zod";
import { AbsoluteFill } from "remotion";
import { Thumbnail, thumbnailSchema } from "./Thumbnail";

// Story do Instagram (9:16, 1080x1920) anunciando o vídeo novo: a thumbnail do vídeo no centro.
// A API do Instagram não aceita figurinha de link: o Story aponta para o link na bio.
export const storySchema = z.object({
  headline: z.string().max(40),          // ex.: "Vídeo novo no canal!"
  footer: z.string().default("Link na bio"),
  handle: z.string().default(""),
  thumbnail: thumbnailSchema,
});

type Props = z.infer<typeof storySchema>;

const THUMB_W = 1280;
const THUMB_H = 720;
const SCALE = 920 / THUMB_W;

export const Story: React.FC<Props> = ({ headline, footer, handle, thumbnail }) => {
  const theme = thumbnail.theme;
  return (
    <AbsoluteFill style={{ background: theme.background, alignItems: "center", justifyContent: "center", gap: 70 }}>
      <div style={{ position: "absolute", left: -260, top: -200, width: 900, height: 900, borderRadius: "50%", background: theme.surface }} />
      <div style={{ position: "absolute", right: -200, bottom: -240, width: 700, height: 700, borderRadius: "50%", background: theme.accent, opacity: 0.3 }} />
      <div style={{
        position: "relative", fontFamily: theme.font_heading, fontSize: headline.length > 24 ? 84 : 104, fontWeight: 800,
        lineHeight: 1.02, letterSpacing: -2, color: theme.text, textAlign: "center", padding: "0 80px",
      }}>{headline}</div>
      <div style={{
        position: "relative", width: THUMB_W * SCALE, height: THUMB_H * SCALE, borderRadius: 30, overflow: "hidden",
        boxShadow: `18px 22px 0 ${theme.primary}, 0 30px 60px rgba(0,0,0,.35)`,
      }}>
        <div style={{ width: THUMB_W, height: THUMB_H, transform: `scale(${SCALE})`, transformOrigin: "top left", position: "relative" }}>
          <Thumbnail {...thumbnail} />
        </div>
      </div>
      <div style={{ position: "relative", display: "flex", flexDirection: "column", alignItems: "center", gap: 22 }}>
        <div style={{
          fontFamily: theme.font_body, fontSize: 50, fontWeight: 800, color: theme.background, background: theme.primary,
          padding: "22px 46px", borderRadius: 60,
        }}>{footer}</div>
        {handle ? (
          <div style={{ fontFamily: theme.font_body, fontSize: 40, fontWeight: 700, color: theme.text, opacity: 0.8 }}>{handle}</div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
