"""All SQLAlchemy models. Importing this module registers every table on db.metadata."""

from app.db.models.ml import (
    BorrowerSnapshot,
    FeatureValue,
    ModelVersion,
    PipelineRun,
    Prediction,
    ScorecardResult,
    ScoringRun,
)
from app.db.models.reference import Borrower, FactorDefinition, Fund, Instrument, IssuerGroup, Sector
from app.db.models.source import (
    BorrowerEvent,
    BorrowerFinancials,
    FinancialStatement,
    BorrowerMarketData,
    CreditRating,
    DefaultEvent,
    FundHolding,
    FundMetrics,
    InstrumentMarketData,
    MacroIndicators,
    NewsSentiment,
    SectorMetrics,
)

__all__ = [
    "Sector", "IssuerGroup", "Borrower", "Instrument", "Fund", "FactorDefinition",
    "BorrowerFinancials", "FinancialStatement", "BorrowerMarketData", "CreditRating", "InstrumentMarketData",
    "BorrowerEvent", "NewsSentiment", "SectorMetrics", "MacroIndicators", "FundMetrics",
    "FundHolding", "DefaultEvent",
    "BorrowerSnapshot", "FeatureValue", "ScorecardResult", "ModelVersion", "ScoringRun", "Prediction", "PipelineRun",
]
