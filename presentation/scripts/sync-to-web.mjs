/**
 * Copies the web build into the Next.js app so Vercel serves the deck at
 * /presentation on the main site.
 *
 * Anything Next.js finds in apps/web/public is served from the site root, so
 * public/presentation/index.html lands at /presentation/index.html. The bare
 * /presentation path is handled by a rewrite in apps/web/next.config.ts.
 *
 * The destination is wiped first, otherwise hashed asset filenames from older
 * builds pile up there forever and get committed.
 *
 *   npm run deploy:web
 */
import { cp, mkdir, rm, readdir, stat } from "node:fs/promises";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const SRC = join(here, "..", "dist-web");
const DEST = join(here, "..", "..", "apps", "web", "public", "presentation");

async function sizeOf(dir) {
  let total = 0;
  let files = 0;
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const p = join(dir, entry.name);
    if (entry.isDirectory()) {
      const sub = await sizeOf(p);
      total += sub.total;
      files += sub.files;
    } else {
      total += (await stat(p)).size;
      files += 1;
    }
  }
  return { total, files };
}

try {
  await stat(SRC);
} catch {
  console.error(`No build at ${SRC}. Run "npm run build:web" first.`);
  process.exit(1);
}

await rm(DEST, { recursive: true, force: true });
await mkdir(DEST, { recursive: true });
await cp(SRC, DEST, { recursive: true });

const { total, files } = await sizeOf(DEST);
console.log(`Synced ${files} files (${(total / 1024 / 1024).toFixed(1)} MB) to apps/web/public/presentation`);
console.log("Commit and push to deploy, then open /presentation on the site.");
