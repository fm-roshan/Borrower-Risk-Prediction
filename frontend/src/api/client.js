// One function per backend endpoint. The Vite dev server proxies /api to Flask on :8000.
async function call(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    headers: options.body ? { "Content-Type": "application/json" } : undefined,
    ...options,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok && !data.status) throw new Error(data.error || `Request failed: ${res.status}`);
  return { ok: res.ok, status: res.status, data };
}
const get = async (path) => {
  const r = await call(path);
  if (!r.ok) throw new Error(r.data.error || `Request failed: ${r.status}`);
  return r.data;
};
const post = async (path, body) => {
  const r = await call(path, { method: "POST", body: body ?? {} });
  if (!r.ok && !r.data.runs && !r.data.status) throw new Error(r.data.error || `Request failed: ${r.status}`);
  return r.data;
};

export const health = () => get("/health");

// risk table and borrowers
export const fetchRankedBorrowers = (params = {}) => {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
  return get(`/risk/ranked${q ? `?${q}` : ""}`);
};
export const fetchBorrowers = () => get("/borrowers");
export const fetchBorrower = (code) => get(`/borrowers/${encodeURIComponent(code)}`);

// models
export const fetchModels = () => get("/models");
export const fetchChampion = () => get("/models/champion");

// scoring
export const scoreBorrower = (borrower, as_of_date) => post("/scoring/score", { borrower, ...(as_of_date ? { as_of_date } : {}) });
export const scoreAll = () => post("/scoring/score-all");

// pipeline
export const runPipeline = (step) => post(`/pipeline/${step}`); // run-all | snapshots | features | train | score
export const fetchRuns = () => get("/pipeline/runs");
export const fetchSnapshotSummary = () => get("/pipeline/snapshots/summary");
