import React from "react";
import { z } from "zod";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { Theme, themeSchema } from "../schema";
import { contrast, mix, pickReadable, textOn } from "../colors";

export const thumbnailSchema = z.object({
  title: z.string().max(40),             // 2–5 palavras grandes
  subtitle: z.string(),                  // nome do livro (+ autor); nunca a capa original
  variant: z.number().int().min(0).max(2),
  theme: themeSchema,
  emphasis: z.string().optional(),       // palavra do título destacada com a cor de acento
  badge: z.string().optional(),          // selo curto, ex.: "Resumo em 4 min"
  character: z.string().optional(),      // personagem do canal (public/): uma figura de meio corpo, pose e roupa do tema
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

// Personagem do canal: uma figura só, de meio corpo, numa imagem quadrada com fundo navy (CHAR_BG). A pose e a
// roupa mudam a cada livro; o rosto e o traço vêm sempre da mesma referência.
const CHAR_BG = "#0C111F";
const CHANNEL = "Falando Sobre Livros";

const CharacterFigure: React.FC<{ src: string; size: number; style: React.CSSProperties }> = ({ src, size, style }) => (
  <Img src={staticFile(src)} style={{ position: "absolute", width: size, height: size, mixBlendMode: "lighten", ...style }} />
);

const ChannelPill: React.FC<{ theme: Theme; accent: string; cover: string; style?: React.CSSProperties }> = ({ theme, accent, cover, style }) => (
  <div style={{
    position: "absolute", display: "flex", alignItems: "center", gap: 14, padding: "14px 30px 14px 20px",
    background: "#ffffff", borderRadius: "0 26px 0 0", ...style,
  }}>
    <BookIcon w={30} h={40} cover={cover} spine={mix(accent, "#000000", 0.15)} lines="#FFFFFF" shadow={accent} />
    <div style={{ fontFamily: theme.font_heading, fontSize: 30, fontWeight: 900, color: CHAR_BG, letterSpacing: -0.5 }}>{CHANNEL}</div>
  </div>
);

// Ícone de livro em CSS (capa, lombada e duas linhas de título), para não virar um retângulo liso quando a
// capa e a lombada têm a mesma cor.
const BookIcon: React.FC<{ w: number; h: number; cover: string; spine: string; lines: string; shadow: string }> = ({ w, h, cover, spine, lines, shadow }) => (
  <div style={{ width: w, height: h, borderRadius: w * 0.11, background: cover, boxShadow: `${w * 0.13}px ${w * 0.13}px 0 ${shadow}`, position: "relative", overflow: "hidden", flexShrink: 0 }}>
    <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: w * 0.2, background: spine }} />
    <div style={{ position: "absolute", left: w * 0.34, right: w * 0.14, top: h * 0.22, height: Math.max(3, h * 0.07), background: lines, borderRadius: 2 }} />
    <div style={{ position: "absolute", left: w * 0.34, right: w * 0.3, top: h * 0.36, height: Math.max(3, h * 0.07), background: lines, borderRadius: 2, opacity: 0.7 }} />
  </div>
);

// Cores das thumbs com personagem (fundo navy fixo, não o do tema): o destaque precisa aparecer no navy. Se a
// paleta da capa for preta (ex.: Quatro Mil Semanas), usa a cor de fundo da capa, que é a que identifica o livro.
const characterColors = (theme: Theme) => {
  const accent = pickReadable([theme.accent, theme.primary, theme.background, theme.surface], CHAR_BG);
  const cover = contrast(theme.primary, "#FFFFFF") >= 3 ? theme.primary : CHAR_BG;
  return { accent, onAccent: textOn(accent), cover, spine: mix(accent, "#000000", 0.15) };
};

const upperSize = (text: string, max: number) => (text.length <= 10 ? max : text.length <= 16 ? max * 0.8 : text.length <= 22 ? max * 0.66 : max * 0.56);

// Duas variações com personagem, no estilo de thumbs de "melhores momentos": informações do vídeo à esquerda
// (título, livro, autor e a mensagem curta) e o personagem grande à direita.
//   0 = painel em diagonal com degradê; 1 = blocos empilhados (rótulo, livro, autor).
const CharacterThumb: React.FC<Props & { character: string; bookName: string }> = ({ title, subtitle, badge, emphasis, theme, variant, character, bookName }) => {
  const author = subtitle.split(" · ")[1] ?? "";
  const c = characterColors(theme);
  const glow = (c: string) => `radial-gradient(circle, ${c}66 0%, ${c}00 62%)`;
  if (variant === 1) {
    return (
      <AbsoluteFill style={{ background: CHAR_BG }}>
        <div style={{ position: "absolute", right: -80, top: -60, width: 860, height: 860, background: glow(theme.primary) }} />
        <CharacterFigure src={character} size={760} style={{ right: -40, top: 10 }} />
        <div style={{ position: "absolute", left: 40, top: 40, width: 600, display: "flex", flexDirection: "column", gap: 14 }}>
          <div style={{
            background: c.accent, color: c.onAccent, fontFamily: theme.font_heading, fontWeight: 900, letterSpacing: -1,
            fontSize: upperSize(title, 76), lineHeight: 1, textTransform: "uppercase", padding: "18px 24px",
          }}>{title}</div>
          <div style={{ display: "flex", gap: 14 }}>
            <div style={{ width: 150, background: "#ffffff", display: "flex", alignItems: "center", justifyContent: "center" }}>
              <BookIcon w={70} h={96} cover={c.cover} spine={c.spine} lines="#FFFFFF" shadow={c.accent} />
            </div>
            <div style={{
              flex: 1, background: theme.primary, color: textOn(theme.primary), fontFamily: theme.font_heading, fontWeight: 900,
              fontSize: bookName.length > 18 ? 52 : 66, lineHeight: 1.02, padding: "26px 24px", letterSpacing: -1,
            }}>{bookName}</div>
          </div>
          {author && (
            <div style={{ background: "#ffffff", color: CHAR_BG, fontFamily: theme.font_body, fontWeight: 800, fontSize: 38, padding: "14px 24px" }}>{author}</div>
          )}
          {badge && (
            <div style={{ alignSelf: "flex-start", border: `4px solid ${c.accent}`, color: c.accent, fontFamily: theme.font_body, fontWeight: 900, fontSize: 34, padding: "8px 20px", textTransform: "uppercase", letterSpacing: 1 }}>{badge}</div>
          )}
        </div>
        <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 12, background: `linear-gradient(90deg, ${c.accent}, ${theme.primary})` }} />
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ background: CHAR_BG }}>
      <div style={{ position: "absolute", right: -60, top: 40, width: 820, height: 820, background: glow(c.accent) }} />
      <CharacterFigure src={character} size={780} style={{ right: -60, top: 0 }} />
      <div style={{
        position: "absolute", left: 0, top: 0, bottom: 0, width: 760,
        clipPath: "polygon(0 0, 100% 0, 80% 100%, 0 100%)",
        background: `radial-gradient(circle at 0% 0%, ${theme.primary}55 0%, ${theme.primary}00 45%), linear-gradient(160deg, #2a3a86 0%, #17204d 55%, #0f1530 100%)`,
      }} />
      <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: 772, clipPath: "polygon(98.4% 0, 100% 0, 80.8% 100%, 79.2% 100%)", background: c.accent }} />
      <div style={{ position: "absolute", left: 56, top: 0, bottom: 90, width: 600, display: "flex", flexDirection: "column", justifyContent: "center", gap: 26 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14, fontFamily: theme.font_body, fontSize: 24, fontWeight: 800, color: "#ffffff", letterSpacing: 3, textTransform: "uppercase", opacity: 0.85 }}>
          Resumo do livro
          <div style={{ width: 160, height: 4, background: c.accent }} />
        </div>
        <div style={{ textTransform: "uppercase" }}>
          <Title text={title} emphasis={emphasis} color="#ffffff" accent={c.accent} size={upperSize(title, 132)} font={theme.font_heading} align="left" />
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          <BookIcon w={52} h={72} cover="#FFFFFF" spine={c.accent} lines={CHAR_BG} shadow={c.accent} />
          <div style={{ display: "flex", flexDirection: "column" }}>
            <div style={{ fontFamily: theme.font_heading, fontSize: bookName.length > 18 ? 46 : 58, fontWeight: 900, color: "#ffffff", lineHeight: 1, letterSpacing: -1 }}>{bookName}</div>
            {author && <div style={{ fontFamily: theme.font_body, fontSize: 30, fontWeight: 700, color: "#ffffff", opacity: 0.8, marginTop: 6 }}>{author}</div>}
          </div>
        </div>
        {badge && (
          <div style={{ alignSelf: "flex-start", background: c.accent, color: c.onAccent, fontFamily: theme.font_body, fontWeight: 900, fontSize: 32, padding: "8px 20px", borderRadius: 10, textTransform: "uppercase", letterSpacing: 1 }}>{badge}</div>
        )}
      </div>
      <ChannelPill theme={theme} accent={c.accent} cover={c.cover} style={{ left: 0, bottom: 0 }} />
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
