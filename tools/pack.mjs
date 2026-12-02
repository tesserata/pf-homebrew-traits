import { compilePack } from "@foundryvtt/foundryvtt-cli";
import { readdir, rm } from "node:fs/promises";

const SRC = "src/packs";
const OUT = "packs";

for (const name of await readdir(SRC)) {
  await rm(`${OUT}/${name}`, { recursive: true, force: true });
  await compilePack(`${SRC}/${name}`, `${OUT}/${name}`, { log: true });
  console.log(`Packed ${name}`);
}
