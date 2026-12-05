"""Index the two foreign keys that cascade deletes.

Deleting expired offers cascades to verification_results and check_results; without these indexes each cascade
scans the child table.
"""
from alembic import op

revision = "012_index_cascade_foreign_keys"
down_revision = "011_clear_check_explanations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_verification_results_offer_id", "verification_results", ["offer_id"])
    op.create_index("ix_check_results_verification_id", "check_results", ["verification_id"])


def downgrade():
    op.drop_index("ix_check_results_verification_id", table_name="check_results")
    op.drop_index("ix_verification_results_offer_id", table_name="verification_results")
