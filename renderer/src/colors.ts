// Contraste de cores (WCAG), espelhando pipeline/lem/palette.py. Usado onde o fundo não é o do tema
// (ex.: thumbs com personagem, sempre sobre navy): uma paleta de capa preta some nesse fundo.

const rgb = (hex: string): [number, number, number] => {
  const h = hex.replace("#", "");
  const full = h.length === 3 ? h.split("").map((c) => c + c).join("") : h.slice(0, 6);
  return [0, 2, 4].map((i) => parseInt(full.slice(i, i + 2), 16) / 255) as [number, number, number];
};

const toHex = (c: number[]) => "#" + c.map((x) => Math.round(Math.max(0, Math.min(1, x)) * 255).toString(16).padStart(2, "0")).join("").toUpperCase();

export const luminance = (hex: string): number => {
  const lin = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  const [r, g, b] = rgb(hex).map(lin);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};

export const contrast = (a: string, b: string): number => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};

export const mix = (a: string, b: string, t: number): string => {
  const [ca, cb] = [rgb(a), rgb(b)];
  return toHex(ca.map((x, i) => x + (cb[i] - x) * t));
};

// Texto mais legível sobre `bg`: entre as opções, a de maior contraste.
export const textOn = (bg: string, options: string[] = ["#FFFFFF", "#0C111F"]): string =>
  options.reduce((best, c) => (contrast(c, bg) > contrast(best, bg) ? c : best));

// Primeira cor da lista com contraste mínimo sobre `bg`; senão a 1ª clareada/escurecida até chegar lá.
export const pickReadable = (candidates: string[], bg: string, minimum = 3): string => {
  const ok = candidates.find((c) => contrast(c, bg) >= minimum);
  if (ok) return ok;
  const target = luminance(bg) < 0.18 ? "#FFFFFF" : "#000000";
  for (let step = 1; step <= 10; step++) {
    const c = mix(candidates[0], target, step / 10);
    if (contrast(c, bg) >= minimum) return c;
  }
  return target;
};
