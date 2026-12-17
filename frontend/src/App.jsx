import { useEffect, useState } from "react";
import AddBorrowers from "./components/AddBorrowers.jsx";
import BorrowerView from "./components/BorrowerView.jsx";
import MLView from "./components/MLView.jsx";
import Portfolio from "./components/Portfolio.jsx";
import RiskTable from "./components/RiskTable.jsx";

const TABS = [
  ["portfolio", "Portfolio"],
  ["risk", "Risk ranking"],
  ["add", "Add borrowers"],
];

// hash routes: #/portfolio, #/risk, #/add, #/borrowers/B017 (a borrower page; keeps the tab it was opened from highlighted as Portfolio)
const parse = () => {
  const [tab = "portfolio", code] = location.hash.replace(/^#\/?/, "").split("/");
  return { tab: tab === "borrowers" || tab === "ml" || TABS.some(([k]) => k === tab) ? tab : "portfolio", code };
};

export default function App() {
  const [route, setRoute] = useState(parse);
  const [version, setVersion] = useState(0); // bumped after a pipeline run so the other pages reload
  useEffect(() => {
    const on = () => setRoute(parse());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);

  const goTo = (tab, code) => (location.hash = `#/${tab}${code ? `/${code}` : ""}`);
  const { tab, code } = route;

  return (
    <>
      <header className="top">
        <div>
          <h1>Credit Risk Monitor</h1>
          <span className="muted">Default outlook for your fund holdings, next 3 months</span>
        </div>
        <nav>
          {TABS.map(([k, label]) => (
            <a key={k} className={k === tab || (tab === "borrowers" && k === "portfolio") ? "active" : ""} onClick={() => goTo(k)}>
              {label}
            </a>
          ))}
        </nav>
        <a className={`ml-btn ${tab === "ml" ? "active" : ""}`} title="Models and pipeline" aria-label="Machine learning: models and pipeline" onClick={() => goTo("ml")}>
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <rect x="6" y="6" width="12" height="12" rx="2" /><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4" /><path d="M9.5 14.5v-5l2.5 3 2.5-3v5" />
          </svg>
          <span>ML</span>
        </a>
      </header>
      <main>
        {tab === "portfolio" && <Portfolio key={version} initial={code} open={(c) => goTo("borrowers", c)} />}
        {tab === "risk" && <RiskTable key={version} onOpen={(c) => goTo("borrowers", c)} />}
        {tab === "add" && <AddBorrowers open={(c) => goTo("borrowers", c)} />}
        {tab === "ml" && <MLView section={code} goTo={(sec) => goTo("ml", sec)} onChanged={() => setVersion((v) => v + 1)} />}
        {tab === "borrowers" && <BorrowerView code={code} back={() => history.back()} />}
      </main>
    </>
  );
}
