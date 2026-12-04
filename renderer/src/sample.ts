// Timelines de exemplo para o Remotion Studio (sem áudio). Em produção, o pipeline passa --props=timeline.json.
import { Timeline, TimelineScene } from "./schema";

const theme: Timeline["theme"] = {
  id: "midnight-focus", name: "Foco noturno", background: "#0F1420", surface: "#1A2233",
  primary: "#F5C451", accent: "#5CC8FF", text: "#EEF2F8",
  font_heading: "Space Grotesk", font_body: "Inter", icon_style: "duotone",
};

const words = (text: string, start: number, perWord = 9) =>
  text.split(" ").map((w, i) => ({ text: w, start_frame: start + i * perWord, end_frame: start + (i + 1) * perWord }));

const scenes: TimelineScene[] = [
  { id: "s01", type: "hook", start_frame: 0, duration_frames: 150, on_screen_text: "Vencer sem lutar",
    emphasis_words: ["nunca"], visual: { kind: "icon", query: "chess knight", layout: "center-burst" },
    layout_variant: 0, words: words("E se a melhor forma de ganhar fosse nunca começar a briga?", 0) },
  { id: "s05", type: "quiz", start_frame: 150, duration_frames: 300, on_screen_text: "",
    emphasis_words: [], visual: { kind: "quiz_card", query: "", layout: "three-options" }, layout_variant: 0,
    quiz: { question: "Qual é a maior vitória para Sun Tzu?",
            options: ["Destruir o rival", "Vencer sem lutar", "Ter o maior exército"], correct_index: 1,
            reveal_narration: "Vencer sem lutar." },
    words: words("Pause o vídeo e responda", 150) },
  { id: "s09", type: "self_check", start_frame: 450, duration_frames: 210, on_screen_text: "Quantos você já faz?",
    emphasis_words: [], visual: { kind: "checklist", query: "", layout: "list-reveal" }, layout_variant: 0,
    checklist: ["Sei meus limites", "Evito brigas inúteis", "Preparo argumentos"],
    words: words("Conte mentalmente quantos destes hábitos você já tem", 450) },
];

export const sampleMain: Timeline = {
  schema_version: "1.0", format: "main", fps: 30, width: 1920, height: 1080, duration_frames: 660,
  title: "A Arte da Guerra", theme, music_src: null, ducking_db: -20,
  chapters: [[0, "Introdução"], [150, "Quiz rápido"], [450, "Autoavaliação"]], scenes,
};

export const sampleShort: Timeline = {
  ...sampleMain, format: "short", width: 1080, height: 1920, duration_frames: 450, chapters: [],
  scenes: scenes.slice(0, 2),
  short_cover: { text: "Pare de confiar nele", book: "O Príncipe · Maquiavel", accent: "#FFC83D", character_src: null, duration_frames: 90 },
};
