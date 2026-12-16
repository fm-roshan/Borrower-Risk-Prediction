# Demo scenarios (B051 to B058)

Eight synthetic borrowers with different risk stories, added by
`python -m borrower_risk_ml.data.seed_demo_scenarios` (add `--replace` to rebuild them). Each has eight quarters
(Dec 2024 to Sep 2026) of reported figures, rating actions, a bond with market data, share price and promoter pledge,
events and a fund holding. Scores below are from the champion model (23 features, v3) on 30 Sep 2026.

| Code | Borrower | Sector | Story | Fund | PD (3m) | Level |
|---|---|---|---|---|---|---|
| B052 | Orvanta Realty Ltd | Real Estate | Liquidity crunch: debt 5x to 8x EBITDA, short-term debt 4.5x cash, rating BBB- to B-, auditor resigned, creditor demand notice | Credit Risk | 86.1% | Critical |
| B051 | Kestrel Steel Ltd | Steel | Leverage spiral: debt/EBITDA 4.5x to 9.5x, interest cover 1.1x, revenue -14%, rating A- to B+, late filings, CFO exit | Credit Risk | 63.9% | Critical |
| B053 | Lyvera Finance Ltd | NBFC | Asset quality: gross NPA 3% to 10.5%, capital 17% to 10.3%, ALM gap -16%, rating A- to BB+, MD exit | Credit Risk | 24.5% | High |
| B054 | Dravix Textiles Ltd | Textiles | Governance red flags: related-party revenue 8% to 28%, auditor and CFO resigned, promoter pledge 72% | Credit Risk | 14.9% | High |
| B057 | Aldessa Pharma Ltd | Pharma | Strong numbers, governance event: debt 2x EBITDA, but a legal case, qualified audit opinion and AA- to BBB downgrade | Short Duration | 3.9% | Medium |
| B055 | Tolmera Telecom Ltd | Telecom | Margin erosion: EBITDA margin 24% to 12%, debt/EBITDA 3x to 5x, A to BBB, falling share price | Corporate Bond | 6.4% | Medium |
| B056 | Quenvora Power Ltd | Power | Sector stress: leverage up modestly, one late filing, BBB+ to BB+, spreads widening | Credit Risk | 2.8% | Medium |
| B058 | Brenvik Small Finance Bank | Small Finance Bank | Rising NPA: 2.5% to 6.5%, capital 18% to 13%, A to BB+ | Corporate Bond | 3.8% | Medium |

Risk levels: Low under 2%, Medium 2-10%, High 10-30%, Critical 30% and above.

## Things to know

- **Retrain without them.** If `POST /api/pipeline/run-all` runs while these borrowers are in the database, their past snapshots
  become "did not default" examples and the new model rates them lower. Order: `python -m borrower_risk_ml.data.seed_demo_scenarios --delete`,
  then `run-all`, then re-seed and call `POST /api/pipeline/snapshots`, `/features` and `/score`.
- Scores depend heavily on the rating change over 12 months and bond spreads, so a small change to a rating date can move a borrower
  across a risk level. The values above were tuned on the current model.
- An insolvency filing or payment default event is treated as a default and removes the borrower from the ranking, so the
  scenarios use legal cases instead.
- The borrowers are fictional. Amounts are in an unspecified currency unit.
