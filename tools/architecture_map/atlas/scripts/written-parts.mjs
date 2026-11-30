// The build's step for the written parts: read curated/atlas, and hold what it says to the
// model. It throws on any fault, so that the build stops. In a file of its own, without Vite,
// so that a test can run it. `parse` reads one file's text: the build passes YAML's.
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { loadWritten, sectionNumbers } from '../src/lib/written.js';
import { WRITTEN, writtenFiles } from './source-hash.mjs';

/** What the guard reads of the repository: a model file's source, the technical design's
 *  section numbers, and whether a path is there (never outside the repository). */
export function readingOf(repo) {
  return {
    readSource: (file) => readFileSync(path.resolve(repo, file), 'utf8'),
    ktSections: sectionNumbers(readFileSync(path.resolve(repo, 'docs/TECHNICAL_DESIGN.md'), 'utf8')),
    exists: (file) => !path.isAbsolute(file) && !file.split('/').includes('..')
      && !file.split('/').some((step) => step.startsWith('.') && step !== '.github')
      && existsSync(path.resolve(repo, file)),
  };
}

/** The written parts the page holds, `{chapters, asked}`. */
export function writtenParts({ atlasDir, repo, model, parse }) {
  const files = writtenFiles(atlasDir).map((name) => {
    try {
      return { name, data: parse(readFileSync(path.resolve(atlasDir, WRITTEN, name), 'utf8')) };
    } catch (error) {
      throw new Error(`curated/atlas/${name} cannot be read: ${error.message}`);
    }
  });
  const { written, problems } = loadWritten(model, files, readingOf(repo));
  if (problems.length) throw new Error(`curated/atlas: ${problems.join('; ')}`);
  return written;
}
