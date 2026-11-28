// Ícones Lucide (licença ISC, uso comercial permitido) empacotados com o renderer: nada é baixado no render.
// O roteiro descreve o ícone em inglês (visual.query, 2–4 palavras); aqui escolhemos o ícone mais próximo.
import lucide from "@iconify-json/lucide/icons.json";

type IconSet = {
  icons: Record<string, { body: string; width?: number; height?: number }>;
  aliases?: Record<string, { parent: string }>;
  width?: number;
  height?: number;
};
const set = lucide as IconSet;

export type ResolvedIcon = { name: string; body: string; width: number; height: number };

// Palavras comuns nos roteiros que não são nomes de ícones Lucide.
const SYNONYMS: Record<string, string> = {
  person: "user", people: "users", man: "user", woman: "user", team: "users", friend: "users",
  chat: "message-circle", bubble: "message-circle", talk: "message-circle", conversation: "messages-square",
  wave: "waves", water: "droplet", fire: "flame", idea: "lightbulb", light: "lightbulb", think: "brain",
  mind: "brain", time: "clock", goal: "target", aim: "target", success: "trophy", win: "trophy",
  victory: "trophy", money: "banknote", cash: "banknote", growth: "trending-up", chart: "chart-line",
  plan: "list-checks", list: "list-checks", checklist: "list-checks", check: "circle-check",
  question: "circle-help", quiz: "circle-help", warning: "triangle-alert", danger: "triangle-alert",
  book: "book-open", read: "book-open", reading: "book-open", scroll: "scroll", letter: "mail",
  war: "swords", battle: "swords", fight: "swords", conflict: "swords", army: "shield", defense: "shield",
  strategy: "chess-knight", chess: "chess-knight", peace: "handshake", deal: "handshake", agreement: "handshake",
  mirror: "scan-face", self: "scan-face", reflection: "scan-face", path: "route", road: "route", journey: "route",
  mountain: "mountain", calm: "leaf", nature: "leaf", habit: "repeat", routine: "repeat", focus: "focus",
  heart: "heart", love: "heart", key: "key", secret: "key-round", lock: "lock", door: "door-open",
  play: "circle-play", video: "circle-play", rocket: "rocket", start: "rocket", star: "star", gift: "gift",
  calendar: "calendar", day: "sun", night: "moon", world: "globe", earth: "globe", map: "map",
};

const FALLBACKS = ["sparkles", "lightbulb", "book-open", "star"];

function lookup(name: string): ResolvedIcon | null {
  const real = set.icons[name] ? name : set.aliases?.[name]?.parent;
  const icon = real ? set.icons[real] : undefined;
  if (!real || !icon) return null;
  return { name: real, body: icon.body, width: icon.width ?? set.width ?? 24, height: icon.height ?? set.height ?? 24 };
}

const words = (query: string) =>
  query.toLowerCase().replace(/[^a-z0-9\s-]/g, " ").split(/[\s-]+/).filter(Boolean);

const hash = (s: string) => [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7);

// Ordem: nome exato ("map pin" → map-pin) → cada palavra (exata ou sinônimo) → ícone cujo nome contém a
// palavra → genérico escolhido de forma determinística.
export function resolveIcon(query: string): ResolvedIcon {
  const ws = words(query);
  const exact = ws.length ? lookup(ws.join("-")) : null;
  if (exact) return exact;
  for (const w of ws) {
    const hit = lookup(w) ?? (SYNONYMS[w] ? lookup(SYNONYMS[w]) : null);
    if (hit) return hit;
  }
  for (const w of ws) {
    if (w.length < 4) continue;
    const name = Object.keys(set.icons).find((n) => n.split("-").includes(w));
    if (name) return lookup(name)!;
  }
  return lookup(FALLBACKS[hash(query) % FALLBACKS.length])!;
}
