import React from "react";
import { Img, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../schema";

// Ícone/ilustração da cena. Sem asset (asset_src nulo) mostra um círculo decorativo com a inicial do query.
export const IconBadge: React.FC<{ src?: string | null; query: string; theme: Theme; size?: number }> = ({
  src, query, theme, size = 360,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame, fps, config: { damping: 12 } });
  return (
    <div style={{
      width: size, height: size, borderRadius: "50%", background: theme.surface, display: "flex",
      alignItems: "center", justifyContent: "center", transform: `scale(${s})`,
      boxShadow: `0 0 0 14px ${theme.accent}33`,
    }}>
      {src ? (
        <Img src={staticFile(src)} style={{ width: size * 0.6, height: size * 0.6, objectFit: "contain" }} />
      ) : (
        <span style={{ fontFamily: theme.font_heading, fontSize: size * 0.4, color: theme.accent }}>
          {(query[0] ?? "•").toUpperCase()}
        </span>
      )}
    </div>
  );
};
