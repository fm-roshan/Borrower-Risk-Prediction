// Upload new borrowers and their quarterly financials from the Excel template and see their risk straight away.
import { useRef, useState } from "react";
import { TEMPLATE_URL, uploadBorrowers } from "../api/client.js";
import { Band, Card, Notice, pct } from "./ui.jsx";

export default function AddBorrowers({ open, onSaved, compact = false }) {
  const input = useRef();
  const [state, setState] = useState({ busy: false, status: null, data: null });
  const send = async (file) => {
    if (!file) return;
    setState({ busy: true, status: null, data: null });
    try {
      const r = await uploadBorrowers(file);
      setState({ busy: false, ...r });
      if (r.status === 201) onSaved?.(r.data);
    } catch {
      setState({ busy: false, status: 0, data: { errors: [{ message: "Could not reach the server. Please try again." }] } });
    }
    input.current.value = "";
  };
  const { busy, status, data } = state;

  return (
    <>
      <Card title="Add borrowers">
        <ol className="steps-list">
          <li>Download the Excel template and fill in your borrowers, their quarterly financials, and (recommended) their ratings, market data and events.</li>
          <li>Upload it here. Each file is checked first; if anything is wrong nothing is saved and we tell you exactly which row to fix.</li>
          <li>Valid borrowers are assessed immediately.</li>
        </ol>
        <div className="toolbar">
          <a className="btn" href={TEMPLATE_URL}>Download template</a>
          <button className="primary" disabled={busy} onClick={() => input.current.click()}>{busy ? "Uploading and assessing…" : "Upload filled template"}</button>
          <input ref={input} type="file" accept=".xlsx" hidden onChange={(e) => send(e.target.files[0])} />
        </div>
      </Card>

      {data?.errors?.length > 0 && (
        <Card title={`Nothing was saved: ${data.errors.length} problem${data.errors.length === 1 ? "" : "s"} to fix`}>
          <table>
            <thead><tr><th>Sheet</th><th>Row</th><th>Problem</th></tr></thead>
            <tbody>{data.errors.map((e, i) => <tr key={i}><td>{e.sheet}</td><td>{e.row ?? "–"}</td><td>{e.message}</td></tr>)}</tbody>
          </table>
        </Card>
      )}

      {status === 201 && (
        <>
          <Notice kind="ok">
            {compact && data.assessed?.length > 0 ? `${data.assessed.length} borrower(s) assessed and added to the ranking below, marked NEW. ` : ""}Saved {data.borrowers_created} new and {data.borrowers_updated} existing borrower(s), {data.financial_rows_created + data.financial_rows_updated} quarter(s) of financials, {data.ratings_saved ?? 0} rating(s), {data.market_rows_saved ?? 0} market row(s) and {data.events_saved ?? 0} event(s).
          </Notice>
          {data.warnings?.map((w) => <Notice key={w} kind="warn">{w}</Notice>)}
          {data.assessment_error && <Notice kind="error">Saved, but the risk assessment did not complete. Please try again.</Notice>}
          {!compact && data.assessed?.length > 0 && (
            <Card title="Risk assessment">
              <table>
                <thead><tr><th>Borrower</th><th>Default prob. (3m)</th><th>Risk level</th><th>Rank</th><th>Main reasons</th></tr></thead>
                <tbody>{data.assessed.map((a) => (
                  <tr key={a.borrower_code} className="clickable" onClick={() => open(a.borrower_code)}>
                    <td><strong>{a.borrower}</strong></td><td>{pct(a.pd_3m)}</td><td><Band band={a.risk_band} /></td><td>#{a.rank}</td>
                    <td><ol className="reasons">{a.top_reasons.map((t) => <li key={t}>{t}</li>)}</ol></td>
                  </tr>
                ))}</tbody>
              </table>
            </Card>
          )}
          {data.not_assessed?.length > 0 && <Notice kind="warn">Not assessed (no financials yet): {data.not_assessed.join(", ")}</Notice>}
        </>
      )}
    </>
  );
}
