import json

G = [("S", ("E",)), ("E", ("E", "+", "T")), ("E", ("T",)), ("T", ("T", "*", "F")),
     ("T", ("F",)), ("F", ("(", "E", ")")), ("F", ("num",))]
LL = [("E", ("T", "E'")), ("E'", ("+", "T", "E'")), ("E'", ()), ("T", ("F", "T'")),
      ("T'", ("*", "F", "T'")), ("T'", ()), ("F", ("(", "E", ")")), ("F", ("num",))]
NT = {"S", "E", "T", "F"}
TERMS = ["num", "+", "*", "(", ")", "$"]

def rule(p, g=G):
    return f"{g[p][0]} → {' '.join(g[p][1]) or 'ε'}"

def first_of(seq, first):
    out = set()
    for x in seq:
        f = first.get(x, {x})
        out |= f - {"ε"}
        if "ε" not in f:
            return out
    return out | {"ε"}

def sets(g):
    first = {a: set() for a, _ in g}
    follow = {a: set() for a, _ in g}
    follow[g[0][0]].add("$")
    for _ in range(10):
        for a, r in g:
            first[a] |= first_of(r, first)
            for i, x in enumerate(r):
                if x in first:
                    rest = first_of(r[i + 1:], first)
                    follow[x] |= rest - {"ε"}
                    if "ε" in rest:
                        follow[x] |= follow[a]
    return first, follow

def closure(items, lr1):
    out, todo = set(items), list(items)
    while todo:
        p, d, la = todo.pop()
        r = G[p][1]
        if d < len(r) and r[d] in NT:
            las = first_of(r[d + 1:] + (la,), {}) if lr1 else [None]
            for j, (a, _) in enumerate(G):
                for b in las:
                    if a == r[d] and (j, 0, b) not in out:
                        out.add((j, 0, b))
                        todo.append((j, 0, b))
    return frozenset(out)

def build(lr1):
    states, trans, i = [closure({(0, 0, "$" if lr1 else None)}, lr1)], {}, 0
    while i < len(states):
        for x in ["E", "T", "F"] + TERMS[:-1]:
            moved = {(p, d + 1, la) for p, d, la in states[i] if d < len(G[p][1]) and G[p][1][d] == x}
            if moved:
                new = closure(moved, lr1)
                if new not in states:
                    states.append(new)
                trans[i, x] = states.index(new)
        i += 1
    return states, trans

def items(states):
    rows = []
    for i, state in enumerate(states):
        found = {}
        for p, d, la in state:
            found.setdefault((p, d), []).append(la)
        lines = []
        for (p, d), las in sorted(found.items()):
            a, r = G[p]
            text = f"{a} → {' '.join(r[:d] + ('•',) + r[d:])}"
            if las[0]:
                text += " , " + "/".join(sorted(las))
            lines.append(text)
        rows.append([f"I{i}", "\n".join(lines)])
    return ["Item sets", ["State", "Items"], rows]

def table(states, trans, reduce_on):
    cells = [{} for _ in states]
    def put(i, x, value):
        cells[i].setdefault(x, set()).add(value)
    for (i, x), j in trans.items():
        put(i, x, str(j) if x in NT else f"s{j}")
    for i, state in enumerate(states):
        for p, d, la in state:
            if d == len(G[p][1]):
                for a in (["$"] if p == 0 else reduce_on(p, la)):
                    put(i, a, "acc" if p == 0 else f"r{p}")
    head = TERMS + ["E", "T", "F"]
    return cells, ["ACTION / GOTO", ["State"] + head,
                   [[i] + ["/".join(sorted(c.get(x, []))) for x in head] for i, c in enumerate(cells)]]

def trace(cells, text):
    stack, symbols, words, rows = [0], [], text.split() + ["$"], []
    while True:
        action = next(iter(cells[stack[-1]].get(words[0], ["error"])))
        rows.append([" ".join(map(str, stack)), " ".join(symbols), " ".join(words), action])
        if action[0] == "s":
            stack.append(int(action[1:]))
            symbols.append(words.pop(0))
        elif action[0] == "r":
            a, r = G[int(action[1:])]
            del stack[-len(r):], symbols[-len(r):]
            stack.append(int(next(iter(cells[stack[-1]][a]))))
            symbols.append(a)
        else:
            return ["Shift-reduce steps for " + text, ["Stack", "Symbols", "Input", "Action"], rows]

def merge(states, trans):
    cores = [frozenset((p, d) for p, d, _ in s) for s in states]
    unique = list(dict.fromkeys(cores))
    new = [frozenset().union(*(s for s, c in zip(states, cores) if c == u)) for u in unique]
    return new, {(unique.index(cores[i]), x): unique.index(cores[j]) for (i, x), j in trans.items()}

def precedence():
    lead, trail = ({a: set() for a in NT} for _ in range(2))
    for _ in range(6):
        for a, r in G:
            for found, s in ((lead, r), (trail, r[::-1])):
                if s[0] in NT:
                    found[a] |= found[s[0]]
                    if len(s) > 1:
                        found[a].add(s[1])
                else:
                    found[a].add(s[0])
    rel = {("$", b): "<" for b in lead["E"]}
    rel.update({(b, "$"): ">" for b in trail["E"]})
    for _, r in G:
        for i in range(len(r) - 1):
            x, y = r[i], r[i + 1]
            if x not in NT and y in NT:
                rel.update({(x, b): "<" for b in lead[y]})
                if i + 2 < len(r):
                    rel[x, r[i + 2]] = "≐"
            if x in NT and y not in NT:
                rel.update({(b, y): ">" for b in trail[x]})
    return ["Precedence table (row, column)", [""] + TERMS, [[a] + [rel.get((a, b), "") for b in TERMS] for a in TERMS]]

def theory():
    grammar = ["Grammar", ["No.", "Rule"], [[i, rule(i)] for i in range(1, len(G))]]
    def ff(g, title):
        first, follow = sets(g)
        return [title, ["Symbol", "FIRST", "FOLLOW"],
                [[a, ", ".join(sorted(first[a])), ", ".join(sorted(follow[a]))] for a in first if a != "S"]]
    first, follow = sets(LL)
    ll = {}
    for p, (a, r) in enumerate(LL):
        f = first_of(r, first)
        for t in (f - {"ε"}) | (follow[a] if "ε" in f else set()):
            ll[a, t] = rule(p, LL)
    lr0, lr1 = build(False), build(True)
    slr_follow = sets(G)[1]
    slr_cells, slr = table(*lr0, lambda p, la: slr_follow[G[p][0]])
    lalr = merge(*lr1)
    dfa = [["0 start", 1, 2, 3, 3, 4, 5, 7, 8, "no"], ["1 identifier", 1, 1] + [""] * 6 + ["yes"],
           ["2 number", "", 2] + [""] * 6 + ["yes"], ["3 < > =", "", "", "", 6] + [""] * 4 + ["yes"],
           ["4 !", "", "", "", 6] + [""] * 4 + ["no"], ["5 /", "", "", "", "", "", 6, "", "", "no"],
           ["6 two-char operator"] + [""] * 8 + ["yes"], ["7 operator"] + [""] * 8 + ["yes"],
           ["8 delimiter"] + [""] * 8 + ["yes"]]
    return {
        "DFA Lexer": [["Transition table (strings and comments not shown)",
                       ["State", "letter _", "digit", "< >", "=", "!", "/", "+ - *", "( ) : , ;", "Accepts"], dfa]],
        "FIRST/FOLLOW": [grammar, ff(G, "Original grammar")],
        "LL(1)": [["Left recursion removed", ["Rule"], [[rule(p, LL)] for p in range(len(LL))]],
                  ff(LL, "FIRST and FOLLOW"),
                  ["Parsing table", [""] + TERMS, [[a] + [ll.get((a, t), "") for t in TERMS] for a in first]]],
        "LR(0) Items": [grammar, items(lr0[0])],
        "SLR(1)": [grammar, slr, trace(slr_cells, "num + num * num")],
        "CLR(1)": [grammar, items(lr1[0]), table(*lr1, lambda p, la: [la])[1]],
        "LALR(1)": [grammar, items(lalr[0]), table(*lalr, lambda p, la: [la])[1]],
        "Op-Precedence": [grammar, precedence()],
    }

_base = compile_code
THEORY = theory()

def compile_code(src):
    res = json.loads(_base(src))
    res["theory"] = THEORY
    return json.dumps(res)