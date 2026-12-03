// "Where money is decided" (ATLAS-8): the curated list of decision-path rules in
// curated/atlas.yaml, held to the model's logic trees. A rule names one line of one part's tree
// by how the line begins, and the lines under it come with it. No browser in here.
//
// A part's tree is judged by its branches: each line directly under a heading, and each heading
// with nothing under it. For a part with rules every branch is in exactly one place: a rule, or
// `aside` with the reason it is not one (a rule or an aside may take a whole heading). Every
// other part of the model says in `none` why it holds no rule.
//
// So a line new in any tree, or a new part, stops the build until someone says what it is: an
// aside says how many lines stand `under` its line and a part in `none` how many `lines` its
// tree has, so that nothing is set aside unread. Only a line new under a rule passes: it comes
// with the rule into the Story. A line reworded in place is not noticed.

const isText = (value) => typeof value === 'string' && value.trim() !== '';
const first = (words) => words.split('\n')[0];

const partsOf = (model) => new Map(model.modules.flatMap((m) => m.submodules).map((p) => [p.id, p]));

const countLines = (nodes) => nodes.reduce((n, node) => n + 1 + countLines(node.children), 0);
/** How many lines stand under a line, at any depth, and how many a part's tree has. */
export const linesUnder = (node) => countLines(node.children);
export const linesOf = (part) => countLines(part.logic);

/** The headings of a part's tree and the lines directly under them: what a rule may name. */
export const namable = (part) => part.logic.flatMap((root) => [root, ...root.children]);

/** The lines of a part that `line` begins. */
export const linesNamed = (part, line) => namable(part).filter((node) => node.text.startsWith(line));

/** A part's tree, branch by branch, each with the heading above it. */
export const branchesOf = (part) => part.logic.flatMap((root) => (root.children.length
  ? root.children.map((node) => ({ node, root }))
  : [{ node: root, root: null }]));

/** Why the curated list cannot stand against this model; empty when it can. */
export function checkMoney(model, money) {
  const problems = [];
  if (!money || !Array.isArray(money.groups) || !Array.isArray(money.rules)) {
    return ['money needs a list of groups and a list of rules'];
  }
  const parts = partsOf(model);
  const groups = new Set();
  for (const group of money.groups) {
    if (!isText(group?.id) || !isText(group?.label)) problems.push('each money group needs an id and a label');
    else if (groups.has(group.id)) problems.push(`money group ${group.id} is listed twice`);
    else groups.add(group.id);
  }
  const taken = new Map(); // node -> how it was named
  const name = (entry, kind) => {
    const label = `money ${kind} ${entry?.part} "${entry?.line}"`;
    const part = parts.get(entry?.part);
    if (!part) {
      problems.push(`${label}: ${entry?.part} is not a part of the model`);
      return;
    }
    if (!isText(entry.line)) {
      problems.push(`${label}: line must be how a line of the tree begins`);
      return;
    }
    const found = linesNamed(part, entry.line);
    if (found.length !== 1) {
      problems.push(`${label}: ${found.length ? `${found.length} lines begin so` : 'no heading or line under one begins so'}`);
      return;
    }
    if (taken.has(found[0])) problems.push(`${label}: that line is already listed`);
    else taken.set(found[0], kind);
    const under = linesUnder(found[0]);
    if (kind === 'aside' && (entry.under ?? 0) !== under) {
      problems.push(`${label}: ${under} lines stand under it and "under" says ${entry.under ?? 'nothing'}: `
        + 'read them for a rule, then say so');
    }
  };
  for (const rule of money.rules) {
    if (!groups.has(rule?.group)) problems.push(`money rule ${rule?.part} "${rule?.line}": no group ${rule?.group}`);
    name(rule, 'rule');
  }
  for (const group of groups) {
    if (!money.rules.some((rule) => rule?.group === group)) problems.push(`money group ${group} has no rule`);
  }
  for (const entry of money.aside ?? []) {
    if (!isText(entry?.why)) problems.push(`money aside ${entry?.part} "${entry?.line}": say why it is not a rule`);
    name(entry, 'aside');
  }
  const ruled = new Set(money.rules.map((rule) => rule?.part));
  for (const entry of money.aside ?? []) {
    if (!ruled.has(entry?.part)) problems.push(`money aside ${entry?.part}: a part with no rule says why in "none"`);
  }
  const none = money.none ?? {};
  for (const [id, entry] of Object.entries(none)) {
    if (!parts.has(id)) problems.push(`money none names ${id}, which is not a part of the model`);
    else if (!isText(entry?.why)) problems.push(`money none ${id}: say why it holds no rule`);
    else if (ruled.has(id)) problems.push(`money none ${id}: it has rules`);
    else if (entry.lines !== linesOf(parts.get(id))) {
      problems.push(`money none ${id}: its tree has ${linesOf(parts.get(id))} lines and "lines" says ${entry.lines ?? 'nothing'}: `
        + 'read them for a rule, then say so');
    }
  }
  for (const [id, part] of parts) {
    if (!ruled.has(id)) {
      if (!(id in none)) problems.push(`money: ${id} has no rule and "none" does not say why`);
      continue;
    }
    for (const root of part.logic) {
      if (taken.has(root) && root.children.some((child) => taken.has(child))) {
        problems.push(`money ${id}: "${first(root.text)}" is listed whole and again line by line`);
      }
    }
    for (const { node, root } of branchesOf(part)) {
      if (!taken.has(node) && !(root && taken.has(root))) {
        problems.push(`money ${id}: "${first(node.text)}" is in no rule and not aside`);
      }
    }
  }
  return problems;
}

/** The rules in the Story's order: the groups as listed, each group's rules as listed. */
export function moneyRules(model, money) {
  const parts = partsOf(model);
  return money.groups.flatMap((group) => money.rules.filter((rule) => rule.group === group.id)
    .map((rule) => ({ group, part: parts.get(rule.part), node: linesNamed(parts.get(rule.part), rule.line)[0] })));
}

/** Each part that holds a rule, in the model's order, with how many. */
export function moneyParts(model, money) {
  const count = new Map();
  for (const rule of money.rules) count.set(rule.part, (count.get(rule.part) ?? 0) + 1);
  return [...partsOf(model).keys()].filter((id) => count.has(id)).map((id) => ({ id, rules: count.get(id) }));
}
