import { useRef, useState } from "react";
import type { CSSProperties, PointerEvent } from "react";
import { Result } from "@/lib/data";

export default function BottomPanel({ res, log, onDownload }: { res: Result | null; log: string; onDownload: () => void }) {
  const [panel, setPanel] = useState("Output");
  const [panelHeight, setPanelHeight] = useState(30);
  const drag = useRef<{ y: number; height: number } | null>(null);
  const problems = res?.errors.map(e => (e.line ? `Line ${e.line}: ` : "") + e.msg).join("\n") || "No problems.";
  const text = panel === "Output" ? log || res?.output : panel === "Problems" ? problems : res?.c;

  function startResize(event: PointerEvent<HTMLButtonElement>) {
    drag.current = { y: event.clientY, height: panelHeight };
    event.currentTarget.setPointerCapture(event.pointerId);
  }

  function moveResize(event: PointerEvent<HTMLButtonElement>) {
    if (!drag.current) return;
    const change = ((drag.current.y - event.clientY) / window.innerHeight) * 100;
    setPanelHeight(Math.max(12, Math.min(58, drag.current.height + change)));
  }

  function stopResize() {
    drag.current = null;
  }

  return (
    <footer className="flex h-48 shrink-0 flex-col border-t border-[#3C3C3C]" style={{ "--panel-height": `${panelHeight}dvh` } as CSSProperties}>
      <button type="button" className="panel-resize-handle" aria-label="Resize output panel" onPointerDown={startResize}
        onPointerMove={moveResize} onPointerUp={stopResize} onPointerCancel={stopResize}
        onKeyDown={event => {
          if (event.key === "ArrowUp") setPanelHeight(height => Math.min(58, height + 3));
          if (event.key === "ArrowDown") setPanelHeight(height => Math.max(12, height - 3));
        }}>
        <span aria-hidden="true" />
      </button>
      <div className="bottom-panel-tabs flex gap-2 bg-[#252526] px-2 py-1">
        {["Output", "Problems", "Generated C Code"].map(p => (
          <button key={p} onClick={() => setPanel(p)} className={`px-2 ${p === panel ? "text-white underline" : ""}`}>{p}</button>
        ))}
        <button onClick={() => navigator.clipboard.writeText(res?.c ?? "")} className="bottom-panel-action ml-auto border border-[#3C3C3C] px-3">Copy C</button>
        <button onClick={onDownload} className="bottom-panel-action border border-[#3C3C3C] px-3">Download</button>
      </div>
      <pre className="flex-1 overflow-auto p-2 font-mono text-sm leading-[1.15]">{text}</pre>
    </footer>
  );
}