import { useEffect, useState } from "react";
import { health } from "./api/client.js";
import BorrowerView from "./components/BorrowerView.jsx";
import ModelsView from "./components/ModelsView.jsx";
import PipelineView from "./components/PipelineView.jsx";
import RiskTable from "./components/RiskTable.jsx";

const TABS = [
  ["risk", "Risk table"],
  ["borrowers", "Borrowers"],
  ["models", "Models"],
  ["pipeline", "Pipeline"],
];

// hash routes: #/risk, #/borrowers, #/borrowers/B017, #/models, #/pipeline
const parse = () => {
  const [tab = "risk", code] = location.hash.replace(/^#\/?/, "").split("/");
  return { tab: TABS.some(([k]) => k === tab) ? tab : "risk", code };
};

export default function App() {
  const [route, setRoute] = useState(parse);
  const [api, setApi] = useState("checking");
  const [version, setVersion] = useState(0); // bumped after pipeline runs so other views reload
  useEffect(() => {
    const on = () => setRoute(parse());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  useEffect(() => {
    health().then(() => setApi("up")).catch(() => setApi("down"));
  }, []);

  const goTo = (tab, code) => (location.hash = `#/${tab}${code ? `/${code}` : ""}`);
  const { tab, code } = route;

  return (
    <>
      <header className="top">
        <div>
          <h1>Borrower Risk</h1>
          <span className="muted">3-month probability of default</span>
        </div>
        <nav>
          {TABS.map(([k, label]) => (
            <a key={k} className={k === tab ? "active" : ""} onClick={() => goTo(k)}>
              {label}
            </a>
          ))}
        </nav>
        <span className={`api ${api}`}>API {api}</span>
      </header>
      <main>
        {api === "down" && (
          <div className="notice error">
            Cannot reach the API. Start it with <code>cd backend &amp;&amp; flask --app wsgi run --port 8000</code>.
          </div>
        )}
        {tab === "risk" && <RiskTable key={version} onOpen={(c) => goTo("borrowers", c)} goTo={goTo} />}
        {tab === "borrowers" && (
          <BorrowerView key={version} code={code} open={(c) => goTo("borrowers", c)} back={() => goTo("borrowers")} />
        )}
        {tab === "models" && <ModelsView key={version} />}
        {tab === "pipeline" && <PipelineView onChanged={() => setVersion((v) => v + 1)} />}
      </main>
    </>
  );
}
