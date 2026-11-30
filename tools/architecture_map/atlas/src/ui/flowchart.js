// A part's logic as flowcharts, one for each tree: the 3D viewer's own `buildFlow` (the
// boxes and arrows) laid out by ELK, the layout engine it uses. ATLAS-9 moves buildFlow here
// when it removes the viewer. A box that names code can take the focus, and shows the
// `file::function` under the chart on focus as well as on hover.
import ELK from 'elkjs/lib/elk.bundled.js';
import { buildFlow } from '../../../viewer/src/lib/flow.js';
import { namedCode } from '../lib/logic.js';
import { repoHref } from '../lib/atlas.js';
import { h, s, text } from './dom.js';

const KIND_WORD = { start: 'Start', step: 'Step', decision: 'Decision', end: 'Outcome', list: 'Details' };
const SMALLEST_FIT = 0.75; // below this the words cannot be read, so the chart scrolls
const SIZE = { line: 18, maxWidth: 236, listWidth: 300, bullet: 14 };
const PAD = { x: 14, y: 9, point: 18 }; // `point` is the extra width of a decision's ends
const CODE_LINE = '‹/› code';

let engine = null; // made when the first chart is drawn
let ruler = null;
const widths = new Map();

/** How wide the page draws `words`, measured by the same SVG text and styles as the boxes: a
 *  canvas measures a wide font several per cent short, and words then spill out of boxes. */
function widthOf(words, cls = 'row') {
  const key = `${cls}\u0000${words}`;
  if (!widths.has(key)) {
    if (!ruler?.isConnected) {
      ruler = s('svg', { class: 'ruler', 'aria-hidden': 'true' }, s('text', {}, s('tspan', {})));
      document.body.append(ruler);
    }
    const span = ruler.querySelector('tspan');
    span.setAttribute('class', cls);
    span.textContent = words;
    widths.set(key, span.getComputedTextLength());
  }
  return widths.get(key);
}

/** Words in lines no wider than `maxWidth`; a word longer than a line (a path) is cut. */
function wrap(words, maxWidth, measure) {
  const lines = [];
  let line = '';
  const push = () => { if (line) lines.push(line); line = ''; };
  for (let word of String(words).split(/\s+/).filter(Boolean)) {
    if (measure(line ? `${line} ${word}` : word) <= maxWidth) {
      line = line ? `${line} ${word}` : word;
      continue;
    }
    push();
    while (measure(word) > maxWidth && word.length > 1) {
      let cut = word.length - 1;
      while (cut > 1 && measure(word.slice(0, cut)) > maxWidth) cut -= 1;
      lines.push(word.slice(0, cut));
      word = word.slice(cut);
    }
    line = word;
  }
  push();
  return lines.length ? lines : [''];
}

function sized(node, measure) {
  const isList = node.kind === 'list';
  const rows = isList
    ? node.items.flatMap((item) => wrap(item, SIZE.listWidth, measure)
      .map((words, i) => ({ words, first: i === 0 })))
    : wrap(node.text, SIZE.maxWidth, measure).map((words) => ({ words, first: false }));
  if (node.refs.length) rows.push({ words: CODE_LINE, first: false, code: true });
  const widest = Math.max(...rows.map((row) => measure(row.words, row.code ? 'codeline' : 'row')));
  const extra = isList ? SIZE.bullet : node.kind === 'decision' ? PAD.point * 2 : node.kind === 'step' ? 0 : 8;
  const gaps = isList ? (node.items.length - 1) * 4 : 0;
  return {
    ...node, rows,
    width: Math.ceil(widest + PAD.x * 2 + extra),
    height: Math.ceil(rows.length * SIZE.line + gaps + PAD.y * 2),
  };
}

const OPTIONS = {
  'elk.algorithm': 'layered',
  'elk.edgeRouting': 'ORTHOGONAL',
  'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES',
  'elk.layered.nodePlacement.strategy': 'BRANDES_KOEPF',
  'elk.layered.nodePlacement.favorStraightEdges': 'true',
  'elk.spacing.nodeNode': '14',
  'elk.spacing.edgeNode': '14',
  'elk.layered.spacing.nodeNodeBetweenLayers': '34',
  'elk.padding': '[top=6,left=6,bottom=6,right=6]',
};

async function layoutOne(graph, refsOf) {
  engine ??= new ELK();
  const nodes = graph.nodes.map((node) => sized({ ...node, refs: refsOf(node.text) }, widthOf));
  const labels = (edge) => (edge.label ? [{ id: `${edge.id}-label`, text: edge.label,
    width: Math.ceil(widthOf(edge.label, 'edgelabel')) + 6, height: 16 }] : []);
  const result = await engine.layout({
    id: 'root',
    layoutOptions: { ...OPTIONS, 'elk.direction': graph.sequential ? 'DOWN' : 'RIGHT' },
    children: nodes.map((n) => ({ id: n.id, width: n.width, height: n.height })),
    edges: graph.edges.map((e) => ({ id: e.id, sources: [e.from], targets: [e.to], labels: labels(e) })),
  });
  const placed = new Map(result.children.map((c) => [c.id, c]));
  const byId = new Map(graph.edges.map((e) => [e.id, e]));
  return {
    width: Math.ceil(result.width),
    height: Math.ceil(result.height),
    nodes: nodes.map((n) => ({ ...n, x: placed.get(n.id).x, y: placed.get(n.id).y })),
    edges: result.edges.map((e) => {
      const section = e.sections?.[0];
      return { ...byId.get(e.id),
        points: section ? [section.startPoint, ...(section.bendPoints ?? []), section.endPoint] : [],
        labelAt: e.labels?.[0] ?? null };
    }),
  };
}

/** A decision is a hexagon, a start or an outcome a pill, a step or a list a rounded box. */
function shapeOf(node) {
  const { width: w, height: height_, kind } = node;
  if (kind === 'decision') {
    const p = Math.min(PAD.point, height_ / 2);
    return s('polygon', { class: 'shape',
      points: `0,${height_ / 2} ${p},0 ${w - p},0 ${w},${height_ / 2} ${w - p},${height_} ${p},${height_}` });
  }
  const radius = kind === 'step' || kind === 'list' ? 6 : height_ / 2;
  return s('rect', { class: 'shape', width: w, height: height_, rx: Math.min(radius, 18), ry: Math.min(radius, 18) });
}

function textOf(node) {
  const list_ = node.kind === 'list';
  let y = PAD.y + SIZE.line / 2;
  return s('text', { 'dominant-baseline': 'central', 'text-anchor': list_ ? 'start' : 'middle', fill: 'var(--ink)' },
    node.rows.map((row, i) => {
      if (list_ && row.first && i > 0) y += 4;
      const at = y;
      y += SIZE.line;
      const x = list_ ? PAD.x + (row.code ? 0 : SIZE.bullet) : node.width / 2;
      const bits = [s('tspan', { x, y: at, class: row.code ? 'codeline' : 'row' }, text(row.words))];
      if (list_ && row.first) bits.unshift(s('tspan', { x: PAD.x, y: at, 'aria-hidden': 'true' }, text('•')));
      return bits;
    }));
}

function nodeOf(node, readout) {
  const attrs = { class: `fnode fnode-${node.kind}`, transform: `translate(${node.x},${node.y})`,
    'data-kind': node.kind, 'data-node': node.id };
  const named = node.refs.length;
  if (named) {
    Object.assign(attrs, { class: `${attrs.class} hascode`, tabindex: '0', role: 'group',
      'data-refs': node.refs.join(' '),
      'aria-label': `${KIND_WORD[node.kind]}: ${node.text}. Code named here: ${node.refs.join(', ')}` });
  }
  const group = s('g', attrs, s('title', {}, text(`${KIND_WORD[node.kind]}: ${node.text}`)),
    shapeOf(node), textOf(node));
  if (named) {
    for (const event of ['focus', 'pointerenter']) group.addEventListener(event, () => readout(node.refs));
    group.addEventListener('click', () => group.focus());
  }
  return group;
}

function edgeOf(edge, marker) {
  if (!edge.points.length) return null;
  const path = edge.points.map((p, i) => `${i ? 'L' : 'M'}${p.x},${p.y}`).join(' ');
  const at = edge.labelAt;
  return s('g', { class: `fedge fedge-${edge.type}`, 'data-from': edge.from, 'data-to': edge.to,
    'data-label': edge.label },
  s('path', { d: path, fill: 'none', 'marker-end': `url(#${marker})` }),
  edge.label && at ? [
    s('rect', { class: 'labelback', x: at.x - 2, y: at.y - 1, width: at.width + 4, height: at.height + 2, rx: 3 }),
    s('text', { class: 'edgelabel', x: at.x + at.width / 2, y: at.y + at.height / 2,
      'text-anchor': 'middle', 'dominant-baseline': 'central', fill: 'var(--ink2)' }, text(edge.label)),
  ] : null);
}

function chartOf(graph, id, index, total, readout) {
  const marker = `arrow-${id.replace('.', '-')}-${index}`;
  return s('svg', { width: graph.width, height: graph.height, viewBox: `0 0 ${graph.width} ${graph.height}`,
    role: 'group', 'aria-label': `Flowchart ${index + 1} of ${total} for ${id}`, translate: 'no',
    'data-graph': index },
  s('defs', {}, s('marker', { id: marker, viewBox: '0 0 10 10', refX: 9, refY: 5, markerWidth: 7,
    markerHeight: 7, orient: 'auto-start-reverse' }, s('path', { d: 'M0,0 L10,5 L0,10 z', class: 'arrowhead' }))),
  graph.edges.map((edge) => edgeOf(edge, marker)),
  graph.nodes.map((node) => nodeOf(node, readout)));
}

/** The flowchart view of one part: `node` to place, `show()` to draw it the first time it is
 *  asked for (drawing is left until then). */
export function flowchart(id, roots, ownRefs, allRefs) {
  const status = h('p', { class: 'meta', role: 'status' });
  const readout = h('p', { class: 'flowcode meta' },
    'A box marked “‹/› code” names code: point at it or Tab to it, and its file and function show here.');
  const showCode = (refs) => readout.replaceChildren('Code named in that box: ',
    ...refs.flatMap((ref, i) => [i ? ', ' : '', h('a', { href: repoHref(ref.split('::')[0]), translate: 'no' }, ref)]));
  const scroll = h('div', { class: 'flowscroll', tabindex: '0', role: 'region', 'aria-label': `Flowchart of ${id}` });
  let zoom = 'fit';
  let drawn = [];
  let started = false;

  const scaleNow = () => {
    if (zoom !== 'fit') return zoom;
    const widest = Math.max(...drawn.map((graph) => graph.width), 1);
    const room = scroll.clientWidth - 16;
    return room > 0 ? Math.min(1, Math.max(SMALLEST_FIT, room / widest)) : 1;
  };
  const resize = () => {
    const scale = scaleNow();
    scroll.querySelectorAll('svg').forEach((svg, i) => {
      svg.setAttribute('width', String(Math.ceil(drawn[i].width * scale)));
      svg.setAttribute('height', String(Math.ceil(drawn[i].height * scale)));
    });
    fit.setAttribute('aria-pressed', String(zoom === 'fit'));
    full.setAttribute('aria-pressed', String(zoom === 1));
  };
  const button = (label, words, press) => h('button', { type: 'button', class: 'btn', 'aria-label': label,
    onclick: () => { press(); resize(); } }, words);
  const smaller = button('Smaller', '−', () => { zoom = Math.max(0.4, scaleNow() / 1.2); });
  const larger = button('Larger', '+', () => { zoom = Math.min(2.5, scaleNow() * 1.2); });
  const fit = button('Fit to the width', 'Fit', () => { zoom = 'fit'; });
  const full = button('Full size', '100%', () => { zoom = 1; });
  const node = h('div', { class: 'flow', 'data-flow-of': id },
    h('div', { class: 'flowtools', role: 'group', 'aria-label': 'Flowchart size' }, smaller, larger, fit, full),
    readout, status, scroll);

  const refsOf = (words) => namedCode(words, ownRefs, allRefs);
  async function show() {
    if (started) { resize(); return; }
    started = true;
    status.textContent = 'Drawing the flowchart…';
    try {
      const graphs = buildFlow(roots);
      drawn = await Promise.all(graphs.map((graph) => layoutOne(graph, refsOf)));
      scroll.replaceChildren(...drawn.map((graph, i) => chartOf(graph, id, i, drawn.length, showCode)));
      resize();
      // a chart wider than the screen opens on its start, not on its left edge
      const start = drawn[0].nodes[0];
      scroll.scrollLeft = Math.max(0, (start.x + start.width / 2) * scaleNow() - scroll.clientWidth / 2);
      status.textContent = 'Flowchart drawn. The Tree view holds the same logic in words.';
      node.dataset.ready = 'true';
      delete node.dataset.failed;
      new ResizeObserver(() => { if (zoom === 'fit') resize(); }).observe(scroll);
    } catch (error) {
      started = false;
      status.textContent = `The flowchart could not be drawn (${error?.message ?? error}). The Tree view holds the same logic.`;
      node.dataset.failed = 'true';
    }
  }
  return { node, show };
}
