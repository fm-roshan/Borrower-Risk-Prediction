from flask import Flask


def register_blueprints(app: Flask) -> None:
    from app.api.borrowers import bp as borrowers_bp
    from app.api.funds import bp as funds_bp
    from app.api.health import bp as health_bp
    from app.api.ingest import bp as ingest_bp
    from app.api.models import bp as models_bp
    from app.api.pipeline import bp as pipeline_bp
    from app.api.risk import bp as risk_bp
    from app.api.scoring import bp as scoring_bp

    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(borrowers_bp, url_prefix="/api/borrowers")
    app.register_blueprint(scoring_bp, url_prefix="/api/scoring")
    app.register_blueprint(risk_bp, url_prefix="/api/risk")
    app.register_blueprint(pipeline_bp, url_prefix="/api/pipeline")
    app.register_blueprint(models_bp, url_prefix="/api/models")
    app.register_blueprint(ingest_bp, url_prefix="/api/ingest")
    app.register_blueprint(funds_bp, url_prefix="/api/funds")
