// A fingerprint of what the built page is made from, written into it, so a test can tell
// that the committed page was built from the committed source. The curated tiers and the
// written parts are part of it; the model is not: it changes with the code, and the page
// shows the commit it was read at (a test compares what the model says with what the page
// holds).
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import path from 'node:path';
import { NOT_CHAPTERS } from '../src/lib/written.js';

const TOP = ['.npmrc', 'index.html', 'package-lock.json', 'package.json', 'vite.config.mjs'];
const FOLDERS = ['scripts', 'src'];
export const CURATED = '../model/curated/atlas.yaml';
export const WRITTEN = '../model/curated/atlas';
// the one file the page takes from the 3D viewer: how a logic tree becomes a flowchart
const BORROWED = ['../viewer/src/lib/flow.js'];

/** The written parts: every YAML file of curated/atlas that is a chapter file. One named
 *  wrongly is listed too, so that the build refuses it instead of passing it over. */
export function writtenFiles(atlasDir) {
  const folder = path.join(atlasDir, WRITTEN);
  if (!existsSync(folder)) return [];
  return readdirSync(folder)
    .filter((name) => /\.ya?ml$/.test(name) && !NOT_CHAPTERS.includes(name))
    .sort();
}

export function atlasFiles(atlasDir) {
  const found = [...TOP, CURATED, ...BORROWED,
    ...writtenFiles(atlasDir).map((name) => `${WRITTEN}/${name}`)];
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
