// Small SVG/CSS charts. Risk colours follow the band, never decoration.
export const BAND_COLOR = { Critical: "#c0392b", High: "#e08a3c", Medium: "#d9b53a", Low: "#4caf78", "In default": "#5b2a86" };

import { count, share } from "../format.js";

// One horizontal bar split by risk level, with a legend below. items: [{band, weight_pct}]
export function StackBar({ items }) {
  const total = items.reduce((a, i) => a + i.weight_pct, 0) || 1;
  return (
    <div>
      <div className="stack" role="img" aria-label="Exposure by risk level">
        {items.filter((i) => i.weight_pct > 0).map((i) => (
          <div key={i.band} style={{ width: `${(i.weight_pct / total) * 100}%`, background: BAND_COLOR[i.band] }}
               title={`${i.band}: ${share(i.weight_pct)} of fund (${count(i.count)} issuers)`} />
        ))}
      </div>
      <ul className="legend">
        {items.map((i) => (
          <li key={i.band}>
            <span className="dot" style={{ background: BAND_COLOR[i.band] }} />
            <strong>{i.band}</strong> {share(i.weight_pct)} <span className="muted">· {i.count} issuer{i.count === 1 ? "" : "s"}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

// Line over time with the last value labelled. points: [{label, value}] (null values are skipped).
export function Trend({ points, fmt = (v) => v.toFixed(1), color = "#2457d6" }) {
  const pts = points.filter((p) => p.value != null);
  if (pts.length < 2) return <p className="muted small">Not enough history.</p>;
  const W = 260, H = 70, P = 6, T = 20;
  const vals = pts.map((p) => p.value);
  const lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || 1;
  const x = (i) => P + (i / (pts.length - 1)) * (W - 2 * P);
  const y = (v) => H - P - ((v - lo) / span) * (H - P - T);
  const d = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
  const last = pts[pts.length - 1];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="trend" role="img">
      <path d={d} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" />
      {pts.map((p, i) => (
        <circle key={p.label} cx={x(i)} cy={y(p.value)} r={i === pts.length - 1 ? 4 : 2.5} fill={color} stroke="#fff" strokeWidth="1.5">
          <title>{`${p.label}: ${fmt(p.value)}`}</title>
        </circle>
      ))}
      <text x={W - P} y={y(last.value) - 8} textAnchor="end" className="trend-label">{fmt(last.value)}</text>
    </svg>
  );
}
