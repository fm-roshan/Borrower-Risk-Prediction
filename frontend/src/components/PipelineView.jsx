// Run the pipeline steps, see data counts and the history of runs.
import { useState } from "react";
import { fetchRuns, fetchSnapshotSummary, runPipeline, scoreAll } from "../api/client.js";
import { Card, Kpi, Notice, useLoad, when } from "./ui.jsx";
import { count, date } from "../format.js";

const STEPS = [
  ["snapshots", "1. Snapshots + labels", "Month-end point-in-time snapshots with the default_3m label."],
  ["features", "2. Features + scorecard", "23 features per snapshot (leakage-checked) and the expert scorecard."],
  ["train", "3. Train models", "Logistic Regression, XGBoost, Random Forest, LightGBM and CatBoost, calibrated and compared; picks the champion. Replaces the current model and can change every score."],
  ["score", "4. Score borrowers", "Score every active borrower with the champion; stores a ranked run."],
];

function summarize(run) {
  const s = run.stats || {};
  if (run.pipeline === "snapshots") return `${s.snapshots ?? "?"} snapshots · ${s.positive ?? 0} defaults`;
  if (run.pipeline === "features") return `${s.snapshots} snapshots · ${s.features} features · leakage mismatches ${s.leakage_check?.mismatches}`;
  if (run.pipeline === "train") return `champion ${s.champion}`;
  if (run.pipeline === "score") return `${s.borrowers_scored} borrowers · run ${s.scoring_run_id}`;
  return "";
}

export default function PipelineView({ onChanged }) {
  const summary = useLoad(fetchSnapshotSummary);
  const runs = useLoad(fetchRuns);
  const [busy, setBusy] = useState(null);
  const [message, setMessage] = useState(null);

  const run = async (step) => {
    setBusy(step);
    setMessage(null);
    try {
      const out = step === "score-all" ? await scoreAll() : await runPipeline(step);
      const failed = out.status === "failed" || (out.runs || []).find((r) => r.status === "failed");
      const bad = out.error || (out.runs || []).find((r) => r.error)?.error;
      setMessage(failed || out.error ? { kind: "error", text: bad || "Run failed." } : { kind: "ok", text: `${step} finished.` });
    } catch (e) {
      setMessage({ kind: "error", text: e.message });
    }
    setBusy(null);
    summary.reload();
    runs.reload();
    onChanged?.();
  };

  const s = summary.data;
  return (
    <>
      <Card
        title="Run the pipeline"
        action={
          <button className="primary" disabled={!!busy} onClick={() => run("run-all")}>
            {busy === "run-all" ? "Running…" : "Run everything"}
          </button>
        }
      >
        <p className="muted">
          Steps run inline and take a few seconds. "Run everything" runs all four in order and stops at the first failure.
        </p>
        <div className="steps">
          {STEPS.map(([step, title, text]) => (
            <div key={step} className="step">
              <strong>{title}</strong>
              <p className="muted small">{text}</p>
              <button disabled={!!busy} onClick={() => run(step)}>
                {busy === step ? "Running…" : "Run"}
              </button>
            </div>
          ))}
        </div>
        {message && <Notice kind={message.kind === "ok" ? "ok" : "error"}>{message.text}</Notice>}
      </Card>

      {s && (
        <div className="kpis">
          <Kpi label="Snapshots" value={count(s.total)} hint={`${date(s.first_as_of_date)} → ${date(s.last_as_of_date)}`} />
          <Kpi label="Borrowers" value={count(s.borrowers)} />
          <Kpi label="Defaults (active)" value={count(s.positive_active)} hint={`${count(s.negative_active)} non-defaults`} />
          <Kpi label="Already in default" value={count(s.already_in_default)} hint="kept, not trained on" />
          <Kpi label="Unlabelled" value={count(s.unlabelled)} hint="3-month window not over" />
        </div>
      )}

      <Card title="Run history">
        {runs.error ? (
          <Notice kind="error">{runs.error}</Notice>
        ) : (
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Step</th>
                <th>Status</th>
                <th>Started</th>
                <th>Result</th>
              </tr>
            </thead>
            <tbody>
              {(runs.data || []).map((r) => (
                <tr key={r.id}>
                  <td>{r.id}</td>
                  <td>{r.pipeline}</td>
                  <td>
                    <span className={`status ${r.status}`}>{r.status}</span>
                  </td>
                  <td>{when(r.started_at)}</td>
                  <td className="small">{r.error ? <span className="err">{r.error}</span> : summarize(r)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
