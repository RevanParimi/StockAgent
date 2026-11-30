// Motion means data: only dots of sap move. DESIGN.md section 11.7.
import { s } from './dom.js';

export const REDUCED = window.matchMedia('(prefers-reduced-motion: reduce)');
let paused = false;

/** A dot of sap that travels once along a path in four seconds. With "reduce motion" there
 *  is no dot at all. `begin` staggers dots that start together. */
export function sapAlong(path, attrs, begin = '0s') {
  if (REDUCED.matches) return null;
  return s('circle', attrs, s('animateMotion', { dur: '4s', begin, repeatCount: 'indefinite', path }));
}

export function applyPause(root = document) {
  const drawings = root.matches?.('svg') ? [root] : root.querySelectorAll('svg');
  for (const drawing of drawings) {
    if (paused) drawing.pauseAnimations();
    else drawing.unpauseAnimations();
  }
}

/** Pause is offered only where something is moving. */
export function offerPause(button) {
  button.hidden = !document.querySelector('main animate, main animateMotion');
}

export function togglePause(button) {
  paused = !paused;
  button.setAttribute('aria-pressed', String(paused));
  applyPause();
}
