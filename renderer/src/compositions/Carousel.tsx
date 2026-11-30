import React from "react";
import { z } from "zod";
import { AbsoluteFill } from "remotion";
import { Theme, themeSchema } from "../schema";

// Um slide do carrossel do Instagram (4:5, 1080x1350), nas cores da capa (tema do vídeo).
// O pipeline (lem instagram prepare) renderiza um still por slide: capa, 3–5 lições e o slide final.
export const carouselSchema = z.object({
  kind: z.enum(["cover", "lesson", "cta"]),
  index: z.number().int().min(1),        // posição do slide (1 = capa)
  total: z.number().int().min(1),
  title: z.string().max(60),
  text: z.string().max(220).default(""),
  book: z.string(),                      // nome do livro (sem subtítulo); nunca a capa original
  author: z.string().default(""),
  handle: z.string().default(""),        // @ do canal
  theme: themeSchema,
});

type Props = z.infer<typeof carouselSchema>;

const titleSize = (title: string, max: number) =>
  title.length <= 18 ? max : title.length <= 32 ? max * 0.82 : title.length <= 46 ? max * 0.68 : max * 0.58;

const Dots: React.FC<{ index: number; total: number; theme: Theme }> = ({ index, total, theme }) => (
  <div style={{ display: "flex", gap: 14 }}>
    {Array.from({ length: total }, (_, i) => (
      <div key={i} style={{
        width: i + 1 === index ? 46 : 16, height: 16, borderRadius: 8,
        background: i + 1 === index ? theme.primary : theme.text, opacity: i + 1 === index ? 1 : 0.25,
      }} />
    ))}
  </div>
);

const Footer: React.FC<Props & { hint?: string }> = ({ index, total, theme, handle, hint }) => (
  <div style={{ position: "absolute", left: 90, right: 90, bottom: 80, display: "flex", alignItems: "center", justifyContent: "space-between" }}>
    <Dots index={index} total={total} theme={theme} />
    <div style={{ fontFamily: theme.font_body, fontSize: 34, fontWeight: 700, color: theme.text, opacity: 0.7 }}>
      {hint ?? handle}
    </div>
  </div>
);

const Cover: React.FC<Props> = (p) => {
  const { theme } = p;
  return (
    <AbsoluteFill style={{ background: theme.background, padding: "120px 90px", justifyContent: "center" }}>
      <div style={{ position: "absolute", right: -220, top: -220, width: 760, height: 760, borderRadius: "50%", background: theme.surface }} />
      <div style={{ position: "absolute", left: -120, bottom: -160, width: 420, height: 420, borderRadius: "50%", background: theme.accent, opacity: 0.35 }} />
      <div style={{ position: "relative", display: "flex", flexDirection: "column", gap: 44 }}>
        <div style={{
          alignSelf: "flex-start", fontFamily: theme.font_body, fontSize: 36, fontWeight: 800, letterSpacing: 2,
          textTransform: "uppercase", color: theme.background, background: theme.accent, padding: "12px 28px", borderRadius: 14,
        }}>Resumo do livro</div>
        <div style={{ fontFamily: theme.font_heading, fontSize: titleSize(p.title, 128), fontWeight: 800, lineHeight: 1.0, letterSpacing: -2, color: theme.text }}>
          {p.title}
        </div>
        <div style={{ width: 200, height: 14, borderRadius: 7, background: theme.primary }} />
        <div style={{ fontFamily: theme.font_body, fontSize: 46, fontWeight: 700, color: theme.text, opacity: 0.85 }}>
          {p.author ? `${p.book} · ${p.author}` : p.book}
        </div>
      </div>
      <Footer {...p} hint="Arraste →" />
    </AbsoluteFill>
  );
};

const Lesson: React.FC<Props> = (p) => {
  const { theme } = p;
  const n = p.index - 1; // a capa é o slide 1
  return (
    <AbsoluteFill style={{ background: theme.background, padding: "120px 90px" }}>
      <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: 26, background: theme.primary }} />
      <div style={{ display: "flex", flexDirection: "column", gap: 48, height: "100%", justifyContent: "center" }}>
        <div style={{
          width: 170, height: 170, borderRadius: 40, background: theme.primary, display: "flex", alignItems: "center", justifyContent: "center",
          fontFamily: theme.font_heading, fontSize: 110, fontWeight: 800, color: theme.background,
        }}>{n}</div>
        <div style={{ fontFamily: theme.font_heading, fontSize: titleSize(p.title, 104), fontWeight: 800, lineHeight: 1.04, letterSpacing: -1.5, color: theme.text }}>
          {p.title}
        </div>
        <div style={{
          fontFamily: theme.font_body, fontSize: p.text.length > 150 ? 44 : 50, fontWeight: 400, lineHeight: 1.35, color: theme.text, opacity: 0.9,
          background: theme.surface, borderRadius: 28, padding: "40px 46px",
        }}>{p.text}</div>
      </div>
      <div style={{ position: "absolute", left: 90, top: 70, fontFamily: theme.font_body, fontSize: 32, fontWeight: 700, color: theme.text, opacity: 0.6 }}>
        {p.book}
      </div>
      <Footer {...p} />
    </AbsoluteFill>
  );
};

const Cta: React.FC<Props> = (p) => {
  const { theme } = p;
  return (
    <AbsoluteFill style={{ background: theme.primary, padding: "120px 90px", justifyContent: "center", gap: 50 }}>
      <div style={{ fontFamily: theme.font_heading, fontSize: titleSize(p.title, 112), fontWeight: 800, lineHeight: 1.02, letterSpacing: -1.5, color: theme.background }}>
        {p.title}
      </div>
      {p.text ? (
        <div style={{ fontFamily: theme.font_body, fontSize: 50, fontWeight: 400, lineHeight: 1.35, color: theme.background, opacity: 0.92 }}>{p.text}</div>
      ) : null}
      <div style={{
        alignSelf: "flex-start", fontFamily: theme.font_body, fontSize: 46, fontWeight: 800, color: theme.primary,
        background: theme.background, padding: "22px 40px", borderRadius: 20,
      }}>{p.handle || "Resumo completo no YouTube"}</div>
      <div style={{ position: "absolute", left: 90, bottom: 80, display: "flex", gap: 14 }}>
        {Array.from({ length: p.total }, (_, i) => (
          <div key={i} style={{ width: i + 1 === p.index ? 46 : 16, height: 16, borderRadius: 8, background: theme.background, opacity: i + 1 === p.index ? 1 : 0.35 }} />
        ))}
      </div>
    </AbsoluteFill>
  );
};

export const CarouselSlide: React.FC<Props> = (props) =>
  props.kind === "cover" ? <Cover {...props} /> : props.kind === "cta" ? <Cta {...props} /> : <Lesson {...props} />;
