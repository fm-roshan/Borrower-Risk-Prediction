import { useEffect, useState } from "react";
import { metric, probability } from "../format.js";

export const pct = probability; // default probability, e.g. 0.0459 -> 4.59%
export const num = metric;
export const when = (iso) => (iso ? new Date(iso + (iso.endsWith("Z") ? "" : "Z")).toLocaleString() : "–");

export const Band = ({ band }) => <span className={`band ${band}`}>{band}</span>;

export function Card({ title, children, action }) {
  return (
    <section className="card">
      {(title || action) && (
        <header>
          <h2>{title}</h2>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export const Kpi = ({ label, value, hint }) => (
  <div className="kpi">
    <div className="kpi-value">{value}</div>
    <div className="kpi-label">{label}</div>
    {hint && <div className="kpi-hint">{hint}</div>}
  </div>
);

export function Notice({ kind = "info", children }) {
  return <div className={`notice ${kind}`}>{children}</div>;
}

// Loads data once (and again when `deps` change); returns {data, error, loading, reload}.
export function useLoad(fn, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    setState((s) => ({ ...s, loading: true }));
    fn()
      .then((data) => live && setState({ data, error: null, loading: false }))
      .catch((error) => live && setState({ data: null, error: error.message, loading: false }));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  return { ...state, reload: () => setTick((t) => t + 1) };
}

// Horizontal bar for a 0..max value.
export const Bar = ({ value, max = 1, tone = "" }) => (
  <div className="bar">
    <div className={`bar-fill ${tone}`} style={{ width: `${Math.max(0, Math.min(1, value / max)) * 100}%` }} />
  </div>
);
