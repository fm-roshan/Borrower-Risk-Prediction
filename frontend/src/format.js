// One place that decides how every number and date is shown, by the kind of value it is.
//   amount       money, stored in USD millions: "$1,971.00 M", or "$12.61 B" from 1,000 up
//   multiple     a ratio shown as "3.4x" (debt / EBITDA, interest coverage)
//   percent      a value already in percent points (EBITDA margin 18.2 -> "18.2%")
//   probability  a fraction between 0 and 1 (0.0459 -> "4.59%")
//   share        a weight in percent points of a fund ("12.3%")
//   count        a whole number with digit grouping
//   metric       a model quality score, 3 decimals
//   date         an ISO date -> "30 Sep 2026"
const IN = "en-IN";
const dash = "–";
const ok = (v) => v != null && v !== "" && Number.isFinite(Number(v));

// Reported amounts are stored in USD millions: show "$1,971.00 M", and "$12.61 B" from 1,000 million up.
const two = (n) => n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const amount = (v) => {
  if (!ok(v)) return dash;
  const n = Number(v);
  const sign = n < 0 ? "-" : "";
  return Math.abs(n) >= 1000 ? `${sign}$${two(Math.abs(n) / 1000)} B` : `${sign}$${two(Math.abs(n))} M`;
};
export const multiple = (v, d = 1) => (!ok(v) ? dash : `${Number(v).toFixed(d)}x`);
export const percent = (v, d = 1) => (!ok(v) ? dash : `${Number(v).toFixed(d)}%`);
export const signedPercent = (v, d = 1) => (!ok(v) ? dash : `${v > 0 ? "+" : ""}${Number(v).toFixed(d)}%`);
export const probability = (v, d = 2) => (!ok(v) ? dash : `${(v * 100).toFixed(d)}%`);
export const share = (v) => percent(v, 1);
export const count = (v) => (!ok(v) ? dash : Number(v).toLocaleString(IN, { maximumFractionDigits: 0 }));
export const metric = (v, d = 3) => (!ok(v) ? dash : Number(v).toFixed(d));
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const date = (iso) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? "");
  return m ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}` : dash;
};

// field name -> how to show it (used by the borrower page tiles and table)
export const FIELD = {
  debt_to_ebitda: multiple, interest_coverage: multiple,
  ebitda_margin_pct: percent, revenue_growth_yoy_pct: percent, cfo_to_ebitda_pct: (v) => percent(v, 0),
  gross_npa_pct: percent, capital_adequacy_pct: percent, st_wholesale_funding_pct: (v) => percent(v, 0),
  pd_3m: probability, weight_pct: share,
};
export const fmtField = (field, v) => (FIELD[field] ?? amount)(v); // anything not listed is a reported amount
