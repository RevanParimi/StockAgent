// The two element makers every view uses. Text goes in as text nodes, never as markup.
const SVG = 'http://www.w3.org/2000/svg';

const kidsOf = (kids) => kids.flat(Infinity)
  .filter((kid) => kid !== null && kid !== undefined && kid !== false);

export function h(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value === false || value === null || value === undefined) continue;
    if (name === 'class') node.className = value;
    else if (name.startsWith('on')) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? '' : value);
  }
  node.append(...kidsOf(kids));
  return node;
}

export function s(tag, attrs = {}, ...kids) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  node.append(...kidsOf(kids));
  return node;
}

export const text = (value) => document.createTextNode(String(value));

/** A name of the code: never translated. */
export const code = (value) => h('code', { translate: 'no' }, value);
