"""raw financial statements (ratios are derived in the pipeline)

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-15 12:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

AMOUNTS = ['revenue', 'ebitda', 'ebit', 'interest_expense', 'cfo', 'total_debt', 'short_term_debt', 'cash',
           'related_party_revenue', 'gross_advances', 'gross_npa_amount', 'capital_funds', 'risk_weighted_assets',
           'total_assets', 'alm_gap_1y_amount', 'st_wholesale_borrowings', 'total_borrowings']


def upgrade() -> None:
    op.create_table(
        'financial_statements',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('borrower_id', sa.Integer(), nullable=False),
        sa.Column('period_end_date', sa.Date(), nullable=False),
        sa.Column('available_date', sa.Date(), nullable=False),
        *[sa.Column(c, sa.Numeric(precision=20, scale=2), nullable=True) for c in AMOUNTS[:9]],
        sa.Column('auditor_qualified_opinion', sa.Boolean(), nullable=True),
        *[sa.Column(c, sa.Numeric(precision=20, scale=2), nullable=True) for c in AMOUNTS[9:]],
        sa.ForeignKeyConstraint(['borrower_id'], ['borrowers.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('borrower_id', 'period_end_date'),
    )
    op.create_index(op.f('ix_financial_statements_available_date'), 'financial_statements', ['available_date'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_financial_statements_available_date'), table_name='financial_statements')
    op.drop_table('financial_statements')
