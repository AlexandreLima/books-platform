import React from "react";
import { z } from "zod";
import { AbsoluteFill } from "remotion";
import { Theme, themeSchema } from "../schema";

export const thumbnailSchema = z.object({
  title: z.string().max(40),             // 2–5 palavras grandes
  subtitle: z.string(),                  // nome do livro (+ autor); nunca a capa original
  variant: z.number().int().min(0).max(2),
  theme: themeSchema,
  emphasis: z.string().optional(),       // palavra do título destacada com a cor de acento
  badge: z.string().optional(),          // selo curto, ex.: "Resumo em 4 min"
});

type Props = z.infer<typeof thumbnailSchema>;

// "A Arte da Guerra · Sun Tzu" -> "A Arte da Guerra" (rótulo do livro desenhado).
const bookName = (subtitle: string) => subtitle.split(" · ")[0];

const titleSize = (title: string, max: number) => (title.length <= 12 ? max : title.length <= 20 ? max * 0.84 : max * 0.68);

// Título com a palavra de ênfase pintada na cor de acento.
const Title: React.FC<{ text: string; emphasis?: string; color: string; accent: string; size: number; font: string; align: "left" | "center" }> = ({
  text, emphasis, color, accent, size, font, align,
}) => {
  const key = emphasis?.toLowerCase();
  return (
    <div style={{ fontFamily: font, fontSize: size, fontWeight: 800, lineHeight: 0.98, color, textAlign: align, letterSpacing: -2 }}>
      {text.split(" ").map((w, i) => (
        <span key={i} style={{ color: key && w.toLowerCase().replace(/[^\p{L}]/gu, "") === key ? accent : color }}>
          {w}{" "}
        </span>
      ))}
    </div>
  );
};

// Livro genérico desenhado em CSS (elemento visual do tema, no lugar da capa original).
const BookShape: React.FC<{ theme: Theme; label: string; tilt: number; scale?: number }> = ({ theme, label, tilt, scale = 1 }) => (
  <div style={{
    width: 330 * scale, height: 460 * scale, transform: `rotate(${tilt}deg)`, borderRadius: 18 * scale, position: "relative",
    background: theme.primary, boxShadow: `24px 28px 0 ${theme.accent}, 0 30px 60px rgba(0,0,0,.35)`,
  }}>
    <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: 38 * scale, background: "rgba(0,0,0,.18)", borderRadius: `${18 * scale}px 0 0 ${18 * scale}px` }} />
    <div style={{ position: "absolute", left: 70 * scale, right: 36 * scale, top: 70 * scale, height: 10 * scale, background: theme.background, opacity: 0.85 }} />
    <div style={{ position: "absolute", left: 70 * scale, right: 90 * scale, top: 100 * scale, height: 10 * scale, background: theme.background, opacity: 0.6 }} />
    <div style={{
      position: "absolute", left: 70 * scale, right: 30 * scale, bottom: 60 * scale, fontFamily: theme.font_heading,
      fontSize: 40 * scale, fontWeight: 800, lineHeight: 1.05, color: theme.background,
    }}>{label}</div>
  </div>
);

const Badge: React.FC<{ text?: string; theme: Theme; style?: React.CSSProperties }> = ({ text, theme, style }) =>
  text ? (
    <div style={{
      alignSelf: "flex-start", fontFamily: theme.font_body, fontSize: 40, fontWeight: 800, textTransform: "uppercase",
      letterSpacing: 1, color: theme.background, background: theme.accent, padding: "10px 24px", borderRadius: 12, ...style,
    }}>{text}</div>
  ) : null;

// 3 variações para teste A/B: 0 = texto à esquerda + livro, 1 = centralizado, 2 = bloco de cor + livro.
export const Thumbnail: React.FC<Props> = ({ title, subtitle, variant, theme, emphasis, badge }) => {
  if (variant === 1) {
    return (
      <AbsoluteFill style={{ background: theme.background, alignItems: "center", justifyContent: "center", padding: 70, gap: 34 }}>
        <div style={{ position: "absolute", width: 900, height: 900, borderRadius: "50%", background: theme.surface, opacity: 0.9 }} />
        <Badge text={badge} theme={theme} style={{ alignSelf: "center", position: "relative" }} />
        <div style={{ position: "relative" }}>
          <Title text={title} emphasis={emphasis} color={theme.text} accent={theme.primary} size={titleSize(title, 180)} font={theme.font_heading} align="center" />
        </div>
        <div style={{ position: "relative", width: 220, height: 14, borderRadius: 7, background: theme.primary }} />
        <div style={{ position: "relative", fontFamily: theme.font_body, fontSize: 46, fontWeight: 700, color: theme.text, opacity: 0.85 }}>{subtitle}</div>
      </AbsoluteFill>
    );
  }
  if (variant === 2) {
    return (
      <AbsoluteFill style={{ background: theme.background, flexDirection: "row" }}>
        <div style={{ width: "62%", background: theme.primary, padding: "60px 50px 60px 70px", display: "flex", flexDirection: "column", justifyContent: "center", gap: 28 }}>
          <Badge text={badge} theme={{ ...theme, accent: theme.background, background: theme.primary }} />
          <Title text={title} color={theme.background} accent={theme.background} size={titleSize(title, 150)} font={theme.font_heading} align="left" />
          <div style={{ fontFamily: theme.font_body, fontSize: 42, fontWeight: 700, color: theme.background, opacity: 0.85 }}>{subtitle}</div>
        </div>
        <div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <BookShape theme={{ ...theme, primary: theme.accent, accent: theme.surface }} label={bookName(subtitle)} tilt={-8} scale={0.9} />
        </div>
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ background: theme.background, flexDirection: "row", alignItems: "center", padding: "0 60px 0 80px" }}>
      <div style={{ position: "absolute", right: -160, top: -160, width: 640, height: 640, borderRadius: "50%", background: theme.surface }} />
      <div style={{ width: "62%", display: "flex", flexDirection: "column", gap: 30, position: "relative" }}>
        <Badge text={badge} theme={theme} />
        <Title text={title} emphasis={emphasis} color={theme.text} accent={theme.primary} size={titleSize(title, 160)} font={theme.font_heading} align="left" />
        <div style={{ fontFamily: theme.font_body, fontSize: 44, fontWeight: 700, color: theme.text, opacity: 0.8 }}>{subtitle}</div>
      </div>
      <div style={{ flex: 1, display: "flex", justifyContent: "center", position: "relative" }}>
        <BookShape theme={theme} label={bookName(subtitle)} tilt={8} />
      </div>
    </AbsoluteFill>
  );
};
