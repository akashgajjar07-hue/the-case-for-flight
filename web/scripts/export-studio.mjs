// Studio render derivatives at 1x and 2x, WebP and AVIF, transparent. Usage: node scripts/export-studio.mjs <renders dir>
import { mkdirSync, statSync } from "node:fs";
import sharp from "sharp";

const src = process.argv[2], out = "public/assets/renders";
mkdirSync(out, { recursive: true });
const SIZES = { "drone-34-left": 800, "drone-34-left-parcel": 800, "drone-side": 600, "drone-top": 600, "van-34-right": 800, "van-side": 800,
  "courier-34-right": 800, "courier-side": 800, "parcel-34": 300, "drone-sprite": 240, "van-sprite": 240, "courier-sprite": 240 };
let total = 0;
for (const [name, w] of Object.entries(SIZES)) {
  const meta = await sharp(`${src}/${name}.png`).metadata();
  for (const width of [w, w * 2]) {
    if (width > meta.width) throw new Error(`${name}: ${width} is wider than the render`);
    const h = Math.round((meta.height / meta.width) * width);
    const mask = Buffer.from(`<svg width="${width}" height="${h}"><defs><radialGradient id="g" cx="50%" cy="50%" r="50%"><stop offset="0.72" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs><rect width="100%" height="100%" fill="url(#g)"/></svg>`);
    const base = await sharp(`${src}/${name}.png`).resize(width).ensureAlpha().composite([{ input: mask, blend: "dest-in" }]).png().toBuffer();
    const img = sharp(base);
    await img.clone().webp({ quality: 84, alphaQuality: 90 }).toFile(`${out}/${name}-${width}.webp`);
    await img.clone().avif({ quality: 62 }).toFile(`${out}/${name}-${width}.avif`);
    total += statSync(`${out}/${name}-${width}.webp`).size;
  }
}
console.log(`renders exported, ${Math.round(total / 1024)} KB of WebP`);
