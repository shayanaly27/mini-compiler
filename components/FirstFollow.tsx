"use client";

import { useMemo, useState } from "react";
import { analyzeGrammar, analyzeParser, formatSet, type GrammarAnalysis, type ParserTab } from "@/lib/grammar";

const DEFAULT_GRAMMAR = `S -> E
E -> E + T | T
T -> T * F | F
F -> ( E ) | num`;

const PRESETS: Record<string, string> = {
  expression: DEFAULT_GRAMMAR,
  ll1: `E -> T E'
E' -> + T E' | eps
T -> F T'
T' -> * F T' | eps
F -> ( E ) | id`,
  lr0: `S -> a A | b
A -> c`,
  assignment: `S -> id = E
E -> E + T | T
T -> id | num`,
};

export default function FirstFollow({ tab }: { tab: "FIRST/FOLLOW" | ParserTab }) {
  const [source, setSource] = useState(DEFAULT_GRAMMAR);
  const [preset, setPreset] = useState("expression");
  const [analysis, setAnalysis] = useState<GrammarAnalysis | null>(() => analyzeGrammar(DEFAULT_GRAMMAR));
  const [error, setError] = useState("");
  const parserReport = useMemo(
    () => analysis && tab !== "FIRST/FOLLOW" ? analyzeParser(analysis, tab) : null,
    [analysis, tab],
  );

  function calculate() {
    try {
      setAnalysis(analyzeGrammar(source));
      setError("");
    } catch (cause) {
      setAnalysis(null);
      setError(cause instanceof Error ? cause.message : "Could not read this grammar.");
    }
  }

  return (
    <div className="space-y-3 p-3">
      {tab === "FIRST/FOLLOW" && <h2 className="font-bold">FIRST and FOLLOW sets</h2>}
      {tab !== "FIRST/FOLLOW" && <h2 className="font-bold">{tab} grammar check</h2>}
      <p className="text-sm text-[#A8A8A8]">
        Enter one rule per line. Separate symbols with spaces. Use ε or eps for an empty alternative.
        The first rule’s left side is the start symbol.
      </p>
      <label htmlFor="grammar-preset" className="block text-sm">Grammar preset</label>
      <select
        id="grammar-preset"
        value={preset}
        onChange={event => {
          const nextPreset = event.target.value;
          setPreset(nextPreset);
          if (nextPreset in PRESETS) setSource(PRESETS[nextPreset]);
        }}
        className="block w-full border border-[#555] bg-[#252526] px-3 py-2 text-[#CCCCCC] outline-none focus:border-[#007ACC]"
      >
        <option value="expression">Expression (SLR / LR)</option>
        <option value="ll1">Expression (LL(1) form)</option>
        <option value="lr0">LR(0) grammar (no conflicts)</option>
        <option value="assignment">Assignment statement</option>
        <option value="custom">Custom grammar</option>
      </select>
      <textarea
        id="grammar-input"
        value={source}
        onChange={event => {
          setSource(event.target.value);
          setPreset("custom");
        }}
        spellCheck={false}
        rows={7}
        className="block min-h-32 w-full resize-y border border-[#555] bg-[#1E1E1E] p-2 font-mono text-sm text-[#CCCCCC] outline-none focus:border-[#007ACC]"
        aria-describedby={error ? "grammar-error" : undefined}
      />
      <button
        type="button"
        onClick={calculate}
        className="bg-[#0E639C] px-3 py-1 text-white hover:bg-[#1177BB]"
      >
        Analyze
      </button>
      {error && <p id="grammar-error" role="alert" className="text-[#F48771]">{error}</p>}
      {tab === "FIRST/FOLLOW" && analysis && (
        <section aria-live="polite">
          <h3 className="mb-2 font-bold">FIRST and FOLLOW</h3>
          <table className="w-full border-collapse font-mono text-sm">
            <thead>
              <tr>
                {["Symbol", "FIRST", "FOLLOW"].map(label => (
                  <th key={label} className="border border-[#3C3C3C] px-3 py-1 text-left">{label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {analysis.nonterminals.map(name => (
                <tr key={name}>
                  <td className="border border-[#3C3C3C] px-3 py-1">{name}</td>
                  <td className="border border-[#3C3C3C] px-3 py-1">{formatSet(analysis.first.get(name)!)}</td>
                  <td className="border border-[#3C3C3C] px-3 py-1">{formatSet(analysis.follow.get(name)!)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      {parserReport && (
        <section aria-live="polite" className="space-y-3">
          <div
            role="status"
            className={`border-l-2 p-3 ${parserReport.conflicts.length ? "border-[#F48771] bg-[#352323]" : "border-[#4EC9B0] bg-[#1E332E]"}`}
          >
            <p className="font-bold">{parserReport.classification}</p>
            {parserReport.conflicts.length > 0 && (
              <ul className="mt-1 list-inside list-disc text-sm">
                {parserReport.conflicts.map((conflict, index) => <li key={`${index}-${conflict}`}>{conflict}</li>)}
              </ul>
            )}
          </div>
          {parserReport.itemRows && (
            <section>
              <h3 className="mb-2 font-bold">Canonical item sets</h3>
              <table className="w-full border-collapse font-mono text-sm">
                <thead><tr>{["State", "Items"].map(label => <th key={label} className="border border-[#3C3C3C] px-3 py-1 text-left">{label}</th>)}</tr></thead>
                <tbody>{parserReport.itemRows.map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column} className="whitespace-pre-wrap border border-[#3C3C3C] px-3 py-1">{cell}</td>)}</tr>)}</tbody>
              </table>
            </section>
          )}
          <section>
            <h3 className="mb-2 font-bold">{tab === "LL(1)" ? "Parsing table" : tab === "Op-Precedence" ? "Precedence table" : "ACTION and GOTO table"}</h3>
            <table className="w-full border-collapse font-mono text-sm">
              <thead><tr>{parserReport.head.map((label, index) => <th key={index} className="border border-[#3C3C3C] px-3 py-1 text-left">{label}</th>)}</tr></thead>
              <tbody>{parserReport.rows.map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column} className="whitespace-pre-wrap border border-[#3C3C3C] px-3 py-1">{cell}</td>)}</tr>)}</tbody>
            </table>
          </section>
        </section>
      )}
    </div>
  );
}
