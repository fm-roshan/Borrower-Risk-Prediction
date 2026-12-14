// Borrower list, detail (latest prediction, reasons, history) and an on-demand "score now" tool.
import { useState } from "react";
import { fetchBorrower, fetchBorrowers, scoreBorrower } from "../api/client.js";
import { Band, Bar, Card, Notice, num, pct, useLoad } from "./ui.jsx";

function Reasons({ reasons }) {
  if (!reasons?.length) return <p className="muted">Nothing pushes this borrower's risk up.</p>;
  const max = Math.max(...reasons.map((r) => r.shap));
  return (
    <ul className="shap">
      {reasons.map((r) => (
        <li key={r.feature}>
          <div>{r.text}</div>
          <Bar value={r.shap} max={max} tone="Critical" />
        </li>
      ))}
    </ul>
  );
}

function ScoreNow({ code }) {
  const [asOf, setAsOf] = useState("");
  const [state, setState] = useState({ busy: false, result: null, error: null });
  const run = async () => {
    setState({ busy: true, result: null, error: null });
    try {
      setState({ busy: false, result: await scoreBorrower(code, asOf), error: null });
    } catch (e) {
      setState({ busy: false, result: null, error: e.message });
    }
  };
  const { busy, result, error } = state;
  return (
    <Card title="Score now" action={<span className="muted small">POST /api/scoring/score · not stored</span>}>
      <div className="toolbar">
        <label className="muted">
          As of date (optional){" "}
          <input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} />
        </label>
        <button className="primary" onClick={run} disabled={busy}>
          {busy ? "Scoring…" : "Score"}
        </button>
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {result && (
        <div className="result">
          <div>
            <span className="big">{pct(result.pd_3m)}</span> <Band band={result.risk_band} />
            <div className="muted small">
              snapshot {result.as_of_date} · scorecard {num(result.scorecard_score, 1)} ({result.scorecard_band}) ·{" "}
              {result.model_version}
            </div>
          </div>
          <Reasons reasons={result.top_reasons} />
        </div>
      )}
    </Card>
  );
}

function Detail({ code, back }) {
  const { data: b, error, loading } = useLoad(() => fetchBorrower(code), [code]);
  if (error) return <Notice kind="error">{error}</Notice>;
  if (loading || !b) return <p className="muted">Loading…</p>;
  const p = b.latest_prediction;
  return (
    <>
      <p>
        <a onClick={back}>← All borrowers</a>
      </p>
      <h2 className="title">
        {b.name} <span className="code">{b.borrower_code}</span>
      </h2>
      <p className="muted">
        {b.sector} · {b.is_lender ? "Lender (bank/NBFC)" : "Non-lender"} · status {b.status}
      </p>
      <div className="grid2">
        <Card title="Latest prediction">
          {p ? (
            <>
              <div>
                <span className="big">{pct(p.pd_3m)}</span> <Band band={p.risk_band} />
              </div>
              <p className="muted small">
                rank #{p.rank} · scorecard {num(p.scorecard_score, 1)} · as of {p.as_of_date} · {p.model_version}
              </p>
              <h3>Why (top reasons)</h3>
              <Reasons reasons={p.top_reasons} />
            </>
          ) : (
            <p className="muted">
              Not in the latest scoring run{b.status !== "active" ? " (already in default)" : ""}. Use "Score now" to
              score the latest snapshot.
            </p>
          )}
        </Card>
        <ScoreNow code={code} />
      </div>
      <Card title="Prediction history">
        {b.history.length ? (
          <table>
            <thead>
              <tr>
                <th>Scoring run</th>
                <th>As of</th>
                <th>PD (3m)</th>
                <th>Band</th>
                <th>Rank</th>
                <th>Model</th>
              </tr>
            </thead>
            <tbody>
              {b.history.map((h) => (
                <tr key={h.scoring_run_id}>
                  <td>{h.scoring_run_id}</td>
                  <td>{h.as_of_date}</td>
                  <td>{pct(h.pd_3m)}</td>
                  <td>
                    <Band band={h.risk_band} />
                  </td>
                  <td>{h.rank}</td>
                  <td>{h.model_version}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="muted">No stored predictions for this borrower.</p>
        )}
      </Card>
    </>
  );
}

export default function BorrowerView({ code, open, back }) {
  const { data, error, loading } = useLoad(fetchBorrowers);
  const [query, setQuery] = useState("");
  if (code) return <Detail code={code} back={back} />;
  if (error) return <Notice kind="error">{error}</Notice>;
  if (loading && !data) return <p className="muted">Loading…</p>;
  const rows = data.filter((b) => `${b.name} ${b.borrower_code} ${b.sector}`.toLowerCase().includes(query.toLowerCase()));
  return (
    <Card title={`Borrowers (${data.length})`}>
      <div className="toolbar">
        <input placeholder="Search name, code or sector…" value={query} onChange={(e) => setQuery(e.target.value)} />
      </div>
      <table>
        <thead>
          <tr>
            <th>Code</th>
            <th>Name</th>
            <th>Sector</th>
            <th>Type</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((b) => (
            <tr key={b.borrower_code} className="clickable" onClick={() => open(b.borrower_code)}>
              <td>{b.borrower_code}</td>
              <td>
                <strong>{b.name}</strong>
              </td>
              <td>{b.sector}</td>
              <td>{b.is_lender ? "Lender" : "Corporate"}</td>
              <td>{b.status}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}
