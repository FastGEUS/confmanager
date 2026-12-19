import sqlalchemy as sa
from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.add_column("applications", sa.Column("abstract", sa.Text(), nullable=True))
