/**
 * SA-028 step 1: compile the browser client ahead.
 *
 *   node scripts/frontend/build.mjs [source folder] [output folder]
 *   (npm run build: src/frontend/prototypes -> src/frontend/dist)
 *
 * The image's build stage runs it; the running image holds its output and no Node. The source page
 * stays what it was, a page that compiles its screens in the browser, so local work needs no
 * build. The output is the same screens:
 *  - each .jsx file, and index.html's own inline script, turned into JavaScript by the same Babel
 *    with the same settings the browser used (@babel/standalone's for a text/babel script), then
 *    minified; they stay separate classic scripts in the same order;
 *  - React's production build and the two chat libraries, taken from node_modules (package-lock),
 *    each at the version index.html names; the build fails on another version, or if a library's
 *    bytes are not those index.html's integrity hashes name;
 *  - every script and the stylesheet under assets/, named by a hash of its own bytes, so a page
 *    can only ever get the files it was built with;
 *  - sw.js with those names, and a version that changes when anything in the build does.
 */
import { createHash } from 'node:crypto';
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import Babel from '@babel/standalone';
import { transformSync } from 'esbuild';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const MODULES = path.join(REPO, 'node_modules');

/** The file served instead of the one the source page asks another host for; null: not needed. */
const PRODUCTION = {
  'react/umd/react.development.js': 'react/umd/react.production.min.js',
  'react-dom/umd/react-dom.development.js': 'react-dom/umd/react-dom.production.min.js',
  '@babel/standalone/babel.min.js': null,
  'marked/marked.min.js': 'marked/marked.min.js',
  'dompurify/dist/purify.min.js': 'dompurify/dist/purify.min.js',
};

const CDN_TAG = /<script src="https:\/\/(?:unpkg\.com\/|cdn\.jsdelivr\.net\/npm\/)((?:@[\w.-]+\/)?[\w.-]+)@(\d+\.\d+\.\d+)\/([^"]+)" integrity="(sha384-[^"]+)" crossorigin="anonymous"><\/script>\n?/g;

const sha = (bytes, algorithm = 'sha256', encoding = 'hex') => createHash(algorithm).update(bytes).digest(encoding);
const integrity = (bytes) => `sha384-${sha(bytes, 'sha384', 'base64')}`;

/** Replace the one place `pattern` matches; a page that has none or several is not the one we know. */
function once(text, pattern, replacement, what) {
  const found = text.match(new RegExp(pattern.source, `${pattern.flags.replace('g', '')}g`)) || [];
  if (found.length !== 1) throw new Error(`index.html: ${found.length} of ${what}, expected 1`);
  return text.replace(pattern, replacement);
}

/** A text/babel script as the browser compiled it: Babel's own loader's presets and plugins. */
function compile(code, filename) {
  const out = Babel.transform(code, {
    filename,
    presets: ['react', 'env'],
    plugins: ['transform-class-properties', 'transform-object-rest-spread', 'transform-flow-strip-types'],
    babelrc: false,
    configFile: false,
  }).code;
  // No `format`: esbuild keeps every top-level name, which the other scripts read.
  return transformSync(out, { loader: 'js', minify: true, charset: 'utf8', target: 'es2015' }).code;
}

// The owner's operator screens, loaded on request: in order, and one that fails is skipped.
const OPERATOR_RUNNER = `window.saRunOperator = function (files) {
    let left = files.length;
    const settled = function () { left -= 1; if (!left) window.saOperatorLoaded(); };
    files.forEach(function (f) {
      const el = document.createElement('script');
      el.src = f;
      el.async = false;
      el.onload = settled;
      el.onerror = settled;
      document.head.appendChild(el);
    });
  };`;

export function buildClient({ src = path.join(REPO, 'src', 'frontend', 'prototypes'),
                              out = path.join(REPO, 'src', 'frontend', 'dist') } = {}) {
  src = path.resolve(src);
  out = path.resolve(out);
  if (`${src}${path.sep}`.startsWith(`${out}${path.sep}`) || `${out}${path.sep}`.startsWith(`${src}${path.sep}`)) {
    throw new Error('the output folder must be apart from the source folder');
  }
  rmSync(out, { recursive: true, force: true });     // a failed build leaves no older one behind
  const assets = {};                                 // source file -> served path
  const bytesAt = new Map();                         // served path -> bytes
  const emit = (source, name, bytes) => {
    const ext = path.extname(name);
    const served = `/assets/${name.slice(0, -ext.length)}.${sha(bytes).slice(0, 10)}${ext}`;
    assets[source] = served;
    bytesAt.set(served, bytes);
    return served;
  };
  const read = (file) => readFileSync(path.join(src, file), 'utf8');
  const emitCompiled = (file) => emit(file, file.replace(/\.jsx$/, '.js'), compile(read(file), file));

  let html = read('index.html');

  // The libraries.
  const seen = new Set();
  html = html.replace(CDN_TAG, (tag, pkg, version, rel, pinned) => {
    const asked = `${pkg}/${rel}`;
    if (!(asked in PRODUCTION)) throw new Error(`index.html asks for ${asked}, which the build does not know`);
    const installed = JSON.parse(readFileSync(path.join(MODULES, pkg, 'package.json'), 'utf8')).version;
    if (installed !== version) throw new Error(`${pkg}: index.html names ${version}, node_modules holds ${installed}`);
    if (integrity(readFileSync(path.join(MODULES, asked))) !== pinned) {
      throw new Error(`${asked}: the installed bytes are not those index.html's integrity names`);
    }
    seen.add(asked);
    const serve = PRODUCTION[asked];
    if (!serve) return '';
    const bytes = readFileSync(path.join(MODULES, serve));
    return `<script src="${emit(serve, path.basename(serve), bytes)}" integrity="${integrity(bytes)}"></script>\n`;
  });
  if (seen.size !== Object.keys(PRODUCTION).length) throw new Error(`index.html: ${seen.size} library tags, expected 5`);

  html = once(html, /<link rel="stylesheet" href="styles\.css"\/>/,
              () => `<link rel="stylesheet" href="${emit('styles.css', 'styles.css', readFileSync(path.join(src, 'styles.css')))}"/>`,
              'the stylesheet link');
  html = once(html, /<script src="chat-markdown\.js"><\/script>/,
              () => `<script src="${emit('chat-markdown.js', 'chat-markdown.js', readFileSync(path.join(src, 'chat-markdown.js')))}"></script>`,
              'chat-markdown.js');
  const demo = emit('demo-fixtures.js', 'demo-fixtures.js', readFileSync(path.join(src, 'demo-fixtures.js')));
  html = once(html, /fixtures\.src = 'demo-fixtures\.js';/, () => `fixtures.src = '${demo}';`, 'the demo fixtures');

  // The screens' files, the owner's operator screens, then the page's own script.
  html = html.replace(/<script type="text\/babel" src="([^"]+)"><\/script>/g,
                      (tag, file) => `<script src="${emitCompiled(file)}"></script>`);
  html = once(html, /window\.SA_OPERATOR_FILES = \[([^\]]*)\];/, (line, list) => {
    const files = [...list.matchAll(/'([^']+)'/g)].map((m) => `'${emitCompiled(m[1])}'`);
    return `window.SA_OPERATOR_FILES = [${files.join(', ')}];`;
  }, 'the operator file list');
  html = once(html, /\/\* build:operator-runner[\s\S]*?\/\* \/build:operator-runner \*\//,
              () => OPERATOR_RUNNER, 'the operator runner');
  html = once(html, /<script type="text\/babel">\n([\s\S]*?)<\/script>/, (tag, code) =>
    `<script src="${emit('app.jsx', 'app.js', compile(code, 'app.jsx'))}"></script>`, 'the app script');
  if (/text\/babel|<script[^>]+src="(?!\/assets\/)/.test(html)) {
    throw new Error('index.html still asks for a script the build did not compile');
  }

  // Everything else (icons, manifest) as it is.
  const handled = new Set(['index.html', 'sw.js', ...Object.keys(assets)]);
  const others = readdirSync(src, { recursive: true, withFileTypes: true })
    .filter((d) => d.isFile())
    .map((d) => path.relative(src, path.join(d.parentPath, d.name)).split(path.sep).join('/'))
    .filter((f) => !f.endsWith('.jsx') && !handled.has(f))
    .sort();

  let sw = read('sw.js');
  const stamp = sha(Buffer.concat([Buffer.from(html), Buffer.from(sw), ...[...bytesAt.keys()].sort().map(Buffer.from),
                                   ...others.map((f) => readFileSync(path.join(src, f)))])).slice(0, 8);
  let version;
  sw = once(sw, /const VERSION = '([^'-]+)';/, (line, v) => {
    version = `${v}-${stamp}`;
    return `const VERSION = '${version}';`;
  }, "sw.js's VERSION");
  sw = once(sw, /const SHELL = \[[\s\S]*?\];/, (block) => block.replace(/'\/([^']+\.(?:jsx?|css))'/g, (entry, file) => {
    if (!assets[file]) throw new Error(`sw.js lists ${file}, which the page does not load`);
    return `'${assets[file]}'`;
  }), "sw.js's SHELL");

  const part = `${out}.part-${process.pid}`;
  rmSync(part, { recursive: true, force: true });
  mkdirSync(path.join(part, 'assets'), { recursive: true });
  for (const [served, bytes] of bytesAt) writeFileSync(path.join(part, served), bytes);
  for (const f of others) cpSync(path.join(src, f), path.join(part, f), { recursive: true });
  writeFileSync(path.join(part, 'index.html'), html);
  writeFileSync(path.join(part, 'sw.js'), sw);
  if (existsSync(out)) rmSync(out, { recursive: true, force: true });
  renameSync(part, out);
  return { assets, version };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [src, out] = process.argv.slice(2);
  const { assets, version } = buildClient({ ...(src && { src }), ...(out && { out }) });
  console.log(`Built ${Object.keys(assets).length} files, version ${version}.`);
}
