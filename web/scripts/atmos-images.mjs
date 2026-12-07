// Responsive AVIF / WebP / JPEG versions of the renders. Usage: node scripts/atmos-images.mjs <renders dir> <hero out> <stills out>
import { mkdirSync, statSync } from "node:fs";
import sharp from "sharp";

const [renders, heroOut, stillOut] = process.argv.slice(2);
mkdirSync(heroOut, { recursive: true });
mkdirSync(stillOut, { recursive: true });
const kb = (f) => `${f.split("/").pop()} ${(statSync(f).size / 1024).toFixed(0)} KB`;
for (const [name, widths] of [["hero_desktop", [1280, 1920, 2880, 3840]], ["hero_portrait", [720, 1080, 1440, 2160]]]) {
  const src = `${renders}/final/${name}.png`;
  for (const w of widths) {
    const img = sharp(src).resize(w);
    for (const [ext, make] of [["avif", () => img.clone().avif({ quality: 58 })], ["webp", () => img.clone().webp({ quality: 80 })]]) {
      const f = `${heroOut}/${name.replace("_", "-")}-${w}.${ext}`;
      await make().toFile(f);
      console.log(kb(f));
    }
  }
  const f = `${heroOut}/${name.replace("_", "-")}-fallback.jpg`;
  await sharp(src).resize(widths[1]).jpeg({ quality: 82, mozjpeg: true }).toFile(f);
  console.log(kb(f));
}
for (const name of ["drone-assembled", "drone-exploded", "sprite-drone", "sprite-van", "sprite-parcel"]) {
  const f = `${stillOut}/${name}.webp`;
  await sharp(`${renders}/stills/${name}.png`).webp({ quality: 84, alphaQuality: 90 }).toFile(f);
  console.log(kb(f));
}
await sharp(`${renders}/final/hero_desktop.png`).resize(1600).png().toFile(`${renders}/final/preview_desktop.png`);
await sharp(`${renders}/final/hero_portrait.png`).resize(900).png().toFile(`${renders}/final/preview_portrait.png`);
