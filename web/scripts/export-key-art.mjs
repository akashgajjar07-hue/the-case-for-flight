// Responsive key-art derivatives. Never larger than the native master. Usage: node scripts/export-key-art.mjs <masters dir>
import { mkdirSync, statSync } from "node:fs";
import sharp from "sharp";

const src = process.argv[2];
const out = "public/assets/art";
mkdirSync(out, { recursive: true });
const JOBS = [["hero-desktop", "hero-desktop-master.png", [840, 1260, 1672]], ["hero-mobile", "hero-mobile-master-retouched.png", [600, 941]], ["weather-sky", "weather-sky-master.png", [840, 1260, 1672]]];
for (const [name, file, widths] of JOBS) {
  const meta = await sharp(`${src}/${file}`).metadata();
  for (const w of widths) {
    if (w > meta.width) throw new Error(`${name}: ${w} is wider than the native ${meta.width}`);
    const img = sharp(`${src}/${file}`).resize(w);
    await img.clone().avif({ quality: 60, effort: 6, chromaSubsampling: "4:4:4" }).toFile(`${out}/${name}-${w}.avif`);
    await img.clone().webp({ quality: 82, smartSubsample: true }).toFile(`${out}/${name}-${w}.webp`);
    console.log(name, w, Math.round(statSync(`${out}/${name}-${w}.avif`).size / 1024) + " KB avif", Math.round(statSync(`${out}/${name}-${w}.webp`).size / 1024) + " KB webp");
  }
}
