"""Ingest borrowers from an Excel workbook, and download the template to fill in."""

from flask import Blueprint, Response, jsonify, request

from app.services import ingest_service
from app.services.pipeline_service import PipelineBusy, run_pipeline, run_to_dict
from app.services.ranking_service import ranked_borrowers

bp = Blueprint("ingest", __name__)

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ASSESS_STEPS = ("snapshots", "features", "score")  # no retraining: new borrowers are scored by the current model


@bp.get("/template")
def template():
    return Response(
        ingest_service.build_template(), mimetype=XLSX,
        headers={"Content-Disposition": 'attachment; filename="borrower_ingestion_template.xlsx"'},
    )


@bp.post("/borrowers")
def upload():
    """multipart/form-data with `file` (.xlsx). Query `assess=false` saves the data without scoring."""
    file = request.files.get("file")
    if file is None or not file.filename:
        return jsonify(ok=False, errors=[{"sheet": "file", "row": None, "message": "Attach the workbook as form field 'file'."}]), 400
    result = ingest_service.ingest_workbook(file.read())
    if not result["ok"]:
        return jsonify(result), 422
    if request.args.get("assess", "true").lower() != "false":
        runs = []
        for step in ASSESS_STEPS:
            try:
                run = run_pipeline(step)
            except PipelineBusy as exc:
                result["assessment_error"] = str(exc)
                break
            runs.append(run_to_dict(run))
            if run.status != "done":
                result["assessment_error"] = f"{step} failed: {run.error}"
                break
        result["pipeline"] = [{"pipeline": r["pipeline"], "status": r["status"]} for r in runs]
        if "assessment_error" not in result:
            codes = set(result["borrower_codes"])
            ranked = ranked_borrowers(limit=100000)["items"]
            result["assessed"] = [
                {k: r[k] for k in ("borrower_code", "borrower", "pd_3m", "risk_band", "rank", "top_reasons")}
                for r in ranked if r["borrower_code"] in codes
            ]
            assessed = {a["borrower_code"] for a in result["assessed"]}
            result["not_assessed"] = sorted(codes - assessed)
    return jsonify(result), 201
