import React from "react";
import { z } from "zod";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { Theme, themeSchema } from "../schema";

export const thumbnailSchema = z.object({
  title: z.string().max(40),             // 2–5 palavras grandes
  subtitle: z.string(),                  // nome do livro (+ autor); nunca a capa original
  variant: z.number().int().min(0).max(2),
  theme: themeSchema,
  emphasis: z.string().optional(),       // palavra do título destacada com a cor de acento
  badge: z.string().optional(),          // selo curto, ex.: "Resumo em 4 min"
  character: z.string().optional(),      // personagem do canal (public/): duas poses, antes (esq.) e depois (dir.)
  bookName: z.string().optional(),       // nome curto do livro, sempre visível nas thumbs com personagem
});

type Props = z.infer<typeof thumbnailSchema>;

// "A Arte da Guerra · Sun Tzu" -> "A Arte da Guerra" (rótulo do livro desenhado).
const bookName_ = (subtitle: string) => subtitle.split(" · ")[0];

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

// Uma metade da imagem do personagem (1536x1024): 0 = "antes" (esquerda), 1 = "depois" (direita).
// A imagem é ampliada para mostrar da cabeça à cintura, com a pessoa centralizada no painel.
// O fundo da imagem é o mesmo navy da thumbnail (CHAR_BG), então o recorte não aparece; o "lighten" deixa o brilho
// atrás do personagem passar pelo fundo da imagem.
const CHAR_BG = "#0C111F";
const CharacterHalf: React.FC<{ src: string; half: 0 | 1; width: number; height: number; style?: React.CSSProperties }> = ({
  src, half, width, height, style,
}) => {
  const imgW = width * 2.3;               // cada metade ocupa ~1,15x a largura do painel
  const left = width / 2 - imgW * (half === 0 ? 0.25 : 0.75);
  return (
    <div style={{ position: "absolute", width, height, overflow: "hidden", borderRadius: 30, ...style }}>
      <Img src={staticFile(src)} style={{ position: "absolute", width: imgW, height: "auto", left, top: -height * 0.02, mixBlendMode: "lighten" }} />
    </div>
  );
};

const Tag: React.FC<{ text: string; bg: string; color: string; style: React.CSSProperties }> = ({ text, bg, color, style }) => (
  <div style={{
    position: "absolute", fontFamily: "Inter, sans-serif", fontSize: 30, fontWeight: 900, letterSpacing: 2,
    padding: "8px 18px", borderRadius: 10, background: bg, color, ...style,
  }}>{text}</div>
);

// Nome do livro: faixa sólida embaixo, para quem procura pelo livro reconhecer na hora.
const BookBar: React.FC<{ name: string; theme: Theme; style?: React.CSSProperties }> = ({ name, theme, style }) => (
  <div style={{
    position: "absolute", display: "flex", alignItems: "center", gap: 16, padding: "12px 26px 12px 18px",
    background: theme.accent, borderRadius: 14, boxShadow: "0 12px 30px rgba(0,0,0,.45)", ...style,
  }}>
    <div style={{ width: 34, height: 46, borderRadius: 5, background: theme.background, boxShadow: `5px 5px 0 ${theme.primary}` }} />
    <div style={{ fontFamily: theme.font_heading, fontSize: name.length > 22 ? 40 : 50, fontWeight: 900, color: theme.background, letterSpacing: -1, whiteSpace: "nowrap" }}>{name}</div>
  </div>
);

// Com personagem: 0 = antes e depois, 1 = personagem confiante ao lado do título. 2 continua tipográfica.
const CharacterThumb: React.FC<Props & { character: string; bookName: string }> = ({ title, emphasis, theme, variant, character, bookName }) => {
  const dark = CHAR_BG;
  const glow = (c: string) => `radial-gradient(circle, ${c}55 0%, ${c}00 65%)`;
  if (variant === 1) {
    return (
      <AbsoluteFill style={{ background: dark }}>
        <div style={{ position: "absolute", right: -60, top: -40, width: 800, height: 800, background: glow(theme.primary) }} />
        <CharacterHalf src={character} half={1} width={620} height={720} style={{ right: 10, top: 20, borderRadius: 0 }} />
        <div style={{ position: "absolute", left: 60, top: 70, width: 640 }}>
          <Title text={title} emphasis={emphasis} color="#ffffff" accent={theme.accent} size={titleSize(title, 150)} font={theme.font_heading} align="left" />
        </div>
        <BookBar name={bookName} theme={theme} style={{ left: 60, bottom: 60 }} />
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ background: dark }}>
      <div style={{ position: "absolute", left: 20, top: 120, width: 600, height: 600, background: glow(theme.primary) }} />
      <div style={{ position: "absolute", left: 660, top: 120, width: 600, height: 600, background: glow(theme.accent) }} />
      <div style={{ position: "absolute", left: 636, top: 190, width: 8, height: 380, borderRadius: 4, background: theme.accent, opacity: 0.6 }} />
      <CharacterHalf src={character} half={0} width={560} height={570} style={{ left: 40, top: 150 }} />
      <CharacterHalf src={character} half={1} width={560} height={570} style={{ left: 680, top: 150 }} />
      <div style={{ position: "absolute", left: 48, top: 22, right: 40 }}>
        <Title text={title} emphasis={emphasis} color="#ffffff" accent={theme.accent} size={titleSize(title, 112)} font={theme.font_heading} align="left" />
      </div>
      <Tag text="ANTES" bg={theme.primary} color={dark} style={{ left: 64, top: 176 }} />
      <Tag text="DEPOIS" bg={theme.accent} color={dark} style={{ right: 64, top: 176 }} />
      <BookBar name={bookName} theme={theme} style={{ left: "50%", bottom: 34, transform: "translateX(-50%)" }} />
    </AbsoluteFill>
  );
};

// 3 variações para teste A/B: 0 = texto à esquerda + livro, 1 = centralizado, 2 = bloco de cor + livro.
export const Thumbnail: React.FC<Props> = (props) => {
  const { title, subtitle, variant, theme, emphasis, badge, character, bookName } = props;
  if (character && variant < 2) {
    return <CharacterThumb {...props} character={character} bookName={bookName ?? bookName_(subtitle)} />;
  }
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
          <BookShape theme={{ ...theme, primary: theme.accent, accent: theme.surface }} label={bookName_(subtitle)} tilt={-8} scale={0.9} />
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
        <BookShape theme={theme} label={bookName_(subtitle)} tilt={8} />
      </div>
    </AbsoluteFill>
  );
};
