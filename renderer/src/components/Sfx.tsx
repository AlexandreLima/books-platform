import React from "react";
import { Audio, Sequence, staticFile } from "remotion";

// Efeitos sonoros gerados pelo próprio projeto (renderer/scripts/gerar_sfx.py): sem Content ID nem atribuição.
export type SfxName = "whoosh" | "pop";

const VOLUME: Record<SfxName, number> = { whoosh: 0.22, pop: 0.16 };

export const Sfx: React.FC<{ name: SfxName; from?: number }> = ({ name, from = 0 }) => (
  <Sequence from={from} durationInFrames={30} name={`sfx ${name}`} layout="none">
    <Audio src={staticFile(`sfx/${name}.wav`)} volume={VOLUME[name]} />
  </Sequence>
);
