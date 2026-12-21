// Generates the BOPI favicon and PWA icons into ./public.
// Usage: npm run icons   (needs: npm i -D sharp)
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const BG = "#ff9f43";     // background (accent)
const INK = "#1a0f02";    // pitch lines
const publicDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../public");

const pitch = `
  <g fill="none" stroke="${INK}" stroke-width="16" stroke-linecap="round" stroke-linejoin="round">
    <rect x="96" y="136" width="320" height="240" rx="36"/>
    <line x1="256" y1="136" x2="256" y2="376"/>
    <circle cx="256" cy="256" r="46"/>
    <rect x="96" y="206" width="50" height="100" rx="6"/>
    <rect x="366" y="206" width="50" height="100" rx="6"/>
  </g>
  <circle cx="256" cy="256" r="9" fill="${INK}"/>`;

const svg = (background, content) =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">${background}${content}</svg>`;

// Rounded icon for "any" purpose and the favicon.
const roundedSvg = svg(`<rect width="512" height="512" rx="112" fill="${BG}"/>`, pitch);
// Full-bleed icon with a smaller pitch, so Android can crop it into any shape.
const maskableSvg = svg(
  `<rect width="512" height="512" fill="${BG}"/>`,
  `<g transform="translate(256 256) scale(0.85) translate(-256 -256)">${pitch}</g>`
);

const png = (source, size, file) =>
  sharp(Buffer.from(source), { density: 384 }).resize(size, size).png().toFile(path.join(publicDir, file));

await mkdir(path.join(publicDir, "icons"), { recursive: true });
await writeFile(path.join(publicDir, "favicon.svg"), roundedSvg);
await Promise.all([
  png(roundedSvg, 192, "icons/icon-192.png"),
  png(roundedSvg, 512, "icons/icon-512.png"),
  png(maskableSvg, 512, "icons/maskable-512.png"),
  png(maskableSvg, 180, "apple-touch-icon.png")
]);

console.log("Icons written to", publicDir);