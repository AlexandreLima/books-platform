// Teste de contrato: valida um timeline.json (gerado pelo pipeline Python) contra o zod de src/schema.ts.
// Uso: node --experimental-strip-types scripts/validate-timeline.mjs <timeline.json>
import { readFileSync } from "node:fs";
import { timelineSchema } from "../src/schema.ts";

const file = process.argv[2];
if (!file) {
  console.error("Uso: node --experimental-strip-types scripts/validate-timeline.mjs <timeline.json>");
  process.exit(2);
}
const result = timelineSchema.safeParse(JSON.parse(readFileSync(file, "utf-8")));
if (!result.success) {
  console.error(`timeline.json não bate com renderer/src/schema.ts:\n${JSON.stringify(result.error.issues, null, 2)}`);
  process.exit(1);
}
console.log(`ok: ${result.data.scenes.length} cenas, ${result.data.duration_frames} frames`);
