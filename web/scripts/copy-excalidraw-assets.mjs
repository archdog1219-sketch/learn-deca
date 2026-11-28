import { cpSync, existsSync, mkdirSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const webRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const sourceRoot = path.join(webRoot, "node_modules", "@excalidraw", "excalidraw", "dist", "prod");
const targetRoot = path.join(webRoot, "public", "excalidraw");

/**
 * Copy Excalidraw's stylesheet and fonts into Next's public tree.
 *
 * The stylesheet is served as a static file instead of imported, because Next's CSS
 * minifier cannot process its `initial` values (the build fails with "Cannot find
 * css-initial-value"). The fonts are self-hosted so the whiteboard works offline and
 * never calls a CDN; the panel points `EXCALIDRAW_ASSET_PATH` at this folder.
 */
export function copyExcalidrawAssets() {
  if (!existsSync(sourceRoot)) {
    throw new Error(`Missing Excalidraw assets at ${sourceRoot}. Run npm install first.`);
  }
  rmSync(targetRoot, { recursive: true, force: true });
  mkdirSync(targetRoot, { recursive: true });
  cpSync(path.join(sourceRoot, "index.css"), path.join(targetRoot, "index.css"));
  cpSync(path.join(sourceRoot, "fonts"), path.join(targetRoot, "fonts"), { recursive: true });
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  copyExcalidrawAssets();
}
