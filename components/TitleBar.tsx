import { Menu } from "lucide-react";
import { useState } from "react";
import { EXAMPLES } from "@/lib/data";

type Props = {
  onNew: () => void;
  onDownload: () => void;
  onExample: (name: string) => void;
  onTest: () => void;
  onMenu: () => void;
  ready: boolean;
};

export default function TitleBar({ onNew, onDownload, onExample, onTest, onMenu, ready }: Props) {
  const [open, setOpen] = useState("");
  const menus: Record<string, [string, () => void][]> = {
    File: [["New file", onNew], ["Download C code", onDownload]],
    Examples: Object.keys(EXAMPLES).map(n => [n, () => onExample(n)]),
    Help: [["Supported syntax", () => alert("Whole numbers, + - * //, comparisons, if/else, while, for range, def, return, print")]],
  };

  return (
    <header className="relative flex items-center bg-[#3C3C3C] px-2 py-1">
      <button className="mobile-menu-button" onClick={onMenu} aria-label="Open navigation" aria-controls="mobile-navigation">
        <Menu size={20} />
      </button>
      {Object.entries(menus).map(([name, items]) => (
        <div key={name} className="relative" onMouseLeave={() => setOpen("")}>
          <button onClick={() => setOpen(open === name ? "" : name)} className="px-3 py-1 hover:bg-[#505050]">{name}</button>
          {open === name && (
            <div className="absolute left-0 top-full z-10 w-48 border border-[#454545] bg-[#252526]">
              {items.map(([label, run]) => (
                <button key={label} onClick={() => { run(); setOpen(""); }} className="block w-full px-4 py-1 text-left hover:bg-[#094771]">{label}</button>
              ))}
            </div>
          )}
        </div>
      ))}
      <span className="pointer-events-none absolute inset-x-0 text-center">Mini Compiler</span>
      <button onClick={onTest} disabled={!ready} className="relative ml-auto border border-[#555] px-3 py-0.5 disabled:opacity-50">Run self-tests</button>
    </header>
  );
}