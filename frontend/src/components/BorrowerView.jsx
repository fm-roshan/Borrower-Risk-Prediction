// One borrower: how risky it is and why, how its finances are trending, rating and event history, and which funds hold it.
import { fetchBorrower } from "../api/client.js";
import { Band, Bar, Card, Notice, pct, useLoad } from "./ui.jsx";
import { Trend } from "./charts.jsx";

// label, field, unit formatter, whether a higher value means more risk, lender-only
const METRICS = [
  ["Debt / EBITDA", "debt_to_ebitda", (v) => `${v.toFixed(1)}x`, true, false],
  ["Interest coverage", "interest_coverage", (v) => `${v.toFixed(1)}x`, false, false],
  ["EBITDA margin", "ebitda_margin_pct", (v) => `${v.toFixed(1)}%`, false, false],
  ["Revenue growth (yoy)", "revenue_growth_yoy_pct", (v) => `${v.toFixed(1)}%`, false, false],
  ["Cash flow / EBITDA", "cfo_to_ebitda_pct", (v) => `${v.toFixed(0)}%`, false, false],
  ["Gross NPA", "gross_npa_pct", (v) => `${v.toFixed(1)}%`, true, true],
  ["Capital adequacy", "capital_adequacy_pct", (v) => `${v.toFixed(1)}%`, false, true],
  ["Short-term wholesale funding", "st_wholesale_funding_pct", (v) => `${v.toFixed(0)}%`, true, true],
];
// Reported figures (amounts as filed): label, field, higher is riskier, lender-only
const amt = (v) => Math.round(v).toLocaleString();
const FIGURES = [
  ["Revenue (quarter)", "revenue", amt, false, false],
  ["EBITDA (quarter)", "ebitda", amt, false, false],
  ["Total debt", "total_debt", amt, true, false],
  ["Cash", "cash", amt, false, false],
  ["Gross advances", "gross_advances", amt, false, true],
  ["Gross NPA amount", "gross_npa_amount", amt, true, true],
];
const EVENTS = {
  payment_default: "Payment default", insolvency_filing: "Insolvency filing", auditor_resignation: "Auditor resigned",
  delayed_filing: "Delayed filing", legal_case: "Legal case", cfo_exit: "CFO exit", key_mgmt_exit: "Key management exit",
};
const q = (iso) => { const d = new Date(iso); return `Q${Math.floor(d.getUTCMonth() / 3) + 1} ${String(d.getUTCFullYear()).slice(2)}`; };

function Tile({ metric, rows }) {
  const [label, field, fmt, higherWorse] = metric;
  const pts = rows.map((r) => ({ label: q(r.period_end_date), value: r[field] }));
  const have = pts.filter((p) => p.value != null);
  if (have.length < 2) return null;
  const change = have[have.length - 1].value - have[0].value;
  const worse = higherWorse ? change > 0 : change < 0;
  const flat = Math.abs(change) < 1e-9;
  return (
    <div className="tile">
      <div className="tile-head">
        <span>{label}</span>
        {!flat && <span className={worse ? "trend-bad" : "trend-good"}>{`${change > 0 ? "▲" : "▼"} ${worse ? "Weakening" : "Improving"}`}</span>}
      </div>
      <Trend points={pts} fmt={fmt} color={worse ? "#c0392b" : "#2a8a5a"} />
      <div className="muted small">{q(rows[0].period_end_date)} → {q(rows[rows.length - 1].period_end_date)}</div>
    </div>
  );
}

export default function BorrowerView({ code, back }) {
  const { data: b, error, loading } = useLoad(() => fetchBorrower(code), [code]);
  if (error) return <Notice kind="error">Could not load this borrower. Please try again later.</Notice>;
  if (loading || !b) return <p className="muted">Loading…</p>;
  const p = b.latest_prediction, pr = b.profile;
  const tiles = METRICS.filter((m) => (b.is_lender ? true : !m[4])).map((m) => <Tile key={m[1]} metric={m} rows={pr.financials} />).filter(Boolean);
  const figures = FIGURES.filter((m) => (b.is_lender ? true : !m[4])).map((m) => <Tile key={m[1]} metric={m} rows={pr.financials} />).filter(Boolean);
  const maxReason = p ? Math.max(...(p.top_reasons ?? []).map((r) => r.shap), 0.0001) : 1;

  return (
    <>
      <p><a onClick={back}>← Back</a></p>
      <h2 className="title">{b.name}</h2>
      <p className="muted">
        {b.sector} · {b.is_lender ? "Bank / NBFC" : "Corporate"} · Rating {pr.rating ?? "n/a"}
        {pr.rating_outlook ? ` (${pr.rating_outlook} outlook)` : ""} · {b.status === "active" ? "Active" : "In default"}
      </p>

      <div className="grid2">
        <Card title="Default risk, next 3 months">
          {p ? (
            <>
              <div><span className="big">{pct(p.pd_3m)}</span> <Band band={p.risk_band} /></div>
              <p className="muted">
                Ranked <strong>#{p.rank}</strong> of {pr.universe_size} borrowers by risk
                {pr.sector_avg_pd != null && <> · peers in {b.sector} average {pct(pr.sector_avg_pd)}</>}.
              </p>
              <h3>What is driving this</h3>
              <ul className="shap">
                {(p.top_reasons ?? []).map((r) => (
                  <li key={r.feature}><div>{r.text}</div><Bar value={r.shap} max={maxReason} /></li>
                ))}
              </ul>
            </>
          ) : (
            <p className="muted">{b.status !== "active" ? "This borrower is already in default, so no forecast is made." : "No assessment is available yet."}</p>
          )}
        </Card>

        <Card title="Held in your funds">
          {pr.held_in.length ? (
            <table className="plain">
              <thead><tr><th>Fund</th><th className="num">Share of fund</th></tr></thead>
              <tbody>{pr.held_in.map((h) => (
                <tr key={h.fund_id}><td>{h.fund}</td><td className="num">{h.weight_pct.toFixed(1)}%</td></tr>
              ))}</tbody>
            </table>
          ) : <p className="muted">Not held in any fund.</p>}
          <h3>Rating history</h3>
          {pr.rating_history.length ? (
            <table className="plain">
              <thead><tr><th>Date</th><th>Rating</th><th>Outlook</th><th>Action</th></tr></thead>
              <tbody>{pr.rating_history.map((r) => (
                <tr key={r.date + r.agency}><td>{r.date}</td><td><strong>{r.rating}</strong></td><td>{r.outlook ?? "–"}</td><td>{r.action ?? "–"}</td></tr>
              ))}</tbody>
            </table>
          ) : <p className="muted">No rating actions on record.</p>}
        </Card>
      </div>

      <Card title="Reported figures (amounts as filed)">
        {figures.length ? <div className="tiles">{figures}</div> : <p className="muted">Not enough financial history yet.</p>}
      </Card>

      <Card title="Financial ratios, calculated from the figures above">
        {tiles.length ? <div className="tiles">{tiles}</div> : <p className="muted">Not enough financial history yet.</p>}
        <p className="muted small">Debt / EBITDA and interest coverage use the last four quarters; revenue growth compares with the same quarter a year earlier.</p>
      </Card>

      <Card title="Recent events">
        {pr.events.length ? (
          <table>
            <thead><tr><th>Date</th><th>Event</th><th>Severity</th><th>Details</th></tr></thead>
            <tbody>{pr.events.map((e, i) => (
              <tr key={i}><td>{e.date}</td><td>{EVENTS[e.type] ?? e.type}</td><td>{e.severity ?? "–"}</td><td className="small">{e.description && e.description.toLowerCase().replace(/[_ ]/g, "") !== e.type.replace(/_/g, "") && !/^(cfo exit|legal case|key mgmt exit)$/i.test(e.description) ? e.description : ""}</td></tr>
            ))}</tbody>
          </table>
        ) : <p className="muted">No events recorded.</p>}
      </Card>
    </>
  );
}
