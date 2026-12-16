// Trained models, the champion, and how each compares with the expert scorecard.
import { fetchModels } from "../api/client.js";
import { Bar, Card, Notice, num, useLoad, when } from "./ui.jsx";

const METRICS = [
  ["roc_auc", "ROC-AUC", "How well the score ranks defaulters above non-defaulters (0.5 = coin flip, 1 = perfect)."],
  ["pr_auc", "PR-AUC", "Precision across recall levels. Stricter than ROC-AUC when defaults are rare."],
  ["ks", "KS", "Largest gap between the score distributions of defaulters and non-defaulters."],
  ["top_decile_capture", "Top-10% capture", "Share of all defaults found in the riskiest 10% of rows."],
  ["brier", "Brier", "Probability error (lower is better). Not meaningful for the 0-100 scorecard."],
];

export default function ModelsView() {
  const { data, error, loading } = useLoad(fetchModels);
  if (error) return <Notice kind="error">{error}</Notice>;
  if (loading && !data) return <p className="muted">Loading…</p>;
  if (!data.length) return <Notice>No models yet. Run the training step in the Pipeline section.</Notice>;

  const champion = data.find((m) => m.is_champion);
  const latest = data.filter((m) => m.created_at === champion?.created_at);
  const baseline = champion?.scorecard_baseline;
  const rows = [
    ...(baseline ? [{ label: "Expert scorecard (baseline)", valid: baseline.valid, test: baseline.test, base: true }] : []),
    ...latest.map((m) => ({ label: m.label, valid: m.valid_metrics, test: m.test_metrics, champ: m.is_champion })),
  ];

  return (
    <>
      {champion && (
        <Card title="Champion model">
          <div className="champ">
            <div>
              <span className="big">{champion.label}</span>
              <div className="muted">
                {champion.algorithm} · {champion.calibration_method} calibration · features {champion.feature_version}
              </div>
              <div className="muted small">trained {when(champion.created_at)}</div>
            </div>
            <div className="muted small">
              Chosen as the model with the best validation PR-AUC. Predictions use this model until another training run
              replaces it.
            </div>
          </div>
        </Card>
      )}
      <Card title="Latest training run vs the scorecard">
        <table>
          <thead>
            <tr>
              <th>Model</th>
              {METRICS.map(([k, l, tip]) => (
                <th key={k} title={tip}>
                  {l} <span className="muted small">valid / test</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.label} className={r.champ ? "champ-row" : ""}>
                <td>
                  <strong>{r.label}</strong> {r.champ && <span className="band Low">champion</span>}
                </td>
                {METRICS.map(([k]) => (
                  <td key={k}>
                    {r.base && k === "brier" ? (
                      "n/a"
                    ) : (
                      <>
                        {num(r.valid?.[k], 3)} / {num(r.test?.[k], 3)}
                      </>
                    )}
                    {k !== "brier" && r.test?.[k] != null && <Bar value={r.test[k]} tone="Medium" />}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <Notice kind="warn">
          The sample data is synthetic and has only {baseline?.test?.positives ?? "a few"} defaults in the test split, so
          these metrics show the pipeline works, not real-world accuracy. Differences between models are mostly noise.
        </Notice>
      </Card>
      <Card title={`All trained versions (${data.length})`}>
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th>Algorithm</th>
              <th>Calibration</th>
              <th>Valid PR-AUC</th>
              <th>Test PR-AUC</th>
              <th>Trained</th>
              <th>Champion</th>
            </tr>
          </thead>
          <tbody>
            {data.map((m) => (
              <tr key={m.id}>
                <td>{m.label}</td>
                <td>{m.algorithm}</td>
                <td>{m.calibration_method}</td>
                <td>{num(m.valid_metrics?.pr_auc, 3)}</td>
                <td>{num(m.test_metrics?.pr_auc, 3)}</td>
                <td>{when(m.created_at)}</td>
                <td>{m.is_champion ? "✓" : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </>
  );
}
