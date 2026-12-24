// Ranked borrower risk table: rank, borrower, default probability, risk level and main reasons.
import { useMemo, useState } from "react";
import { fetchRankedBorrowers } from "../api/client.js";
import AddBorrowers from "./AddBorrowers.jsx";
import { count as fmtCount, date } from "../format.js";
import { Band, Bar, Card, Kpi, Notice, pct, useLoad } from "./ui.jsx";

const BANDS = ["All", "Critical", "High", "Medium", "Low"];

export default function RiskTable({ onOpen }) {
  const [reload, setReload] = useState(0);
  const { data, error, loading } = useLoad(() => fetchRankedBorrowers({ limit: 1000 }), [reload]);
  const [adding, setAdding] = useState(false);
  const [band, setBand] = useState("All");
  const [query, setQuery] = useState("");
  const [sector, setSector] = useState("All");

  const items = data?.items ?? [];
  const sectors = useMemo(() => ["All", ...new Set(items.map((i) => i.sector).filter(Boolean))].sort(), [items]);
  const shown = items.filter(
    (i) =>
      (band === "All" || i.risk_band === band) &&
      (sector === "All" || i.sector === sector) &&
      `${i.borrower} ${i.borrower_code}`.toLowerCase().includes(query.toLowerCase()),
  );
  const count = (b) => items.filter((i) => i.risk_band === b).length;
  const maxPd = Math.max(0.0001, ...items.map((i) => i.pd_3m));

  if (error) return <Notice kind="error">Could not load the risk ranking. Please try again later.</Notice>;
  if (loading && !data) return <p className="muted">Loading…</p>;
  if (!items.length)
    return <Notice>No risk assessments are available yet.</Notice>;

  return (
    <>
      <div className="kpis">
        <Kpi label="Borrowers scored" value={fmtCount(data.count)} hint={`as of ${date(data.as_of_date)}`} />
        <Kpi label="Critical" value={count("Critical")} hint="30% or more" />
        <Kpi label="High" value={count("High")} hint="10% to 30%" />
        <Kpi label="Medium" value={count("Medium")} hint="2% to 10%" />
        <Kpi label="Highest probability" value={pct(items[0].pd_3m)} hint={items[0].borrower} />
      </div>
      <Card title="Add borrowers">
        {adding ? (
          <>
            <AddBorrowers compact open={onOpen} onSaved={() => setReload((n) => n + 1)} />
            <button onClick={() => setAdding(false)}>Hide</button>
          </>
        ) : (
          <button className="primary" onClick={() => setAdding(true)}>+ Add borrowers from Excel</button>
        )}
      </Card>
      <Card title="Borrowers ranked by 3-month default risk">
        <div className="toolbar">
          <div className="seg">
            {BANDS.map((b) => (
              <button key={b} className={b === band ? "active" : ""} onClick={() => setBand(b)}>
                {b}
              </button>
            ))}
          </div>
          <select value={sector} onChange={(e) => setSector(e.target.value)}>
            {sectors.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <input placeholder="Search borrower…" value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Borrower</th>
              <th>Sector</th>
              <th>Default probability</th>
              <th>Risk level</th>
              <th>Main reasons</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.borrower_code} className={`clickable${r.is_new ? " is-new" : ""}`} onClick={() => onOpen(r.borrower_code)}>
                <td>{r.is_new && <span className="new-tag">NEW</span>}{r.rank}</td>
                <td>
                  <strong>{r.borrower}</strong>
                  <span className="code">{r.borrower_code}</span>
                </td>
                <td>{r.sector}</td>
                <td className="pdcell">
                  {pct(r.pd_3m)}
                  <Bar value={r.pd_3m} max={maxPd} tone={r.risk_band} />
                </td>
                <td>
                  <Band band={r.risk_band} />
                </td>
                <td>
                  <ol className="reasons">
                    {r.top_reasons.map((t) => (
                      <li key={t}>{t}</li>
                    ))}
                  </ol>
                </td>
              </tr>
            ))}
            {!shown.length && (
              <tr>
                <td colSpan="6" className="muted">
                  No borrowers match these filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
        <p className="muted small">
          Borrowers already in default are not included. Click a row for details.
        </p>
      </Card>
    </>
  );
}
