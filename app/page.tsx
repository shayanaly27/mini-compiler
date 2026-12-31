"use client";
import Script from "next/script";
import { useEffect, useRef, useState } from "react";
import BottomPanel from "@/components/BottomPanel";
import Editor from "@/components/Editor";
import Results from "@/components/Results";
import SideBar from "@/components/SideBar";
import StatusBar from "@/components/StatusBar";
import TitleBar from "@/components/TitleBar";
import { EXAMPLES, EXPECTED, GROUPS, Result } from "@/lib/data";

const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.3/full/";
const FILES = ["/compiler.py", "/language.py", "/theory.py", "/topics.py"];

type Pyodide = {
  runPython: (code: string) => void;
  globals: { get: (name: string) => (s: string) => string };
};
type PyWindow = Window & { loadPyodide: (options: { indexURL: string }) => Promise<Pyodide> };
type MobileScreen = "code" | "results";

export default function Home() {
  const compiler = useRef<((s: string) => string) | null>(null);
  const [ready, setReady] = useState(false);
  const [code, setCode] = useState(EXAMPLES["Sum Loop"]);
  const [res, setRes] = useState<Result | null>(null);
  const [group, setGroup] = useState("Lexical");
  const [tab, setTab] = useState("Lexical");
  const [log, setLog] = useState("");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [mobileScreen, setMobileScreen] = useState<MobileScreen>("code");
  const [showLoader, setShowLoader] = useState(true);

  useEffect(() => {
    if (!ready) return;
    const timer = window.setTimeout(() => setShowLoader(false), 500);
    return () => window.clearTimeout(timer);
  }, [ready]);

  async function startPython() {
    try {
      const py = await (window as unknown as PyWindow).loadPyodide({ indexURL: PYODIDE });
      for (const file of FILES) {
        const response = await fetch(file, { cache: "no-store" });
        if (!response.ok) throw new Error(`${file} not found in the public folder`);
        py.runPython(await response.text());
      }
      compiler.current = py.globals.get("compile_code");
      setReady(true);
    } catch (error) {
      setLog(String(error));
      setShowLoader(false);
    }
  }

  const run = (source: string): Result => JSON.parse(compiler.current!(source));

  function change(next: string) {
    setCode(next);
    setRes(null);
    setLog("");
  }

  function download() {
    if (!res?.c) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([res.c]));
    a.download = "main.c";
    a.click();
  }

  function selfTest() {
    const lines = Object.entries(EXAMPLES).map(([name, source]) => {
      const r = run(source);
      const ok = name === "Error" ? r.errors.length > 0 : !r.errors.length && r.output === EXPECTED[name];
      return `${ok ? "PASS" : "FAIL"}  ${name}`;
    });
    setLog(lines.join("\n"));
  }

  return (
    <div className="flex h-screen flex-col bg-[#1E1E1E] text-[13px] text-[#CCCCCC]">
      <Script src={PYODIDE + "pyodide.js"} onReady={() => { void startPython(); }} />
      {showLoader && (
        <div className={`startup-loader ${ready ? "is-exiting" : ""}`} role="status" aria-live="polite">
          <div className="startup-loader-content">
            <span className="startup-loader-spinner" aria-hidden="true" />
            <span>Loading...</span>
          </div>
        </div>
      )}
      <TitleBar ready={ready} onNew={() => change("")} onDownload={download}
        onExample={n => change(EXAMPLES[n])} onTest={selfTest} onMenu={() => setMobileOpen(true)} />
      <div className="flex min-h-0 flex-1">
        <SideBar group={group} tab={tab} mobileOpen={mobileOpen} mobileScreen={mobileScreen}
          onClose={() => setMobileOpen(false)} onMobileScreen={setMobileScreen} onTab={setTab}
          onGroup={g => { setGroup(g); setTab(GROUPS[g][0]); }} />
        <main className={`flex min-w-0 flex-1 flex-col mobile-${mobileScreen}`}>
          <div className="flex min-h-0 flex-1">
            <Editor code={code} ready={ready} onChange={change} errorLines={res?.errors.map(e => e.line)}
              onCompile={() => { setLog(""); setRes(run(code)); }} />
            <Results tab={tab} res={res} onTab={setTab} />
          </div>
          <BottomPanel res={res} log={log} onDownload={download} />
        </main>
      </div>
      <StatusBar errors={res?.errors.length ?? 0} ready={ready} tab={tab} />
    </div>
  );
}