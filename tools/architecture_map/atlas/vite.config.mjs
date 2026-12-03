import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { viteSingleFile } from 'vite-plugin-singlefile';
import { parse } from 'yaml';
import { CURATED, sourceHash } from './scripts/source-hash.mjs';
import { readingOf, writtenParts } from './scripts/written-parts.mjs';
import { checkTiers } from './src/lib/atlas.js';
import { checkGlossary } from './src/lib/glossary.js';
import { checkMoney } from './src/lib/money.js';
import { citedSections, cutKt } from './src/lib/kt.js';
import { checkSynonyms } from './src/lib/words.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(here, '../../..');
const MODEL = path.resolve(REPO, 'docs/architecture-map/model.json');
const DESIGN = path.resolve(REPO, 'docs/TECHNICAL_DESIGN.md');

/** The model, the curated tiers, the written parts and the technical design's cited passages go
 *  into the page as data (a page opened from disk cannot fetch a file). The build stops when
 *  the tiers cannot draw the model, the synonyms cannot be read, the money rules do not cover
 *  the model's trees, or the glossary or a written part names what the model lacks. */
const embedData = () => ({
  name: 'embed-atlas-data',
  transformIndexHtml() {
    const model = JSON.parse(readFileSync(MODEL, 'utf8'));
    const curated = parse(readFileSync(path.resolve(here, CURATED), 'utf8'));
    const problems = [...checkTiers(model, curated), ...checkSynonyms(curated.synonyms),
      ...checkMoney(model, curated.money),
      ...checkGlossary(model, curated.glossary, readingOf(REPO))];
    if (problems.length) throw new Error(`curated/atlas.yaml: ${problems.join('; ')}`);
    const written = writtenParts({ atlasDir: here, repo: REPO, model, parse });
    const kt = cutKt(readFileSync(DESIGN, 'utf8'), citedSections(written));
    // `<` only occurs inside JSON strings, where < reads the same and cannot end the tag
    const data = (value) => JSON.stringify(value).replace(/</g, '\\u003c');
    return [
      { tag: 'meta', attrs: { name: 'atlas-source', content: sourceHash(here) }, injectTo: 'head' },
      { tag: 'script', attrs: { type: 'application/json', id: 'model' }, children: data(model),
        injectTo: 'body-prepend' },
      { tag: 'script', attrs: { type: 'application/json', id: 'atlas' }, children: data(curated),
        injectTo: 'body-prepend' },
      { tag: 'script', attrs: { type: 'application/json', id: 'written' }, children: data(written),
        injectTo: 'body-prepend' },
      { tag: 'script', attrs: { type: 'application/json', id: 'kt' }, children: data(kt),
        injectTo: 'body-prepend' },
    ];
  },
});

export default defineConfig({
  root: here,
  plugins: [embedData(), viteSingleFile({ removeViteModuleLoader: true })],
  build: {
    outDir: path.join(here, 'dist'),
    emptyOutDir: true,
    target: 'es2022',
    modulePreload: false,
    reportCompressedSize: false,
    chunkSizeWarningLimit: 1000,
  },
  logLevel: 'warn',
});
