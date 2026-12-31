import { Brackets, Cpu, FileCode, LayoutDashboard, ListChecks, Network, X } from "lucide-react";
import { GROUPS } from "@/lib/data";

const ICONS = [LayoutDashboard, Brackets, Network, ListChecks, FileCode, Cpu];
type MobileScreen = "code" | "results";

type Props = {
  group: string;
  tab: string;
  mobileOpen: boolean;
  mobileScreen: MobileScreen;
  onTab: (t: string) => void;
  onGroup: (g: string) => void;
  onClose: () => void;
  onMobileScreen: (screen: MobileScreen) => void;
};

export default function SideBar({ group, tab, mobileOpen, mobileScreen, onTab, onGroup, onClose, onMobileScreen }: Props) {
  function openCode() {
    onMobileScreen("code");
    onClose();
  }

  function openResult(nextGroup: string, nextTab: string) {
    onGroup(nextGroup);
    onTab(nextTab);
    onMobileScreen("results");
    onClose();
  }

  return (
    <>
      <nav className="flex w-12 shrink-0 flex-col bg-[#333333]">
        {Object.keys(GROUPS).map((g, i) => {
          const Icon = ICONS[i];
          return (
            <button key={g} title={g} onClick={() => onGroup(g)}
              className={`flex h-12 items-center justify-center border-l-2 ${g === group ? "border-[#007ACC] text-white" : "border-transparent text-[#8B8B8B]"}`}>
              <Icon size={22} />
            </button>
          );
        })}
      </nav>
      <aside className="w-52 shrink-0 bg-[#252526]">
        <h2 className="px-4 py-2 text-[11px] font-bold uppercase">{group}</h2>
        {GROUPS[group].map(t => (
          <button key={t} onClick={() => onTab(t)}
            className={`block w-full px-5 py-1 text-left ${t === tab ? "bg-[#264F78] text-white" : "hover:bg-[#2A2D2E]"}`}>{t}</button>
        ))}
      </aside>
      <div id="mobile-navigation" className={`mobile-drawer ${mobileOpen ? "is-open" : ""}`} aria-hidden={!mobileOpen}>
        <button className="mobile-drawer-backdrop" onClick={onClose} tabIndex={mobileOpen ? 0 : -1} aria-label="Close navigation" />
        <aside className="mobile-drawer-panel" aria-label="Compiler navigation">
          <div className="mobile-drawer-heading">
            <span>Navigate</span>
            <button onClick={onClose} aria-label="Close menu"><X size={20} /></button>
          </div>
          <button onClick={openCode} className={`mobile-drawer-code ${mobileScreen === "code" ? "active" : ""}`}>
            <FileCode size={18} /> <span>main.py</span><span className="mobile-drawer-hint">Code editor</span>
          </button>
          {Object.entries(GROUPS).map(([name, tabs], i) => {
            const Icon = ICONS[i];
            return (
              <section className="mobile-drawer-group" key={name}>
                <h2><Icon size={15} />{name}</h2>
                {tabs.map(item => (
                  <button key={item} onClick={() => openResult(name, item)} className={mobileScreen === "results" && item === tab ? "active" : ""}>
                    {item}
                  </button>
                ))}
              </section>
            );
          })}
        </aside>
      </div>
    </>
  );
}