"""Data-quality checks for freshly built snapshots (plan day 3). Errors abort the write; warnings are reported."""

import pandas as pd


class DataQualityError(Exception):
    """Snapshots failed a blocking check; nothing was written."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def check_snapshots(
    snaps: pd.DataFrame, financials: pd.DataFrame, horizon_months: int = 3
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for a snapshot frame built by build_snapshots()."""
    errors, warnings = [], []
    if snaps.empty:
        return ["no snapshots were produced (no borrowers with financials?)"], warnings

    dups = int(snaps.duplicated(["borrower_id", "as_of_date"]).sum())
    if dups:
        errors.append(f"{dups} duplicate (borrower_id, as_of_date) snapshots")

    first_available = financials.groupby("borrower_id")["available_date"].min()
    early = snaps["as_of_date"] < snaps["borrower_id"].map(first_available)
    if early.any():
        errors.append(f"{int(early.sum())} snapshots are earlier than the borrower's first available data")

    labelled = snaps["default_3m"].dropna()
    if not labelled.astype(bool).any():
        warnings.append("no positive default_3m labels, so a model cannot be trained on this data")

    data_end = financials["period_end_date"].max()
    stale = snaps["default_3m"].isna() & (snaps["as_of_date"] + pd.DateOffset(months=horizon_months) <= data_end)
    if stale.any():
        warnings.append(f"{int(stale.sum())} snapshots are unlabelled although their window is fully observed")
    return errors, warnings
