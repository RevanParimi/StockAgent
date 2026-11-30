// The search dialog: Ctrl-K or the Search button. Real links, moved through with the arrows.
import { KIND_LABEL, buildIndex, search } from '../lib/search.js';
import { h } from './dom.js';

const LIMIT = 30;

export function setupSearch(ctx, openButton) {
  let entries = null;           // built when first needed
  const input = h('input', {
    id: 'search-input', type: 'text', autocomplete: 'off', spellcheck: 'false',
    placeholder: 'Try advisor.exit_rule, morning brief or /analyse…',
  });
  const count = h('p', { class: 'count', role: 'status' });
  const list = h('ul', { class: 'results' });
  const close = h('button', { class: 'btn', type: 'button', onclick: () => dialog.close() }, 'Close');
  const dialog = h('dialog', { id: 'search', 'aria-labelledby': 'search-title' },
    h('h2', { id: 'search-title' }, 'Search the Atlas'),
    h('label', { for: 'search-input' }, 'Parts, settings, jobs, routes and files'),
    input, count, list, close);
  document.body.append(dialog);

  const links = () => [...list.querySelectorAll('a')];

  function draw() {
    entries ??= buildIndex(ctx.model);
    const { total, results } = search(entries, input.value, LIMIT);
    list.replaceChildren(...results.map((entry) => h('li', {}, h('a', {
      href: entry.href, 'data-kind': entry.kind, 'data-id': entry.id,
      onclick: () => {
        dialog.close();
        // the same address again does not change the hash, so draw it again by hand
        if (entry.href === window.location.hash) ctx.render();
      },
    },
    h('span', { class: 'kind' }, KIND_LABEL[entry.kind]),
    h('span', { class: 'name', translate: ['setting', 'route', 'file'].includes(entry.kind) ? 'no' : null }, entry.title),
    h('span', { class: 'detail' }, entry.detail)))));
    if (!input.value.trim()) count.textContent = '';
    else if (!total) count.textContent = `Nothing matches “${input.value.trim()}”. Try a shorter word.`;
    else if (total > LIMIT) count.textContent = `${total} results; the first ${LIMIT} are shown. Type more to narrow them.`;
    else count.textContent = `${total} result${total === 1 ? '' : 's'}`;
    links()[0]?.classList.add('first');
  }

  function open() {
    if (!dialog.open) dialog.showModal();
    input.focus();
    input.select();
    draw();
  }

  input.addEventListener('input', draw);
  dialog.addEventListener('keydown', (event) => {
    if (event.isComposing) return;
    const all = links();
    const at = all.indexOf(document.activeElement);
    if (event.key === 'Enter' && document.activeElement === input) {
      event.preventDefault();
      all[0]?.click();
    } else if (event.key === 'ArrowDown' && all.length) {
      event.preventDefault();
      all[Math.min(all.length - 1, at + 1)].focus();
    } else if (event.key === 'ArrowUp' && at >= 0) {
      event.preventDefault();
      (at === 0 ? input : all[at - 1]).focus();
    }
  });
  // a click on the dimmed page around the box closes it; one on the box's own edge does not
  dialog.addEventListener('click', (event) => {
    if (event.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    const outside = event.clientX < box.left || event.clientX > box.right
      || event.clientY < box.top || event.clientY > box.bottom;
    if (outside) dialog.close();
  });
  openButton.addEventListener('click', open);
  window.addEventListener('keydown', (event) => {
    if ((event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey
      && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      open();
    }
  });
}
