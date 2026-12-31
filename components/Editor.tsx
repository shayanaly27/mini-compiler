import { useRef } from "react";
import { EXAMPLES } from "@/lib/data";

type Props = {
  code: string;
  ready: boolean;
  errorLines?: number[];
  onChange: (code: string) => void;
  onCompile: () => void;
};

const TOKEN = /(#.*|"[^"\n]*"?|'[^'\n]*'?|\b[A-Za-z_]\w*\b|\b\d+(?:\.\d+)?\b)/g;
const CONTROL = ["check", "orelse", "until_false", "walk", "send"];
const KEYWORD = ["make", "through"];
const BUILTIN = ["say", "numbers", "ask", "askdec", "asktext"];

function color(word: string, next: string) {
  if (word.startsWith("#")) return "#6A9955";
  if (word.startsWith('"') || word.startsWith("'")) return "#CE9178";
  if (/^\d/.test(word)) return "#B5CEA8";
  if (CONTROL.includes(word)) return "#C586C0";
  if (KEYWORD.includes(word)) return "#569CD6";
  if (BUILTIN.includes(word) || next.startsWith("(")) return "#DCDCAA";
  return "#9CDCFE";
}

function highlight(line: string) {
  return line.split(TOKEN).map((part, i, all) =>
    i % 2 ? <span key={i} style={{ color: color(part, all[i + 1]) }}>{part}</span> : part
  );
}

export default function Editor({ code, ready, errorLines = [], onChange, onCompile }: Props) {
  const gutter = useRef<HTMLPreElement>(null);
  const colors = useRef<HTMLPreElement>(null);
  const current = Object.keys(EXAMPLES).find(n => EXAMPLES[n] === code) ?? "";
  const text = "m-0 whitespace-pre font-mono text-sm leading-[21px]";
  const lines = code.split("\n");

  return (
    <section className="flex w-1/2 min-w-0 flex-col border-r border-[#3C3C3C]">
      <div className="flex items-center gap-2 bg-[#252526] p-1.5">
        <span className="mr-auto px-2">main.ul</span>
        <select value={current} onChange={e => onChange(EXAMPLES[e.target.value])} className="border border-[#3C3C3C] bg-[#252526] px-2 py-0.5">
          <option value="" disabled>Examples</option>
          {Object.keys(EXAMPLES).map(n => <option key={n}>{n}</option>)}
        </select>
        <button onClick={onCompile} disabled={!ready} className="bg-[#0E639C] px-3 py-0.5 text-white hover:bg-[#1177BB] disabled:opacity-50">▶ Compile</button>
        <button onClick={() => onChange("")} className="border border-[#3C3C3C] px-3 py-0.5">Clear</button>
      </div>
      <div className="flex min-h-0 flex-1">
        <pre ref={gutter} className={`${text} overflow-hidden px-3 pt-2 pb-8 text-right text-[#858585]`}>
          {lines.map((_, i) => (
            <div key={i} className={errorLines.includes(i + 1) ? "bg-[#F48771] text-black" : ""}>{i + 1}</div>
          ))}
        </pre>
        <div className="relative min-w-0 flex-1">
          <pre ref={colors} aria-hidden className={`${text} pointer-events-none absolute inset-0 overflow-hidden pt-2 pr-8 pb-8 text-[#D4D4D4]`}>
            {lines.map((line, i) => (
              <div key={i} className={errorLines.includes(i + 1) ? "bg-[#5A1D1D] underline decoration-[#F48771] decoration-wavy" : ""}>
                {line ? highlight(line) : " "}
              </div>
            ))}
          </pre>
          <textarea value={code} wrap="off" spellCheck={false} data-gramm="false" autoCapitalize="off" autoCorrect="off"
            onChange={e => onChange(e.target.value)}
            onScroll={e => {
              const { scrollTop, scrollLeft } = e.currentTarget;
              if (gutter.current) gutter.current.scrollTop = scrollTop;
              if (colors.current) {
                colors.current.scrollTop = scrollTop;
                colors.current.scrollLeft = scrollLeft;
              }
            }}
            onKeyDown={e => {
              if (e.key !== "Tab") return;
              e.preventDefault();
              const el = e.currentTarget;
              el.setRangeText("    ", el.selectionStart, el.selectionEnd, "end");
              onChange(el.value);
            }}
            className={`${text} absolute inset-0 h-full w-full resize-none bg-transparent pt-2 pr-8 pb-8 text-transparent caret-white outline-none`} />
        </div>
      </div>
    </section>
  );
}