// A fingerprint of what the built page is made from, written into it, so a test can tell
// that the committed page was built from the committed source. The curated tiers are part
// of it; the model is not: it changes with the code, and the page shows the commit it was
// read at (a test compares what the model says with what the page holds).
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';
import path from 'node:path';

const TOP = ['.npmrc', 'index.html', 'package-lock.json', 'package.json', 'vite.config.mjs'];
const FOLDERS = ['scripts', 'src'];
export const CURATED = '../model/curated/atlas.yaml';

export function atlasFiles(atlasDir) {
  const found = [...TOP, CURATED];
  const walk = (relative) => {
    for (const entry of readdirSync(path.join(atlasDir, relative), { withFileTypes: true })) {
      const child = `${relative}/${entry.name}`;
      if (entry.isDirectory()) walk(child);
      else found.push(child);
    }
  };
  FOLDERS.forEach(walk);
  return found.sort();
}

export function sourceHash(atlasDir) {
  const hash = createHash('sha256');
  for (const file of atlasFiles(atlasDir)) {
    const text = readFileSync(path.join(atlasDir, file), 'utf8').replace(/\r\n/g, '\n');
    hash.update(`${file}\0${text}\0`);
  }
  return `sha256:${hash.digest('hex')}`;
}
