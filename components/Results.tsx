import { Result, TABS } from "@/lib/data";
import FirstFollow from "@/components/FirstFollow";

type Rows = (string | number)[][];
type Full = Result & { theory?: Record<string, [string, string[], Rows][]>; notes?: Record<string, string> };

function Table({ head, rows }: { head: string[]; rows: Rows }) {
  return (
    <table className="w-full border-collapse font-mono text-sm">
      <thead><tr>{head.map((h, i) => <th key={i} className="border border-[#3C3C3C] px-3 py-1 text-left">{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className="whitespace-pre-wrap border border-[#3C3C3C] px-3 py-1">{c}</td>)}</tr>)}</tbody>
    </table>
  );
}

function Graph({ edges, accept }: { edges: Rows; accept: string[] }) {
  const nodes = [...new Set(edges.flatMap(e => [String(e[0]), String(e[1])]))];
  const at = (n: string | number) => {
    const a = (2 * Math.PI * nodes.indexOf(String(n))) / nodes.length - Math.PI;
    return [260 + 180 * Math.cos(a), 220 + 160 * Math.sin(a)];
  };
  const [sx, sy] = at(nodes[0]);
  return (
    <svg viewBox="0 0 520 440" className="mx-auto w-full max-w-xl text-[11px]">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0 0L10 5L0 10z" fill="#8B8B8B" />
        </marker>
      </defs>
      {accept.length > 0 && <path d={`M${sx - 62} ${sy} L${sx - 29} ${sy}`} stroke="#8B8B8B" markerEnd="url(#arrow)" />}
      {edges.map(([from, to, label], i) => {
        const [x1, y1] = at(from), [x2, y2] = at(to);
        if (from === to) return (
          <g key={i}>
            <circle cx={x1} cy={y1 - 30} r="14" fill="none" stroke="#8B8B8B" />
            <text x={x1} y={y1 - 48} textAnchor="middle" fill="#CE9178">{label}</text>
          </g>
        );
        const dx = x2 - x1, dy = y2 - y1, d = Math.hypot(dx, dy);
        const cx = (x1 + x2) / 2 - (dy / d) * 30, cy = (y1 + y2) / 2 + (dx / d) * 30;
        const k = 30 / Math.hypot(x2 - cx, y2 - cy);
        return (
          <g key={i}>
            <path d={`M${x1} ${y1} Q${cx} ${cy} ${x2 - (x2 - cx) * k} ${y2 - (y2 - cy) * k}`} fill="none" stroke="#8B8B8B" markerEnd="url(#arrow)" />
            <text x={(x1 + 2 * cx + x2) / 4} y={(y1 + 2 * cy + y2) / 4 - 3} textAnchor="middle" fill="#CE9178">{label}</text>
          </g>
        );
      })}
      {nodes.map(n => {
        const [x, y] = at(n);
        return (
          <g key={n}>
            <circle cx={x} cy={y} r="28" fill="#252526" stroke="#007ACC" />
            {accept.includes(n) && <circle cx={x} cy={y} r="23" fill="none" stroke="#007ACC" />}
            <text x={x} y={y + 4} textAnchor="middle" fill="#CCCCCC">{n}</text>
          </g>
        );
      })}
    </svg>
  );
}

function Base({ tab, res }: { tab: string; res: Full }) {
  if (tab === "Lexical") return <Table head={["Line", "Column", "Token type", "Lexeme"]} rows={res.tokens} />;
  if (tab === "Semantic") return <Table head={["Name", "Type", "Scope", "Line"]} rows={res.symbols} />;
  if (tab === "Overview") return <Table head={["Item", "Value"]} rows={[["Tokens", res.tokens.length], ["Symbols", res.symbols.length], ["Errors", res.errors.length]]} />;
  const text: Record<string, string> = { "Syntax / AST": res.ast, TAC: res.tac, Optimized: res.optimized, Target: res.c, Execution: res.output };
  return tab in text ? <pre className="p-3 font-mono text-sm">{text[tab]}</pre> : null;
}

function View({ tab, res }: { tab: string; res: Full | null }) {
  if (["FIRST/FOLLOW", "LL(1)", "LR(0) Items", "SLR(1)", "CLR(1)", "LALR(1)", "Op-Precedence"].includes(tab)) {
    return <FirstFollow tab={tab as "FIRST/FOLLOW" | "LL(1)" | "LR(0) Items" | "SLR(1)" | "CLR(1)" | "LALR(1)" | "Op-Precedence"} />;
  }
  if (!res) return <p className="p-3 text-[#8B8B8B]">Press Compile.</p>;
  return (
    <>
      {res.notes?.[tab] && <p className="px-3 py-2 text-[#6A9955]">{res.notes[tab]}</p>}
      <Base tab={tab} res={res} />
      {res.theory?.[tab]?.map(([title, head, rows]) => (
        <div key={title} className="mb-4">
          <h3 className="px-3 py-2 font-bold">{title}</h3>
          {head[0] === "graph" ? <Graph edges={rows} accept={head.slice(1)} /> : <Table head={head} rows={rows} />}
        </div>
      ))}
    </>
  );
}

export default function Results({ tab, res, onTab }: { tab: string; res: Result | null; onTab: (t: string) => void }) {

  return (
    <section className="flex w-1/2 min-w-0 flex-col">
      <div className="flex shrink-0 overflow-x-auto bg-[#252526]">
        {TABS.map(t => (
          <button key={t} onClick={() => onTab(t)}
            className={`whitespace-nowrap border-t-2 px-3 py-2 ${t === tab ? "border-[#007ACC] bg-[#1E1E1E] text-white" : "border-transparent bg-[#2D2D2D]"}`}>{t}</button>
        ))}
      </div>
      <div className="flex-1 overflow-auto"><View tab={tab} res={res} /></div>
    </section>
  );
}
