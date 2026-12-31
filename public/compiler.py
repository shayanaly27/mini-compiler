import json, re

KEYWORDS = {"def", "return", "if", "else", "while", "for", "in", "print", "range"}
RX = re.compile(r"""(?P<STRING>"[^"\n\\]*"|'[^'\n\\]*')|(?P<NUMBER>\d+)|(?P<IDENTIFIER>[A-Za-z_]\w*)"""
                r"|(?P<OPERATOR>//|==|!=|<=|>=|[+\-*<>=])|(?P<DELIMITER>[():,;])|(?P<SKIP>[ \t]+|#.*)|(?P<ERROR>.)")

class CErr(Exception):
    def __init__(self, line, msg):
        self.line, self.msg = line, msg

def lex(src):
    toks, levels, n = [], [0], 0
    def add(kind, value=None, col=1):
        toks.append((kind, value or kind, n, col))
    for n, line in enumerate(src.expandtabs(4).split("\n"), 1):
        if not line.strip() or line.strip().startswith("#"):
            continue
        width = len(line) - len(line.lstrip())
        if width > levels[-1]:
            levels.append(width)
            add("INDENT")
        while width < levels[-1]:
            levels.pop()
            add("DEDENT")
        if width != levels[-1]:
            raise CErr(n, "Wrong indentation")
        for m in RX.finditer(line):
            kind, value = m.lastgroup, m.group()
            if kind == "ERROR":
                raise CErr(n, f"Unknown character '{value}'")
            if kind != "SKIP":
                add("KEYWORD" if value in KEYWORDS else kind, value, m.start() + 1)
        add("NEWLINE")
    while len(levels) > 1:
        levels.pop()
        add("DEDENT")
    add("EOF")
    return toks

# Recursive descent parser. Node = (kind, line, ...)
class Parser:
    def __init__(self, toks):
        self.toks, self.i = toks, 0
    def at(self, value):
        return self.toks[self.i][1] == value
    def take(self):
        self.i += 1
        return self.toks[self.i - 1]
    def eat(self, value):
        if not self.at(value):
            t = self.toks[self.i]
            raise CErr(t[2], f"Expected '{value}' but found '{t[1]}'")
        return self.take()
    def name(self):
        t = self.take()
        if t[0] != "IDENTIFIER":
            raise CErr(t[2], f"Expected a name but found '{t[1]}'")
        return t[1]
    def items(self, fn):
        out = []
        while not self.at(")"):
            out.append(fn())
            if not self.at(")"):
                self.eat(",")
        self.eat(")")
        return out
    def block(self):
        for v in (":", "NEWLINE", "INDENT"):
            self.eat(v)
        body = []
        while not self.at("DEDENT"):
            body.append(self.statement())
        self.take()
        return body
    def statement(self):
        t = self.toks[self.i]
        v, line = t[1], t[2]
        if v == "def":
            self.take()
            name = self.name()
            self.eat("(")
            params = self.items(self.name)
            return ("def", line, name, params, self.block())
        if v in ("if", "while"):
            self.take()
            cond, body, other = self.expr(), self.block(), []
            if v == "if" and self.at("else"):
                self.take()
                other = self.block()
            return (v, line, cond, body, other)
        if v == "for":
            self.take()
            var = self.name()
            for word in ("in", "range", "("):
                self.eat(word)
            args = self.items(self.expr)
            if len(args) == 1:
                args = [("num", line, 0)] + args
            if len(args) != 2:
                raise CErr(line, "Use range(end) or range(start, end)")
            return ("for", line, var, args[0], args[1], self.block())
        if v == "print":
            self.take()
            self.eat("(")
            if self.toks[self.i][0] == "STRING":
                text = json.dumps(self.take()[1][1:-1], ensure_ascii=False)
                node = ("print", line, ("str", line, text))
            else:
                node = ("print", line, self.expr())
            self.eat(")")
        elif v == "return":
            self.take()
            node = ("return", line, self.expr())
        else:
            name = self.name()
            if self.at("("):
                self.i -= 1
                node = ("expr", line, self.expr())
            else:
                self.eat("=")
                node = ("assign", line, name, self.expr())
        if self.at(";"):
            self.take()
        self.eat("NEWLINE")
        return node
    def binary(self, ops, lower):
        node = lower()
        while self.toks[self.i][1] in ops:
            t = self.take()
            node = ("bin", t[2], t[1], node, lower())
        return node
    def expr(self):
        return self.binary(("==", "!=", "<", ">", "<=", ">="), self.add)
    def add(self):
        return self.binary(("+", "-"), self.mul)
    def mul(self):
        return self.binary(("*", "//"), self.unary)
    def unary(self):
        t = self.take()
        if t[1] == "-":
            return ("bin", t[2], "-", ("num", t[2], 0), self.unary())
        if t[0] == "NUMBER":
            return ("num", t[2], int(t[1]))
        if t[1] == "(":
            node = self.expr()
            self.eat(")")
            return node
        if t[0] != "IDENTIFIER":
            raise CErr(t[2], f"Unexpected '{t[1]}'")
        if self.at("("):
            self.take()
            return ("call", t[2], t[1], self.items(self.expr))
        return ("var", t[2], t[1])

def tree(x, d=0):
    if isinstance(x, list):
        return "".join(tree(i, d) for i in x)
    if isinstance(x, tuple):
        head = " ".join(str(a) for a in x[2:] if not isinstance(a, (list, tuple)))
        return "  " * d + f"{x[0]} {head}\n" + "".join(tree(a, d + 1) for a in x[2:] if isinstance(a, (list, tuple)))
    return "  " * d + str(x) + "\n"

def check(program):
    funcs, symbols = {}, []
    def declare(name, scope, line, seen):
        if name not in seen:
            seen.add(name)
            symbols.append([name, "int", scope, line])
    def expr(e, seen):
        kind, line = e[0], e[1]
        if kind == "var" and e[2] not in seen:
            raise CErr(line, f"Variable '{e[2]}' used before it is given a value")
        if kind == "bin":
            expr(e[3], seen)
            expr(e[4], seen)
        if kind == "call":
            if e[2] not in funcs:
                raise CErr(line, f"Function '{e[2]}' is not defined")
            if funcs[e[2]] != len(e[3]):
                raise CErr(line, f"'{e[2]}' needs {funcs[e[2]]} argument(s)")
            for a in e[3]:
                expr(a, seen)
    def body(stmts, scope, seen):
        for s in stmts:
            kind, line = s[0], s[1]
            if kind == "def":
                if scope != "global":
                    raise CErr(line, "def is only allowed at the top level")
                funcs[s[2]] = len(s[3])
                symbols.append([s[2], "function", "global", line])
                local = set()
                for p in s[3]:
                    declare(p, s[2], line, local)
                body(s[4], s[2], local)
            elif kind == "assign":
                expr(s[3], seen)
                declare(s[2], scope, line, seen)
            elif kind == "for":
                expr(s[3], seen)
                expr(s[4], seen)
                declare(s[2], scope, line, seen)
                body(s[5], scope, seen)
            else:
                if kind == "return" and scope == "global":
                    raise CErr(line, "return outside a function")
                expr(s[2], seen)
                if kind in ("if", "while"):
                    body(s[3], scope, seen)
                    body(s[4], scope, seen)
    body(program, "global", set())
    return symbols

def generate(program):
    units, count = {}, {"t": 0, "L": 0}
    def new(k):
        count[k] += 1
        return f"_t{count[k]}" if k == "t" else f"L{count[k]}"
    def expr(e, code):
        if e[0] in ("num", "var", "str"):
            return e[2]
        if e[0] == "bin":
            a, b = expr(e[3], code), expr(e[4], code)
            op = e[2]
        else:
            args = [expr(x, code) for x in e[3]]
            code += [("param", x, None, None) for x in args]
            op, a, b = "call", e[2], len(args)
        t = new("t")
        code.append((op, a, b, t))
        return t
    def body(stmts, code):
        for s in stmts:
            k = s[0]
            if k == "def":
                sub = []
                body(s[4], sub)
                units[s[2]] = (s[3], sub + [("return", 0, None, None)])
            elif k == "assign":
                code.append(("=", expr(s[3], code), None, s[2]))
            elif k in ("print", "return"):
                code.append((k, expr(s[2], code), None, None))
            elif k == "expr":
                expr(s[2], code)
            elif k == "if":
                other, end = new("L"), new("L")
                code.append(("ifFalse", expr(s[2], code), None, other))
                body(s[3], code)
                code.extend([("goto", None, None, end), ("label", None, None, other)])
                body(s[4], code)
                code.append(("label", None, None, end))
            else:
                top, end = new("L"), new("L")
                if k == "for":
                    i, stop = new("t"), new("t")
                    code.append(("=", expr(s[3], code), None, i))
                    code.append(("=", expr(s[4], code), None, stop))
                    code.append(("label", None, None, top))
                    t = new("t")
                    code.extend([("<", i, stop, t), ("ifFalse", t, None, end), ("=", i, None, s[2])])
                    body(s[5], code)
                    code.append(("+", i, 1, i))
                else:
                    code.append(("label", None, None, top))
                    code.append(("ifFalse", expr(s[2], code), None, end))
                    body(s[3], code)
                code.extend([("goto", None, None, top), ("label", None, None, end)])
    main = []
    body(program, main)
    units["main"] = ([], main)
    return units

OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b, "//": lambda a, b: a // b,
       "==": lambda a, b: int(a == b), "!=": lambda a, b: int(a != b), "<": lambda a, b: int(a < b),
       ">": lambda a, b: int(a > b), "<=": lambda a, b: int(a <= b), ">=": lambda a, b: int(a >= b)}

def is_text(x):
    return isinstance(x, str) and x.startswith('"')

def optimize(code):
    known, out = {}, []
    for op, a, b, r in code:
        if op == "label":
            known = {}
        if op != "call":
            a, b = known.get(a, a), known.get(b, b)
        if op in OPS and isinstance(a, int) and isinstance(b, int) and not (op == "//" and b == 0):
            op, a, b = "=", OPS[op](a, b), None
        if r:
            known.pop(r, None)
            if op == "=" and isinstance(a, int):
                known[r] = a
        out.append((op, a, b, r))
    used = {x for q in out for x in q[1:3]}
    return [q for q in out if q[0] == "call" or not (q[3] and q[3].startswith("_t") and q[3] not in used)]

def show(q):
    op, a, b, r = q
    if op == "label": return f"{r}:"
    if op == "goto": return f"goto {r}"
    if op == "ifFalse": return f"ifFalse {a} goto {r}"
    if op == "call": return f"{r} = call {a}, {b}"
    if op == "=": return f"{r} = {a}"
    if op in OPS: return f"{r} = {a} {op} {b}"
    return f"{op} {a}"

def listing(units):
    return "\n".join(f"{n}:\n" + "\n".join("    " + show(q) for q in c) for n, (p, c) in units.items())

def cname(x):
    return f"{x}_" if x in ("int", "char", "float", "long", "do", "switch", "case", "auto", "main") else str(x)

def to_c(units):
    out = ["#include <stdio.h>", "",
           "static int fdiv(int a, int b) { int q = a / b; return (a % b && (a < 0) != (b < 0)) ? q - 1 : q; }", ""]
    for name, (params, code) in units.items():
        head = "int main(void)" if name == "main" else f"int {cname(name)}({', '.join('int ' + cname(p) for p in params) or 'void'})"
        out.append(head + " {")
        local = dict.fromkeys(q[3] for q in code if q[3] and q[0] not in ("label", "goto", "ifFalse") and q[3] not in params)
        out += [f"    int {cname(v)} = 0;" for v in local]
        args = []
        for op, a, b, r in code:
            x, y = cname(a), cname(b)
            if op == "param":
                args.append(x)
                continue
            if op == "call":
                cut = len(args) - b
                line = f"{cname(r)} = {x}({', '.join(args[cut:])});"
                del args[cut:]
            elif op == "label": line = f"{r}: ;"
            elif op == "goto": line = f"goto {r};"
            elif op == "ifFalse": line = f"if (!{x}) goto {r};"
            elif op == "print": line = f'printf("{"%s" if is_text(a) else "%d"}\\n", {x});'
            elif op == "return": line = f"return {x};"
            elif op == "=": line = f"{cname(r)} = {x};"
            elif op == "//": line = f"{cname(r)} = fdiv({x}, {y});"
            else: line = f"{cname(r)} = {x} {op} {y};"
            out.append("    " + line)
        out += ["    return 0;"] * (name == "main") + ["}", ""]
    return "\n".join(out)

def execute(units):
    output, steps = [], [0]
    def run(name, args, depth):
        if depth > 100:
            raise CErr(0, "Recursion is too deep")
        params, code = units[name]
        env, pending, pc = dict(zip(params, args)), [], 0
        labels = {q[3]: i for i, q in enumerate(code) if q[0] == "label"}
        def val(x):
            if isinstance(x, int): return x
            if is_text(x): return json.loads(x)
            if x not in env: raise CErr(0, f"'{x}' has no value at run time")
            return env[x]
        while pc < len(code):
            op, a, b, r = code[pc]
            pc += 1
            steps[0] += 1
            if steps[0] > 100000:
                raise CErr(0, "Program stopped: possible infinite loop")
            if op == "goto" or (op == "ifFalse" and not val(a)): pc = labels[r]
            elif op == "param": pending.append(val(a))
            elif op == "call":
                cut = len(pending) - b
                env[r] = run(a, pending[cut:], depth + 1)
                del pending[cut:]
            elif op == "return": return val(a)
            elif op == "print": output.append(str(val(a)))
            elif op == "=": env[r] = val(a)
            elif op in OPS:
                if op == "//" and val(b) == 0: raise CErr(0, "Division by zero")
                env[r] = OPS[op](val(a), val(b))
        return 0
    run("main", [], 0)
    return "\n".join(output)

def compile_code(src):
    res = {"tokens": [], "ast": "", "symbols": [], "tac": "", "optimized": "", "c": "", "output": "", "errors": []}
    try:
        toks = lex(src)
        res["tokens"] = [[t[2], t[3], t[0], t[1]] for t in toks if t[0] not in ("NEWLINE", "EOF")]
        program, p = [], Parser(toks)
        while not p.at("EOF"):
            program.append(p.statement())
        res["ast"] = "Program\n" + tree(program, 1)
        res["symbols"] = check(program)
        units = generate(program)
        res["tac"] = listing(units)
        best = {n: (ps, optimize(c)) for n, (ps, c) in units.items()}
        res["optimized"], res["c"] = listing(best), to_c(best)
        res["output"] = execute(best)
    except CErr as e:
        res["errors"] = [{"line": e.line, "msg": e.msg}]
    except Exception as e:
        res["errors"] = [{"line": 0, "msg": f"Compiler error: {e}"}]
    return json.dumps(res)