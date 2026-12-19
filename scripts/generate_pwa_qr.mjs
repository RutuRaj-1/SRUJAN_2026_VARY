#!/usr/bin/env node
import { mkdirSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

const require = createRequire(import.meta.url);
const QRCode = require(path.resolve("frontend/node_modules/qrcode"));

const rawUrl = process.argv[2]?.trim();
const outDir = path.resolve(process.argv[3] || "data/qr");

if (!rawUrl) {
  console.error("Usage: node scripts/generate_pwa_qr.mjs https://<verified-deployed-domain> [outDir]");
  process.exit(1);
}

let parsed;
try {
  parsed = new URL(rawUrl);
} catch {
  console.error(`Invalid URL: ${rawUrl}`);
  process.exit(1);
}

if (
  parsed.protocol !== "https:" ||
  parsed.hostname === "localhost" ||
  parsed.hostname === "127.0.0.1"
) {
  console.error("Refusing QR generation: a verified non-localhost HTTPS URL is required.");
  process.exit(1);
}

mkdirSync(outDir, { recursive: true });
const pngPath = path.join(outDir, "jansetu-pwa-qr.png");
const svgPath = path.join(outDir, "jansetu-pwa-qr.svg");
const metaPath = path.join(outDir, "jansetu-pwa-qr.json");

await QRCode.toFile(pngPath, parsed.origin, {
  width: 512,
  margin: 2,
  color: { dark: "#1B365D", light: "#FFFFFF" },
});
const svg = await QRCode.toString(parsed.origin, {
  type: "svg",
  width: 320,
  margin: 2,
  color: { dark: "#1B365D", light: "#FFFFFF" },
});
writeFileSync(svgPath, svg, "utf8");
writeFileSync(
  metaPath,
  JSON.stringify({ url: parsed.origin, generated_at_utc: new Date().toISOString() }, null, 2),
  "utf8"
);
console.log(`Generated QR codes for ${parsed.origin}:\n- ${pngPath}\n- ${svgPath}\n- ${metaPath}`);
