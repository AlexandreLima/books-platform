import React from "react";
import { Img, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { resolveIcon } from "../icons";
import { Theme } from "../schema";

// Ícone/ilustração da cena. Sem asset (asset_src nulo) mostra o ícone Lucide mais próximo de visual.query.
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
        <LucideIcon query={query} size={size * 0.5} color={theme.accent} />
      )}
    </div>
  );
};

const LucideIcon: React.FC<{ query: string; size: number; color: string }> = ({ query, size, color }) => {
  const icon = resolveIcon(query);
  return (
    <svg
      width={size} height={size} viewBox={`0 0 ${icon.width} ${icon.height}`} style={{ color }}
      aria-label={icon.name} dangerouslySetInnerHTML={{ __html: icon.body }}
    />
  );
};
