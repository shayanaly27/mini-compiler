export type GrammarRule = { left: string; right: string[] };
export type GrammarAnalysis = {
  rules: GrammarRule[];
  nonterminals: string[];
  first: Map<string, Set<string>>;
  follow: Map<string, Set<string>>;
};

const EPSILON = "\u03B5";

export function analyzeGrammar(source: string): GrammarAnalysis {
  const rules: GrammarRule[] = [];
  const nonterminals: string[] = [];
  const lines = source.split(/[\n;]/);

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index].trim();
    if (!line) continue;

    const match = line.match(/^([^\s|;]+)\s*->\s*(.*)$/);
    if (!match || line.split("->").length !== 2) {
      throw new Error(`Rule ${index + 1}: use the format A -> symbols | other symbols.`);
    }

    const left = match[1];
    const body = match[2].trim();
    if (left === EPSILON || left.toLowerCase() === "eps" || left === "$" || left === "→") {
      throw new Error(`Rule ${index + 1}: the left side must be a nonterminal name.`);
    }
    if (!body) throw new Error(`Rule ${index + 1}: add at least one right-side alternative.`);
    if (!nonterminals.includes(left)) nonterminals.push(left);

    for (const alternative of body.split("|")) {
      const text = alternative.trim();
      if (!text) throw new Error(`Rule ${index + 1}: alternatives cannot be empty.`);
      const symbols = text.split(/\s+/);
      const epsilon = symbols.some(symbol => symbol === EPSILON || symbol.toLowerCase() === "eps");
      if (epsilon && symbols.length !== 1) {
        throw new Error(`Rule ${index + 1}: epsilon or eps must be the whole alternative.`);
      }
      if (symbols.includes("$")) {
        throw new Error(`Rule ${index + 1}: $ is reserved for the end marker.`);
      }
      rules.push({ left, right: epsilon ? [] : symbols });
    }
  }

  if (rules.length === 0) throw new Error("Enter at least one grammar rule.");

  const first = new Map(nonterminals.map(name => [name, new Set<string>()]));
  const follow = new Map(nonterminals.map(name => [name, new Set<string>()]));
  follow.get(rules[0].left)?.add("$");

  function firstOf(sequence: string[]): Set<string> {
    const result = new Set<string>();
    if (sequence.length === 0) {
      result.add(EPSILON);
      return result;
    }

    for (const symbol of sequence) {
      const symbolFirst = first.get(symbol);
      if (!symbolFirst) {
        result.add(symbol);
        return result;
      }
      for (const item of symbolFirst) {
        if (item !== EPSILON) result.add(item);
      }
      if (!symbolFirst.has(EPSILON)) return result;
    }

    result.add(EPSILON);
    return result;
  }

  let changed = true;
  while (changed) {
    changed = false;
    for (const rule of rules) {
      const target = first.get(rule.left)!;
      for (const symbol of firstOf(rule.right)) {
        if (!target.has(symbol)) {
          target.add(symbol);
          changed = true;
        }
      }
    }
  }

  changed = true;
  while (changed) {
    changed = false;
    for (const rule of rules) {
      for (let position = 0; position < rule.right.length; position += 1) {
        const symbol = rule.right[position];
        const target = follow.get(symbol);
        if (!target) continue;

        const suffixFirst = firstOf(rule.right.slice(position + 1));
        for (const item of suffixFirst) {
          if (item !== EPSILON && !target.has(item)) {
            target.add(item);
            changed = true;
          }
        }
        if (suffixFirst.has(EPSILON)) {
          for (const item of follow.get(rule.left)!) {
            if (!target.has(item)) {
              target.add(item);
              changed = true;
            }
          }
        }
      }
    }
  }

  return { rules, nonterminals, first, follow };
}

export function formatSet(values: Set<string>): string {
  const ordered = [...values].sort((a, b) => a.localeCompare(b));
  return `{${ordered.join(", ")}}`;
}
