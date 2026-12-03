// Where a line leaves a box, and which curve between two boxes is least hidden. Boxes are
// {l, t, r, b, cx, cy} in the drawing's pixels. No browser in here.

/** The point where the line from a's middle to b's middle leaves a's box. */
export function edgeOf(a, b) {
  const dx = b.cx - a.cx;
  const dy = b.cy - a.cy;
  const sx = dx ? ((a.r - a.l) / 2) / Math.abs(dx) : Infinity;
  const sy = dy ? ((a.b - a.t) / 2) / Math.abs(dy) : Infinity;
  const t = Math.min(sx, sy, 1);
  return { x: a.cx + dx * t, y: a.cy + dy * t };
}

/** Of four curves from p to q, the one that runs behind the fewest of the other boxes. */
export function bestCurve(p, q, others) {
  return bentCurve(p, q, others).d;
}

/** The three points of an arrowhead at the end of a curve whose control point is `c`: its tip
 *  on `q`, opening back along the way it came. */
export function arrowAt(c, q, size = 9) {
  const angle = Math.atan2(q.y - c.y, q.x - c.x);
  const back = (turn) => ({ x: q.x - size * Math.cos(angle + turn), y: q.y - size * Math.sin(angle + turn) });
  return [{ x: q.x, y: q.y }, back(0.5), back(-0.5)];
}

/** The same choice, with the curve's control point. */
export function bentCurve(p, q, others) {
  const length = Math.hypot(q.x - p.x, q.y - p.y) || 1;
  const bend = Math.min(36, length * 0.22);
  const tries = [bend, -bend, bend * 2, -bend * 2].map((b) => {
    const mx = (p.x + q.x) / 2 - ((q.y - p.y) / length) * b;
    const my = (p.y + q.y) / 2 + ((q.x - p.x) / length) * b;
    let hidden = 0;
    for (let i = 1; i < 24; i += 1) {
      const t = i / 24;
      const x = (1 - t) ** 2 * p.x + 2 * (1 - t) * t * mx + t ** 2 * q.x;
      const y = (1 - t) ** 2 * p.y + 2 * (1 - t) * t * my + t ** 2 * q.y;
      if (others.some((o) => x > o.l && x < o.r && y > o.t && y < o.b)) hidden += 1;
    }
    return { hidden, d: `M ${p.x} ${p.y} Q ${mx} ${my} ${q.x} ${q.y}`, c: { x: mx, y: my } };
  });
  return tries.reduce((best, next) => (next.hidden < best.hidden ? next : best));
}
