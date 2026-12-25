from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.create_index("ix_applications_participant_id", "applications", ["participant_id"])
