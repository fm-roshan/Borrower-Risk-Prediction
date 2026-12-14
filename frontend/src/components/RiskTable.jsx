// Ranked borrower risk table: rank, borrower, PD (3m), band, scorecard score, top 3 reasons, model version.
import { useMemo, useState } from "react";
import { fetchRankedBorrowers } from "../api/client.js";
import { Band, Bar, Card, Kpi, Notice, num, pct, useLoad } from "./ui.jsx";

const BANDS = ["All", "Critical", "High", "Medium", "Low"];

export default function RiskTable({ onOpen, goTo }) {
  const { data, error, loading } = useLoad(() => fetchRankedBorrowers({ limit: 1000 }));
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

  if (error) return <Notice kind="error">Could not load the risk table: {error}</Notice>;
  if (loading && !data) return <p className="muted">Loading…</p>;
  if (!items.length)
    return (
      <Notice>
        No predictions yet. Open the <a onClick={() => goTo("pipeline")}>Pipeline</a> tab and run everything.
      </Notice>
    );

  return (
    <>
      <div className="kpis">
        <Kpi label="Borrowers scored" value={data.count} hint={`as of ${data.as_of_date}`} />
        <Kpi label="Critical" value={count("Critical")} hint="PD ≥ 30%" />
        <Kpi label="High" value={count("High")} hint="PD 10–30%" />
        <Kpi label="Medium" value={count("Medium")} hint="PD 2–10%" />
        <Kpi label="Highest PD" value={pct(items[0].pd_3m)} hint={items[0].borrower} />
      </div>
      <Card
        title="Ranked 3-month default risk"
        action={<span className="muted">run {data.scoring_run_id} · {items[0].model_version}</span>}
      >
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
              <th>PD (3m)</th>
              <th>Band</th>
              <th>Scorecard</th>
              <th>Top reasons</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.borrower_code} className="clickable" onClick={() => onOpen(r.borrower_code)}>
                <td>{r.rank}</td>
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
                <td>{num(r.scorecard_score, 1)}</td>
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
                <td colSpan="7" className="muted">
                  No borrowers match these filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
        <p className="muted small">
          Borrowers already in default are not scored. Click a row for the borrower's detail.
        </p>
      </Card>
    </>
  );
}
