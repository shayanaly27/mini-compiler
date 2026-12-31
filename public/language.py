import json, re

# our word -> internal meaning
WORDS = {"make": "def", "send": "return", "check": "if", "orelse": "else", "until_false": "while",
         "walk": "for", "through": "in", "numbers": "range", "say": "print",
         "ask": "input", "askdec": "inputdec", "asktext": "inputtext"}
OURS = {v: k for k, v in WORDS.items()}

_lex = lex
_python_compile = compile_code

def lex(src):
    toks = []
    for kind, value, line, col in _lex(src):
        if kind == "KEYWORD":
            raise CErr(line, f"Unknown word '{value}'. Did you mean '{OURS[value]}'?")
        if kind == "IDENTIFIER" and value in WORDS:
            kind, value = "KEYWORD", WORDS[value]
        toks.append((kind, value, line, col))
    return toks

def compile_code(src):
    res = json.loads(_python_compile(src))
    for token in res["tokens"]:
        if token[2] == "KEYWORD":
            token[3] = OURS[token[3]]
    for error in res["errors"]:
        if not error["msg"].startswith("Unknown word"):
            error["msg"] = re.sub(r"\b(" + "|".join(OURS) + r")\b", lambda m: OURS[m[0]], error["msg"])
    return json.dumps(res)