import json, re

KEYWORDS = {"def", "return", "if", "else", "while", "for", "in", "print", "range", "input", "inputdec", "inputtext"}
INPUTS = ("input", "inputdec", "inputtext")
RX = re.compile(r"""(?P<STRING>"[^"\n\\]*"|'[^'\n\\]*')|(?P<NUMBER>\d+(?:\.\d+)?)|(?P<IDENTIFIER>[A-Za-z_]\w*)"""
                r"|(?P<OPERATOR>//|==|!=|<=|>=|[+\-*/<>=])|(?P<DELIMITER>[():,;])|(?P<SKIP>[ \t]+|#.*)|(?P<ERROR>.)")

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
            node = ("print", line, self.expr())
            self.eat(")")
        elif v == "return":
            self.take()
            node = ("return", line, self.expr())
        elif v in INPUTS:
            node = ("expr", line, self.expr())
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
        return self.binary(("*", "/", "//"), self.unary)
    def unary(self):
        t = self.take()
        if t[1] == "-":
            return ("bin", t[2], "-", ("num", t[2], 0), self.unary())
        if t[0] == "NUMBER":
            return ("num", t[2], float(t[1]) if "." in t[1] else int(t[1]))
        if t[0] == "STRING":
            return ("str", t[2], json.dumps(t[1][1:-1], ensure_ascii=False))
        if t[1] in INPUTS:
            self.eat("(")
            prompt = ("str", t[2], '""') if self.at(")") else self.expr()
            self.eat(")")
            return ("ask", t[2], t[1], prompt)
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
        if kind == "ask":
            expr(e[3], seen)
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

class Code(list):
    """TAC list that remembers the source line of each instruction."""
    def __init__(self):
        super().__init__()
        self.lines, self.line, self.whole = [], 0, set()
    def add(self, op, a=None, b=None, r=None):
        self.append((op, a, b, r))
        self.lines.append(self.line)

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
        elif e[0] == "ask":
            op, a, b = e[2], expr(e[3], code), None
        else:
            args = [expr(x, code) for x in e[3]]
            for x in args:
                code.add("param", x)
            op, a, b = "call", e[2], len(args)
        t = new("t")
        code.line = e[1]
        code.add(op, a, b, t)
        return t
    def body(stmts, code):
        for s in stmts:
            k = s[0]
            code.line = s[1]
            if k == "def":
                sub = Code()
                body(s[4], sub)
                sub.add("return", 0)
                units[s[2]] = (s[3], sub)
            elif k == "assign":
                code.add("=", expr(s[3], code), None, s[2])
            elif k in ("print", "return"):
                code.add(k, expr(s[2], code))
            elif k == "expr":
                expr(s[2], code)
            elif k == "if":
                other, end = new("L"), new("L")
                code.add("ifFalse", expr(s[2], code), None, other)
                body(s[3], code)
                code.add("goto", None, None, end)
                code.add("label", None, None, other)
                body(s[4], code)
                code.add("label", None, None, end)
            else:
                top, end = new("L"), new("L")
                if k == "for":
                    i, stop = new("t"), new("t")
                    code.whole.update((i, stop))
                    code.add("=", expr(s[3], code), None, i)
                    code.add("=", expr(s[4], code), None, stop)
                    code.add("label", None, None, top)
                    t = new("t")
                    code.add("<", i, stop, t)
                    code.add("ifFalse", t, None, end)
                    code.add("=", i, None, s[2])
                    body(s[5], code)
                    code.add("+", i, 1, i)
                else:
                    code.add("label", None, None, top)
                    code.add("ifFalse", expr(s[2], code), None, end)
                    body(s[3], code)
                code.add("goto", None, None, top)
                code.add("label", None, None, end)
    main = Code()
    body(program, main)
    units["main"] = ([], main)
    return units

COMPARE = ("==", "!=", "<", ">", "<=", ">=")
OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
       "/": lambda a, b: a / b, "//": lambda a, b: a // b,
       "==": lambda a, b: int(a == b), "!=": lambda a, b: int(a != b), "<": lambda a, b: int(a < b),
       ">": lambda a, b: int(a > b), "<=": lambda a, b: int(a <= b), ">=": lambda a, b: int(a >= b)}

def is_text(x):
    return isinstance(x, str) and x.startswith('"')

def kind_of(x, env):
    if is_text(x): return "text"
    if isinstance(x, int): return "int"
    if isinstance(x, float): return "float"
    return env.get(x)

def infer(units):
    """Work out whether each name is int, float or text."""
    types = {n: {} for n in units}
    returns = {n: None for n in units}
    changed = [True]
    def put(table, key, new, line):
        old = table.get(key)
        if new is None or old == new:
            return
        if old is not None:
            if "text" in (old, new):
                name = "A function result" if str(key).startswith("_") or key in units else f"'{key}'"
                raise CErr(line, f"{name} cannot hold both text and numbers")
            new = "float"
            if old == new:
                return
        table[key] = new
        changed[0] = True
    rounds = 0
    while changed[0] and rounds < 30:
        changed[0], rounds = False, rounds + 1
        for name, (params, code) in units.items():
            env, pending = types[name], []
            for i, (op, a, b, r) in enumerate(code):
                line = code.lines[i]
                if op == "=":
                    put(env, r, kind_of(a, env), line)
                elif op in OPS:
                    x, y = kind_of(a, env), kind_of(b, env)
                    if "text" in (x, y):
                        if x and y and x != y:
                            raise CErr(line, "Cannot mix text and numbers")
                        if op not in ("+", "==", "!="):
                            raise CErr(line, "Text only works with +, == and !=")
                        put(env, r, "text" if op == "+" else "int", line)
                    elif op in COMPARE:
                        put(env, r, "int", line)
                    elif x and y:
                        put(env, r, "float" if op == "/" or "float" in (x, y) else "int", line)
                elif op == "param":
                    pending.append(kind_of(a, env))
                elif op == "call":
                    cut = len(pending) - b
                    for p, k in zip(units[a][0], pending[cut:]):
                        put(types[a], p, k, line)
                    del pending[cut:]
                    put(env, r, returns[a], line)
                elif op == "return" and i < len(code) - 1:
                    put(returns, name, kind_of(a, env), line)
                elif op in INPUTS:
                    if kind_of(a, env) not in (None, "text"):
                        raise CErr(line, "ask() needs a text question")
                    put(env, r, {"input": "int", "inputdec": "float", "inputtext": "text"}[op], line)
                elif op == "ifFalse" and kind_of(a, env) == "text":
                    raise CErr(line, "A condition cannot be text")
    for name, (params, code) in units.items():
        for t in code.whole:
            if types[name].get(t) not in (None, "int"):
                raise CErr(code.lines[0], "numbers() needs whole numbers")
    return types, {n: k or "int" for n, k in returns.items()}

def optimize(code):
    known, out = {}, []
    for op, a, b, r in code:
        if op == "label":
            known = {}
        if op != "call":
            a, b = known.get(a, a), known.get(b, b)
        if op in OPS and isinstance(a, (int, float)) and isinstance(b, (int, float)) and not (op in ("/", "//") and b == 0):
            op, a, b = "=", OPS[op](a, b), None
        if r:
            known.pop(r, None)
            if op == "=" and isinstance(a, (int, float)):
                known[r] = a
        out.append((op, a, b, r))
    used = {x for q in out for x in q[1:3]}
    keep = ("call",) + INPUTS
    return [q for q in out if q[0] in keep or not (q[3] and q[3].startswith("_t") and q[3] not in used)]

def show(q):
    op, a, b, r = q
    if op == "label": return f"{r}:"
    if op == "goto": return f"goto {r}"
    if op == "ifFalse": return f"ifFalse {a} goto {r}"
    if op == "call": return f"{r} = call {a}, {b}"
    if op == "=": return f"{r} = {a}"
    if op in OPS: return f"{r} = {a} {op} {b}"
    if op in INPUTS: return f"{r} = {op} {a}"
    return f"{op} {a}"

def listing(units):
    return "\n".join(f"{n}:\n" + "\n".join("    " + show(q) for q in c) for n, (p, c) in units.items())

def cname(x):
    taken = ("int", "char", "float", "double", "long", "do", "switch", "case", "auto", "main", "join", "fdiv",
             "floor", "printf", "scanf", "short", "const", "static", "break", "ask_int", "ask_dec", "ask_text",
             "void", "struct", "register", "union", "enum", "goto", "signed", "unsigned", "sizeof", "typedef",
             "default", "continue", "extern", "volatile")
    return f"{x}_" if x in taken else str(x)

C_TYPE = {"int": "int", "float": "double", "text": "const char *"}
C_HELPERS = r'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

static int fdiv(int a, int b) { int q = a / b; return (a % b && (a < 0) != (b < 0)) ? q - 1 : q; }
static const char *join(const char *a, const char *b) { char *s = malloc(strlen(a) + strlen(b) + 1); strcpy(s, a); return strcat(s, b); }
static int ask_int(const char *p) { int v = 0; printf("%s", p); scanf("%d", &v); return v; }
static double ask_dec(const char *p) { double v = 0; printf("%s", p); scanf("%lf", &v); return v; }
static const char *ask_text(const char *p) { char *s = calloc(256, 1); printf("%s", p); scanf(" %255[^\n]", s); return s; }
'''

def to_c(units, types, returns):
    out = [C_HELPERS]
    for name, (params, code) in units.items():
        env = types[name]
        ctype = lambda v: C_TYPE[env.get(v) or "int"]
        args_text = ", ".join(f"{ctype(p)} {cname(p)}" for p in params) or "void"
        out.append("int main(void) {" if name == "main" else f"{C_TYPE[returns[name]]} {cname(name)}({args_text}) {{")
        local = dict.fromkeys(q[3] for q in code if q[3] and q[0] not in ("label", "goto", "ifFalse") and q[3] not in params)
        out += [f"    {ctype(v)} {cname(v)} = {chr(34) * 2 if env.get(v) == 'text' else 0};" for v in local]
        args = []
        for op, a, b, r in code:
            x, y = cname(a), cname(b)
            text = kind_of(a, env) == "text"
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
            elif op == "print":
                fmt = {"int": "%d", "float": "%.10g", "text": "%s"}[kind_of(a, env) or "int"]
                line = f'printf("{fmt}\\n", {x});'
            elif op == "return": line = f"return {x};"
            elif op == "=": line = f"{cname(r)} = {x};"
            elif op in INPUTS:
                fn = {"input": "ask_int", "inputdec": "ask_dec", "inputtext": "ask_text"}[op]
                line = f"{cname(r)} = {fn}({x});"
            elif text and op == "+": line = f"{cname(r)} = join({x}, {y});"
            elif text: line = f"{cname(r)} = strcmp({x}, {y}) {op} 0;"
            elif op == "/": line = f"{cname(r)} = (double){x} / {y};"
            elif op == "//":
                if "float" in (kind_of(a, env), kind_of(b, env)):
                    line = f"{cname(r)} = floor({x} / {y});"
                else:
                    line = f"{cname(r)} = fdiv({x}, {y});"
            else: line = f"{cname(r)} = {x} {op} {y};"
            out.append("    " + line)
        out += ["    return 0;"] * (name == "main") + ["}", ""]
    return "\n".join(out)

def read_input(kind, question):
    import js
    answer = js.prompt(question)
    if not isinstance(answer, str):
        raise CErr(0, "Input was cancelled")
    if kind == "inputtext":
        return answer
    try:
        return int(answer) if kind == "input" else float(answer)
    except ValueError:
        raise CErr(0, f"'{answer}' is not a valid number")

TRACE = []  # calculations recorded while the program runs

def execute(units):
    output, steps = [], [0]
    TRACE.clear()
    def run(name, args, depth):
        if depth > 100:
            raise CErr(0, "Recursion is too deep")
        params, code = units[name]
        env, pending, pc = dict(zip(params, args)), [], 0
        labels = {q[3]: i for i, q in enumerate(code) if q[0] == "label"}
        def val(x):
            if isinstance(x, (int, float)): return x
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
            elif op == "print":
                v = val(a)
                output.append("%.10g" % v if isinstance(v, float) else str(v))
            elif op == "=": env[r] = val(a)
            elif op in INPUTS: env[r] = read_input(op, val(a))
            elif op in OPS:
                if op in ("/", "//") and val(b) == 0: raise CErr(0, "Division by zero")
                left, right = val(a), val(b)
                env[r] = OPS[op](left, right)
                # skip the hidden counter steps of "walk" loops
                if len(TRACE) < 50 and a not in code.whole and r not in code.whole:
                    TRACE.append((code.lines[pc - 1], op, left, right, env[r]))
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
        symbols = check(program)
        units = generate(program)
        types, returns = infer(units)
        label = {"int": "int", "float": "decimal", "text": "text", None: "int"}
        for s in symbols:
            if s[1] != "function":
                s[1] = label[types["main" if s[2] == "global" else s[2]].get(s[0])]
        res["symbols"] = symbols
        res["tac"] = listing(units)
        best = {n: (ps, optimize(c)) for n, (ps, c) in units.items()}
        res["optimized"], res["c"] = listing(best), to_c(best, types, returns)
        if not src.endswith("#norun"):
            res["output"] = execute(units)
    except CErr as e:
        res["errors"] = [{"line": e.line, "msg": e.msg}]
    except Exception as e:
        res["errors"] = [{"line": 0, "msg": f"Compiler error: {e}"}]
    return json.dumps(res)