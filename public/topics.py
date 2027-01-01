import json

NOTES = {
    "Lexical": "The lexer splits code into tokens using regular expressions.",
    "DFA Lexer": "Regex → NFA → DFA (subset construction) → minimized DFA.",
    "LL(1)": "Top-down parsing needs no left recursion and no common prefixes.",
    "Semantic": "Checks meaning. Translation rules compute values from your program.",
    "TAC": "Intermediate code with at most one operator per line.",
    "Optimized": "Constant folding, then basic blocks and flow graph.",
    "Target": "Temporaries and variables share registers if not live together.",
    "Execution": "Each function call gets its own activation record.",
    "Overview": "Error recovery is panic mode: skip the bad line and continue.",
}

def graph(title, edges, accept=()):
    return [title, ["graph", *accept], edges]

def automata():
    nfa = {(0, "ε"): {1, 7}, (1, "ε"): {2, 4}, (2, "a"): {3}, (4, "b"): {5}, (3, "ε"): {6},
           (5, "ε"): {6}, (6, "ε"): {1, 7}, (7, "a"): {8}, (8, "b"): {9}, (9, "b"): {10}}
    def close(states):
        out, todo = set(states), list(states)
        while todo:
            for n in nfa.get((todo.pop(), "ε"), ()):
                if n not in out:
                    out.add(n)
                    todo.append(n)
        return frozenset(out)
    dfa, delta, i = [close({0})], {}, 0
    while i < len(dfa):
        for c in "ab":
            new = close(set().union(*(nfa.get((s, c), set()) for s in dfa[i])))
            if new not in dfa:
                dfa.append(new)
            delta[i, c] = dfa.index(new)
        i += 1
    group = [int(10 in s) for s in dfa]
    while True:
        sig = [(group[s], group[delta[s, "a"]], group[delta[s, "b"]]) for s in range(len(dfa))]
        ids = list(dict.fromkeys(sig))
        new = [ids.index(x) for x in sig]
        if len(set(new)) == len(set(group)):
            break
        group = new
    name = "ABCDEFGH"
    merged = {}
    for s, g in enumerate(group):
        merged.setdefault(g, []).append(name[s])
    label = {g: "".join(v) for g, v in merged.items()}
    final = sorted({label[group[s]] for s, v in enumerate(dfa) if 10 in v})
    return [
        ["NFA for (a|b)*abb (start 0, accept 10)", ["From", "Symbol", "To"],
         [[s, c, ", ".join(map(str, sorted(t)))] for (s, c), t in nfa.items()]],
        ["DFA by subset construction", ["State", "NFA states", "a", "b"],
         [[name[s], str(sorted(v)), name[delta[s, "a"]], name[delta[s, "b"]]] for s, v in enumerate(dfa)]],
        graph("Minimized DFA diagram",
              list(dict.fromkeys((label[group[s]], label[group[t]], c) for (s, c), t in delta.items())), final),
    ]

def lexer_dfa():
    edges = [("start", "identifier", "letter _"), ("identifier", "identifier", "letter digit _"),
             ("start", "number", "digit"), ("number", "number", "digit"),
             ("start", "compare", "< > ="), ("compare", "two-char", "="),
             ("start", "!", "!"), ("!", "two-char", "="),
             ("start", "/", "/"), ("/", "two-char", "/"),
             ("start", "operator", "+ - *"), ("start", "delimiter", "( ) : , ;")]
    return graph("Lexer DFA diagram", edges,
                 ["identifier", "number", "compare", "two-char", "operator", "delimiter"])

def descent():
    first, follow = sets(LL)
    words, rows = "num + num * num".split() + ["$"], []
    def walk(a, depth):
        look = words[0]
        for p, (left, right) in enumerate(LL):
            f = first_of(right, first)
            if left == a and (look in f or ("ε" in f and look in follow[a])):
                rows.append(["  " * depth + a + "()", look, rule(p, LL)])
                for x in right:
                    if x in first:
                        walk(x, depth + 1)
                    else:
                        words.pop(0)
                return
    walk("E", 0)
    return ["Recursive descent: num + num * num", ["Call", "Next token", "Rule used"], rows]

def names(q):
    op, a, b, r = q
    if op in ("label", "goto", "call"):
        return []
    return [x for x in (a, b) if isinstance(x, str) and not is_text(x)]

def target(q):
    return None if q[0] in ("label", "goto", "ifFalse") else q[3]

def successors(code, i):
    labels = {q[3]: n for n, q in enumerate(code) if q[0] == "label"}
    op, r = code[i][0], code[i][3]
    if op == "goto":
        return [labels[r]]
    if op == "return":
        return []
    nxt = [i + 1] if i + 1 < len(code) else []
    return nxt + ([labels[r]] if op == "ifFalse" else [])

def blocks(code):
    lead = {0} if code else set()
    for i, q in enumerate(code):
        if q[0] == "label":
            lead.add(i)
        if q[0] in ("goto", "ifFalse", "return") and i + 1 < len(code):
            lead.add(i + 1)
    starts = sorted(lead)
    return [(s, e) for s, e in zip(starts, starts[1:] + [len(code)])]

def triples(code):
    seen, where, rows = [target(q) for q in code], {}, []
    for q in code:
        op, a, b, r = q
        x, y = where.get(a, a), where.get(b, b)
        if op in ("label", "goto"):
            rows.append([op, r, ""])
        elif op == "ifFalse":
            rows.append([op, x, r])
        elif op == "=":
            rows.append([op, r, x])
        else:
            rows.append([op, x, "" if y is None else y])
            if r and r.startswith("_t") and seen.count(r) == 1:
                where[r] = f"({len(rows) - 1})"
            elif r:
                rows.append(["=", r, f"({len(rows) - 1})"])
    return [[i] + row for i, row in enumerate(rows)]

def dag(code):
    rows = []
    for n, (s, e) in enumerate(blocks(code)):
        nodes, current = [], {}
        def node(key):
            if key not in nodes:
                nodes.append(key)
            return nodes.index(key)
        def value(x):
            return current[x] if x in current else node(("leaf", x, ""))
        attached = {}
        for op, a, b, r in code[s:e]:
            if op in OPS:
                current[r] = node((op, value(a), value(b)))
            elif op == "=":
                current[r] = value(a)
            elif op == "call":
                current[r] = node(("call " + a, r, ""))
        for name, i in current.items():
            attached.setdefault(i, []).append(name)
        rows += [[f"B{n}", i, k[0], k[1], k[2], ", ".join(attached.get(i, []))] for i, k in enumerate(nodes)]
    return rows

def registers(params, code):
    live = [set() for _ in code]
    changed = True
    while changed:
        changed = False
        for i in reversed(range(len(code))):
            out = set().union(*(live[j] for j in successors(code, i)))
            new = set(names(code[i])) | (out - {target(code[i])})
            if new != live[i]:
                live[i], changed = new, True
    every = dict.fromkeys(list(params) + [x for q in code for x in names(q) + [target(q)] if x])
    clash = {v: set() for v in every}
    for i, q in enumerate(code):
        d = target(q)
        if d:
            for j in successors(code, i):
                for v in live[j] - {d}:
                    clash[d].add(v)
                    clash[v].add(d)
    for p in params:
        for v in params:
            if p != v:
                clash[p].add(v)
    reg = {}
    for v in sorted(every, key=lambda v: -len(clash[v])):
        used = {reg.get(n) for n in clash[v]}
        reg[v] = next((r for r in ("R1", "R2", "R3", "R4") if r not in used), "memory (spill)")
    return [[v, ", ".join(sorted(clash[v])), reg[v]] for v in every]

def program_sections(src, add):
    toks = lex(src)
    p, program = Parser(toks), []
    while not p.at("EOF"):
        program.append(p.statement())
    symbols = check(program)
    units = generate(program)
    for name, (params, code) in units.items():
        add("TAC", [f"Quadruples: {name}", ["#", "op", "arg1", "arg2", "result"],
                    [[i] + ["" if x is None else x for x in q] for i, q in enumerate(code)]])
        add("TAC", [f"Triples: {name}", ["#", "op", "arg1", "arg2"], triples(code)])
        add("TAC", [f"DAG: {name}", ["Block", "Node", "op", "left", "right", "Names"], dag(code)])
        best = optimize(code)
        add("Optimized", [f"Before and after: {name}", ["Before", "After"],
                          [["\n".join(map(show, code)), "\n".join(map(show, best))]]])
        parts = blocks(best)
        add("Optimized", [f"Basic blocks: {name}", ["Block", "Code"],
                          [[f"B{n}", "\n".join(map(show, best[s:e]))] for n, (s, e) in enumerate(parts)]])
        home = {i: f"B{n}" for n, (s, e) in enumerate(parts) for i in range(s, e)}
        edges = [(f"B{n}", home[j], "") for n, (s, e) in enumerate(parts) for j in successors(best, e - 1)]
        if edges:
            add("Optimized", graph(f"Flow graph: {name}", edges))
        add("Target", [f"Register allocation (graph colouring): {name}",
                       ["Name", "Interferes with", "Register"], registers(params, best)])
        local = [s[0] for s in symbols if s[2] == ("global" if name == "main" else name)
                 and s[1] != "function" and s[0] not in params]
        temps = sorted({target(q) for q in best if str(target(q)).startswith("_t")})
        add("Execution", [f"Activation record: {name}", ["Field", "Contents"],
                          [["Return value", "value given by send"], ["Parameters", ", ".join(params)],
                           ["Control link", "caller's record"], ["Return address", "next instruction"],
                           ["Locals", ", ".join(local)], ["Temporaries", ", ".join(temps)]]])

_prev = compile_code

def compile_code(src):
    res = json.loads(_prev(src))
    theory = res["theory"]
    def add(tab, section):
        theory.setdefault(tab, []).append(section)
    add("Lexical", ["Regular expressions", ["Token", "Regex"],
                    [["IDENTIFIER", "[A-Za-z_]\\w*"], ["NUMBER", "\\d+(\\.\\d+)?"], ["STRING", "\"[^\"]*\""],
                     ["OPERATOR", "// == != <= >= + - * / < > ="], ["DELIMITER", "( ) : , ;"]]])
    add("DFA Lexer", lexer_dfa())
    for section in automata():
        add("DFA Lexer", section)
    add("LL(1)", ["Left factoring", ["Before", "After"],
                  [["S → i E t S | i E t S e S | a", "S → i E t S S' | a\nS' → e S | ε"]]])
    add("LL(1)", descent())
    add("Semantic", ["Syntax-directed translation", ["Production", "Semantic rule"],
                     [["E → E1 + T", "E.val = E1.val + T.val"], ["E → T", "E.val = T.val"],
                      ["T → T1 * F", "T.val = T1.val * F.val"], ["T → F", "T.val = F.val"],
                      ["F → ( E )", "F.val = E.val"], ["F → num", "F.val = num.lexval"]]])
    if not res["errors"]:
        rules = {"+": "E.val = E1.val + T.val", "-": "E.val = E1.val - T.val",
                 "*": "T.val = T1.val * F.val", "/": "T.val = T1.val / F.val",
                 "//": "T.val = T1.val // F.val"}
        rows = [[line, rules.get(op, f"R.val = E1.val {op} E2.val"), f"{a!r} {op} {b!r}", v]
                for line, op, a, b, v in TRACE]
        add("Semantic", ["Annotated values from your code", ["Line", "Rule", "Calculation", "Value"],
                         rows or [["", "", "No calculations in this program", ""]]])
        program_sections(src, add)
    else:
        lines, found = src.split("\n"), []
        errors = res["errors"]
        indent = lambda s: len(s) - len(s.lstrip())
        while errors and len(found) < 5:
            found.append(errors[0])
            n = errors[0]["line"]
            if n < 1 or lines[n - 1].strip() in ("", "say(0)"):
                break
            base, i = indent(lines[n - 1]), n
            lines[n - 1] = " " * base + "say(0)"  # harmless stand-in
            while i < len(lines) and (not lines[i].strip() or indent(lines[i]) > base
                    or (indent(lines[i]) == base and lines[i].lstrip().startswith("orelse"))):
                lines[i] = ""
                i += 1
            errors = json.loads(_prev("\n".join(lines) + "\n#norun"))["errors"]
        res["errors"] = found
    res["notes"] = NOTES
    return json.dumps(res)