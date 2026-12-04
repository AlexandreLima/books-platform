// Espelho de pipeline/lem/models.py (Timeline*). Mantenha os dois em sincronia:
// o teste de contrato do pipeline valida um timeline real contra este schema.
import { z } from "zod";

export const sceneTypes = [
  "hook", "context", "idea", "story", "quiz", "self_check", "challenge", "recap", "cta",
] as const;

export const visualSchema = z.object({
  kind: z.enum(["icon", "illustration", "generated_image", "chart", "quote_card", "quiz_card", "checklist"]),
  query: z.string(),
  layout: z.string(),
});

export const quizSchema = z.object({
  question: z.string(),
  options: z.array(z.string()).length(3),
  correct_index: z.number().int().min(0).max(2),
  reveal_narration: z.string(),
});

export const wordSchema = z.object({
  text: z.string(),
  start_frame: z.number().int(),
  end_frame: z.number().int(),
});

export const timelineSceneSchema = z.object({
  id: z.string(),
  type: z.enum(sceneTypes),
  start_frame: z.number().int(),
  duration_frames: z.number().int().positive(),
  audio_src: z.string().nullable().optional(),
  on_screen_text: z.string(),
  emphasis_words: z.array(z.string()),
  visual: visualSchema,
  layout_variant: z.number().int(),
  asset_src: z.string().nullable().optional(),
  quiz: quizSchema.nullable().optional(),
  checklist: z.array(z.string()).nullable().optional(),
  words: z.array(wordSchema),
});

export const themeSchema = z.object({
  id: z.string(),
  name: z.string(),
  background: z.string(),
  surface: z.string(),
  primary: z.string(),
  accent: z.string(),
  text: z.string(),
  font_heading: z.string(),
  font_body: z.string(),
  icon_style: z.string(),
});

// Miniatura da capa (opcional): janelas [start_frame, duration_frames] em que aparece num canto.
export const coverSchema = z.object({
  src: z.string(),
  windows: z.array(z.tuple([z.number().int(), z.number().int().positive()])),
});

// Capa do Short (opcional): tela cheia do quadro 0 até duration_frames (o gancho). O quadro 0 vira a thumbnail.
export const shortCoverSchema = z.object({
  text: z.string(),
  book: z.string(),
  accent: z.string(),
  character_src: z.string().nullable().optional(),
  duration_frames: z.number().int().positive(),
});

export const timelineSchema = z.object({
  schema_version: z.literal("1.0"),
  format: z.enum(["main", "short"]),
  fps: z.number().int(),
  width: z.number().int(),
  height: z.number().int(),
  duration_frames: z.number().int().positive(),
  title: z.string(),
  theme: themeSchema,
  music_src: z.string().nullable().optional(),
  ducking_db: z.number(),
  chapters: z.array(z.tuple([z.number().int(), z.string()])),
  scenes: z.array(timelineSceneSchema),
  cover: coverSchema.nullable().optional(),
  short_cover: shortCoverSchema.nullable().optional(),
});

export type Timeline = z.infer<typeof timelineSchema>;
export type TimelineScene = z.infer<typeof timelineSceneSchema>;
export type Theme = z.infer<typeof themeSchema>;
export type Cover = z.infer<typeof coverSchema>;
export type ShortCoverProps = z.infer<typeof shortCoverSchema>;
