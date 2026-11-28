import React from "react";
import { z } from "zod";
import { AbsoluteFill } from "remotion";
import { themeSchema } from "../schema";

export const thumbnailSchema = z.object({
  title: z.string().max(40),       // 2–5 palavras grandes
  subtitle: z.string(),            // nome do livro (sem a capa original)
  variant: z.number().int().min(0).max(2),
  theme: themeSchema,
});

// 3 variações para teste A/B: 0 = texto à esquerda, 1 = centralizado, 2 = faixa diagonal.
export const Thumbnail: React.FC<z.infer<typeof thumbnailSchema>> = ({ title, subtitle, variant, theme }) => {
  const align = variant === 1 ? "center" : "flex-start";
  return (
    <AbsoluteFill style={{ background: theme.background, padding: 70, justifyContent: "center", alignItems: align }}>
      {variant === 2 && (
        <div style={{ position: "absolute", inset: 0, background: `linear-gradient(115deg, ${theme.primary} 0 38%, transparent 38%)` }} />
      )}
      <div style={{
        position: "relative", fontFamily: theme.font_heading, fontSize: 132, fontWeight: 900, lineHeight: 0.95,
        color: variant === 2 ? theme.text : theme.primary, maxWidth: variant === 1 ? "100%" : "70%",
        textAlign: variant === 1 ? "center" : "left", textShadow: "0 6px 24px rgba(0,0,0,.35)",
      }}>{title}</div>
      <div style={{
        position: "relative", marginTop: 28, fontFamily: theme.font_body, fontSize: 48, fontWeight: 700,
        color: theme.background, background: theme.accent, padding: "10px 26px", borderRadius: 14,
      }}>{subtitle}</div>
    </AbsoluteFill>
  );
};
