export const TABS = ["Overview", "Lexical", "Syntax / AST", "Semantic", "TAC", "Optimized", "Target", "Execution",
  "DFA Lexer", "FIRST/FOLLOW", "LL(1)", "LR(0) Items", "SLR(1)", "CLR(1)", "LALR(1)", "Op-Precedence"];

export const GROUPS: Record<string, string[]> = {
  Overview: ["Overview"],
  Lexical: ["Lexical", "DFA Lexer"],
  Parsing: ["Syntax / AST", ...TABS.slice(9)],
  Semantic: ["Semantic"],
  Intermediate: ["TAC", "Optimized"],
  "Code Gen": ["Target", "Execution"],
};

export const EXAMPLES: Record<string, string> = {
  "Sum Loop": "make add(a, b):\n    send a + b\n\ntotal = 0\nwalk i through numbers(1, 6):\n    total = add(total, i)\nsay(total)",
  "If Else": "x = 2 + 3 * 4\ncheck x > 10:\n    say(x)\norelse:\n    say(0)",
  "While": "i = 1\nuntil_false i <= 12:\n    say(i)\n    i = i + 1",
  "Error": "x = 5\nsay(y)",
};

export const EXPECTED: Record<string, string> = {
  "Sum Loop": "15",
  "If Else": "14",
  "While": "1\n2\n3\n4\n5\n6\n7\n8\n9\n10\n11\n12",
  "Error": "",
};

export type Result = {
  tokens: (string | number)[][];
  symbols: (string | number)[][];
  ast: string;
  tac: string;
  optimized: string;
  c: string;
  output: string;
  errors: { line: number; msg: string }[];
};