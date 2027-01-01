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

export type ParserTab = "LL(1)" | "LR(0) Items" | "SLR(1)" | "CLR(1)" | "LALR(1)" | "Op-Precedence";
export type ParserReport = {
  classification: string;
  conflicts: string[];
  head: string[];
  rows: (string | number)[][];
  itemRows?: (string | number)[][];
};

type LRItem = { rule: number; dot: number; lookahead?: string };
type Automaton = { states: LRItem[][]; transitions: Map<number, Map<string, number>> };

function augmentedName(grammar: GrammarAnalysis): string {
  let name = `${grammar.rules[0].left}'`;
  while (grammar.nonterminals.includes(name)) name += "'";
  return name;
}

function grammarSymbols(grammar: GrammarAnalysis) {
  const terminals: string[] = [];
  for (const rule of grammar.rules) {
    for (const symbol of rule.right) {
      if (!grammar.nonterminals.includes(symbol) && symbol !== EPSILON && !terminals.includes(symbol)) {
        terminals.push(symbol);
      }
    }
  }
  return { terminals, nonterminals: grammar.nonterminals };
}

function productionText(rule: GrammarRule): string {
  return `${rule.left} -> ${rule.right.length ? rule.right.join(" ") : EPSILON}`;
}

function firstOf(sequence: string[], first: Map<string, Set<string>>): Set<string> {
  const result = new Set<string>();
  if (sequence.length === 0) return new Set([EPSILON]);
  for (const symbol of sequence) {
    const symbolFirst = first.get(symbol);
    if (!symbolFirst) {
      result.add(symbol);
      return result;
    }
    for (const value of symbolFirst) if (value !== EPSILON) result.add(value);
    if (!symbolFirst.has(EPSILON)) return result;
  }
  result.add(EPSILON);
  return result;
}

function ll1Report(grammar: GrammarAnalysis): ParserReport {
  const { terminals, nonterminals } = grammarSymbols(grammar);
  const columns = [...terminals, "$"].filter((value, index, all) => all.indexOf(value) === index);
  const cells = new Map(nonterminals.map(name => [name, new Map<string, Set<number>>()]));
  const add = (name: string, terminal: string, production: number) => {
    const row = cells.get(name)!;
    if (!row.has(terminal)) row.set(terminal, new Set());
    row.get(terminal)!.add(production);
  };

  grammar.rules.forEach((rule, index) => {
    const first = firstOf(rule.right, grammar.first);
    for (const terminal of first) if (terminal !== EPSILON) add(rule.left, terminal, index);
    if (first.has(EPSILON)) {
      for (const terminal of grammar.follow.get(rule.left) ?? []) add(rule.left, terminal, index);
    }
  });

  const conflicts: string[] = [];
  const rows = nonterminals.map(name => [name, ...columns.map(terminal => {
    const choices = [...(cells.get(name)?.get(terminal) ?? [])];
    if (choices.length > 1) {
      conflicts.push(`${name}, on '${terminal}': ${choices.map(index => `r${index + 1}`).join(" vs ")}`);
    }
    return choices.map(index => productionText(grammar.rules[index])).join(" / ");
  })]);

  return {
    classification: conflicts.length ? "Not LL(1)" : "No conflicts: the grammar is LL(1).",
    conflicts,
    head: ["Nonterminal", ...columns],
    rows,
  };
}

function itemKey(item: LRItem, withLookahead: boolean): string {
  return `${item.rule},${item.dot}${withLookahead ? `,${item.lookahead}` : ""}`;
}

function stateKey(state: LRItem[], withLookahead: boolean): string {
  return state.map(item => itemKey(item, withLookahead)).sort().join(";");
}

function buildAutomaton(grammar: GrammarAnalysis, withLookahead: boolean): Automaton {
  const augmented = augmentedName(grammar);
  const rules = [{ left: augmented, right: [grammar.rules[0].left] }, ...grammar.rules];
  const byLeft = new Map<string, number[]>();
  rules.forEach((rule, index) => {
    if (!byLeft.has(rule.left)) byLeft.set(rule.left, []);
    byLeft.get(rule.left)!.push(index);
  });

  function closure(seed: LRItem[]): LRItem[] {
    const found = new Map(seed.map(item => [itemKey(item, withLookahead), item]));
    const queue = [...found.values()];
    for (let cursor = 0; cursor < queue.length; cursor += 1) {
      const item = queue[cursor];
      const next = rules[item.rule].right[item.dot];
      if (!next || !byLeft.has(next)) continue;
      const suffix = rules[item.rule].right.slice(item.dot + 1);
      const lookaheads = withLookahead
        ? [...firstOf([...suffix, item.lookahead!], grammar.first)].filter(value => value !== EPSILON)
        : [undefined];
      for (const ruleIndex of byLeft.get(next)!) {
        for (const lookahead of lookaheads) {
          const child = { rule: ruleIndex, dot: 0, lookahead };
          const key = itemKey(child, withLookahead);
          if (!found.has(key)) {
            found.set(key, child);
            queue.push(child);
          }
        }
      }
    }
    return [...found.values()];
  }

  const states = [closure([{ rule: 0, dot: 0, lookahead: withLookahead ? "$" : undefined }])];
  const transitions = new Map<number, Map<string, number>>();
  const symbols = [...grammar.nonterminals, ...grammarSymbols(grammar).terminals];
  for (let stateIndex = 0; stateIndex < states.length; stateIndex += 1) {
    for (const symbol of symbols) {
      const moved = states[stateIndex]
        .filter(item => rules[item.rule].right[item.dot] === symbol)
        .map(item => ({ ...item, dot: item.dot + 1 }));
      if (!moved.length) continue;
      const next = closure(moved);
      const key = stateKey(next, withLookahead);
      let destination = states.findIndex(state => stateKey(state, withLookahead) === key);
      if (destination < 0) {
        destination = states.length;
        states.push(next);
      }
      if (!transitions.has(stateIndex)) transitions.set(stateIndex, new Map());
      transitions.get(stateIndex)!.set(symbol, destination);
    }
  }
  return { states, transitions };
}

function mergeLalr(automaton: Automaton): Automaton {
  const groups = new Map<string, number[]>();
  automaton.states.forEach((state, index) => {
    const core = [...new Set(state.map(item => `${item.rule},${item.dot}`))].sort().join(";");
    if (!groups.has(core)) groups.set(core, []);
    groups.get(core)!.push(index);
  });

  const oldToNew = new Array<number>(automaton.states.length);
  const states: LRItem[][] = [];
  for (const indexes of groups.values()) {
    const merged = new Map<string, Set<string>>();
    const ruleAndDot = new Map<string, { rule: number; dot: number }>();
    for (const index of indexes) {
      oldToNew[index] = states.length;
      for (const item of automaton.states[index]) {
        const key = `${item.rule},${item.dot}`;
        ruleAndDot.set(key, { rule: item.rule, dot: item.dot });
        if (!merged.has(key)) merged.set(key, new Set());
        merged.get(key)!.add(item.lookahead ?? "$");
      }
    }
    states.push([...merged].flatMap(([key, lookaheads]) =>
      [...lookaheads].map(lookahead => ({ ...ruleAndDot.get(key)!, lookahead }))));
  }

  const transitions = new Map<number, Map<string, number>>();
  for (const [from, moves] of automaton.transitions) {
    const mergedFrom = oldToNew[from];
    if (!transitions.has(mergedFrom)) transitions.set(mergedFrom, new Map());
    for (const [symbol, to] of moves) transitions.get(mergedFrom)!.set(symbol, oldToNew[to]);
  }
  return { states, transitions };
}

function lrReport(grammar: GrammarAnalysis, kind: "LR(0) Items" | "SLR(1)" | "CLR(1)" | "LALR(1)"): ParserReport {
  const useLookahead = kind === "CLR(1)" || kind === "LALR(1)";
  let automaton = buildAutomaton(grammar, useLookahead);
  if (kind === "LALR(1)") automaton = mergeLalr(automaton);

  const augmented = augmentedName(grammar);
  const rules = [{ left: augmented, right: [grammar.rules[0].left] }, ...grammar.rules];
  const { terminals, nonterminals } = grammarSymbols(grammar);
  const terminalColumns = [...terminals, "$"].filter((value, index, all) => all.indexOf(value) === index);
  const actionColumns = [...terminalColumns, ...nonterminals];
  const cells = automaton.states.map(() => new Map<string, Set<string>>());
  const add = (state: number, symbol: string, action: string) => {
    if (!cells[state].has(symbol)) cells[state].set(symbol, new Set());
    cells[state].get(symbol)!.add(action);
  };

  for (const [from, moves] of automaton.transitions) {
    for (const [symbol, to] of moves) {
      if (terminalColumns.includes(symbol)) add(from, symbol, `s${to}`);
      else if (nonterminals.includes(symbol)) add(from, symbol, String(to));
    }
  }
  automaton.states.forEach((state, stateIndex) => {
    for (const item of state) {
      if (item.dot !== rules[item.rule].right.length) continue;
      if (item.rule === 0) {
        add(stateIndex, "$", "acc");
        continue;
      }
      let lookaheads: Set<string>;
      if (kind === "LR(0) Items") lookaheads = new Set(terminalColumns);
      else if (kind === "SLR(1)") lookaheads = grammar.follow.get(rules[item.rule].left) ?? new Set();
      else lookaheads = new Set([item.lookahead ?? "$"]);
      for (const lookahead of lookaheads) add(stateIndex, lookahead, `r${item.rule}`);
    }
  });

  const conflicts: string[] = [];
  const rows = cells.map((row, state) => [state, ...actionColumns.map(symbol => {
    const choices = [...(row.get(symbol) ?? [])].sort();
    if (choices.length > 1) conflicts.push(`State ${state}, on '${symbol}': ${choices.join(" vs ")}`);
    return choices.join(" / ");
  })]);
  const itemRows = automaton.states.map((state, index) => [
    `I${index}`,
    state.map(item => {
      const rule = rules[item.rule];
      const right = [...rule.right];
      right.splice(item.dot, 0, "•");
      return `${rule.left} -> ${right.join(" ")}${useLookahead ? `, ${item.lookahead}` : ""}`;
    }).sort().join("\n"),
  ]);
  const label = kind === "LR(0) Items" ? "LR(0)" : kind;
  return {
    classification: conflicts.length ? `Not ${label}` : `No conflicts: the grammar is ${label}.`,
    conflicts,
    head: ["State", ...actionColumns],
    rows,
    itemRows,
  };
}

function operatorPrecedenceReport(grammar: GrammarAnalysis): ParserReport {
  const { terminals, nonterminals } = grammarSymbols(grammar);
  const columns = [...terminals, "$"].filter((value, index, all) => all.indexOf(value) === index);
  const lead = new Map(nonterminals.map(name => [name, new Set<string>()]));
  const trail = new Map(nonterminals.map(name => [name, new Set<string>()]));
  const problems: string[] = [];

  if (grammar.rules.some(rule => rule.right.length === 0)) problems.push("epsilon productions are not allowed");
  for (const rule of grammar.rules) {
    for (let i = 0; i < rule.right.length - 1; i += 1) {
      if (nonterminals.includes(rule.right[i]) && nonterminals.includes(rule.right[i + 1])) {
        problems.push(`adjacent nonterminals in ${productionText(rule)}`);
      }
    }
  }

  let changed = true;
  while (changed) {
    changed = false;
    for (const rule of grammar.rules) {
      const first = rule.right[0];
      if (first) {
        const values = lead.get(first);
        const additions = values ? [...values] : [first];
        if (nonterminals.includes(first) && rule.right[1] && !nonterminals.includes(rule.right[1])) additions.push(rule.right[1]);
        for (const value of additions) if (!lead.get(rule.left)!.has(value)) {
          lead.get(rule.left)!.add(value);
          changed = true;
        }
      }
      const last = rule.right[rule.right.length - 1];
      if (last) {
        const values = trail.get(last);
        const additions = values ? [...values] : [last];
        if (nonterminals.includes(last) && rule.right.at(-2) && !nonterminals.includes(rule.right.at(-2)!)) additions.push(rule.right.at(-2)!);
        for (const value of additions) if (!trail.get(rule.left)!.has(value)) {
          trail.get(rule.left)!.add(value);
          changed = true;
        }
      }
    }
  }

  const relations = new Map<string, Set<string>>();
  const put = (left: string, relation: string, right: string) => {
    const key = `${left}\u0000${right}`;
    if (!relations.has(key)) relations.set(key, new Set());
    relations.get(key)!.add(relation);
  };
  for (const rule of grammar.rules) {
    const rhs = rule.right;
    for (let i = 0; i < rhs.length - 1; i += 1) {
      const left = rhs[i], right = rhs[i + 1];
      const leftNt = nonterminals.includes(left), rightNt = nonterminals.includes(right);
      if (!leftNt && !rightNt) put(left, "=", right);
      if (!leftNt && rightNt) for (const value of lead.get(right) ?? []) put(left, "<", value);
      if (leftNt && !rightNt) for (const value of trail.get(left) ?? []) put(value, ">", right);
      if (!leftNt && rightNt && rhs[i + 2] && !nonterminals.includes(rhs[i + 2])) put(left, "=", rhs[i + 2]);
    }
  }
  const start = grammar.rules[0].left;
  for (const value of lead.get(start) ?? []) put("$", "<", value);
  for (const value of trail.get(start) ?? []) put(value, ">", "$");

  const conflicts: string[] = [...problems];
  const rows = columns.map(left => [left, ...columns.map(right => {
    const choices = [...(relations.get(`${left}\u0000${right}`) ?? [])].sort();
    if (choices.length > 1) conflicts.push(`Conflict at (${left}, ${right}): ${choices.join(" / ")}`);
    return choices.join("");
  })]);
  return {
    classification: conflicts.length
      ? "Not an operator-precedence grammar"
      : "No conflicts: the grammar is operator-precedence.",
    conflicts,
    head: ["", ...columns],
    rows,
  };
}

export function analyzeParser(grammar: GrammarAnalysis, tab: ParserTab): ParserReport {
  if (tab === "LL(1)") return ll1Report(grammar);
  if (tab === "Op-Precedence") return operatorPrecedenceReport(grammar);
  return lrReport(grammar, tab);
}
