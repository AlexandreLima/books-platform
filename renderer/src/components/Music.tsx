import React from "react";
import { Audio, staticFile } from "remotion";

const dbToGain = (db: number) => Math.pow(10, db / 20);

// Trilha de fundo com volume reduzido (ducking fixo; o ducking dinâmico pode ser feito no pipeline com ffmpeg).
export const Music: React.FC<{ src?: string | null; duckingDb: number }> = ({ src, duckingDb }) =>
  src ? <Audio src={staticFile(src)} volume={dbToGain(duckingDb)} loop /> : null;
