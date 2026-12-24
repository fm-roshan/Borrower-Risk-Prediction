// Fund manager home: pick a fund, see how much of it is exposed to risky issuers and who drives that risk.
import { useEffect, useState } from "react";
import { fetchFund, fetchFunds } from "../api/client.js";
import { Band, Card, Kpi, Notice, pct, useLoad } from "./ui.jsx";
import { StackBar } from "./charts.jsx";
import { count, date, share } from "../format.js";

const pct1 = share;

function Sectors({ items }) {
  const max = Math.max(...items.map((s) => s.weight_pct), 1);
  return (
    <table className="plain">
      <thead>
        <tr><th>Sector</th><th colSpan="2">Share of fund</th><th>Avg. default prob.</th></tr>
      </thead>
      <tbody>
        {items.map((s) => (
          <tr key={s.sector}>
            <td>{s.sector}</td>
            <td className="barcell"><div className="bar"><div className="bar-fill" style={{ width: `${(s.weight_pct / max) * 100}%` }} /></div></td>
            <td className="num">{pct1(s.weight_pct)}</td>
            <td className="num">{pct(s.avg_pd)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function Portfolio({ open, initial }) {
  const funds = useLoad(fetchFunds);
  const [fundId, setFundId] = useState(Number(initial) || null);
  useEffect(() => {
    if (funds.data?.length && fundId == null) setFundId(funds.data[0].id);
  }, [funds.data, fundId]);
  const fund = useLoad(() => (fundId ? fetchFund(fundId) : Promise.resolve(null)), [fundId]);

  if (funds.error) return <Notice kind="error">Could not load the portfolio. Please try again later.</Notice>;
  if (funds.loading && !funds.data) return <p className="muted">Loading…</p>;
  if (!funds.data?.length) return <Notice>No funds are set up yet.</Notice>;
  const d = fund.data;

  return (
    <>
      <div className="toolbar between">
        <div className="seg">
          {funds.data.map((f) => (
            <button key={f.id} className={f.id === fundId ? "active" : ""} onClick={() => { setFundId(f.id); history.replaceState(null, "", `#/portfolio/${f.id}`); }}>{f.name.replace("Sample ", "")}</button>
          ))}
        </div>
        {d && <span className="muted small">Holdings as of {date(d.as_of_date)} · risk assessed as of {date(d.risk_as_of_date)}</span>}
      </div>

      {!d ? <p className="muted">Loading…</p> : (
        <>
          <div className="kpis">
            <Kpi label="Portfolio default probability" value={pct(d.summary.weighted_pd)} hint="next 3 months, weighted by holding size" />
            <Kpi label="Exposure to High / Critical risk" value={pct1(d.summary.high_critical_pct)} hint="of fund value" />
            <Kpi label="Issuers on watchlist" value={count(d.summary.watchlist_count)} hint={`of ${count(d.summary.issuers)} held (Medium risk or worse)`} />
            <Kpi label="Already in default" value={pct1(d.summary.in_default_pct)} hint="of fund value" />
          </div>

          <div className="grid2">
            <Card title="Where the fund's money sits, by risk level"><StackBar items={d.by_band} /></Card>
            <Card title="Exposure by sector"><Sectors items={d.by_sector} /></Card>
          </div>

          <Card title="Holdings ranked by contribution to portfolio risk">
            <table>
              <thead>
                <tr>
                  <th>Issuer</th><th>Sector</th><th>Rating</th><th className="num">Share of fund</th>
                  <th className="num">Default prob. (3m)</th><th>Risk level</th><th>Main reason</th>
                </tr>
              </thead>
              <tbody>
                {d.holdings.map((h) => (
                  <tr key={h.borrower_code} className="clickable" onClick={() => open(h.borrower_code)}>
                    <td><strong>{h.borrower}</strong></td>
                    <td>{h.sector}</td>
                    <td>{h.rating ?? "–"}</td>
                    <td className="num">{pct1(h.weight_pct)}</td>
                    <td className="num">{pct(h.pd_3m)}</td>
                    <td>{h.risk_band ? <Band band={h.risk_band} /> : <span className="band Critical">In default</span>}</td>
                    <td className="small">{h.top_reasons[0] ?? "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="muted small">
              Sorted by share of fund × default probability, so the issuers that matter most to the fund come first. Click an issuer for the detail behind its score.
            </p>
          </Card>
        </>
      )}
    </>
  );
}
