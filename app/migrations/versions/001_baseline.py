"""Перед обновлением старой базы сверяем её структуру со схемой ЛР2."""

import sqlalchemy as sa
from alembic import op
from alembic.autogenerate import compare_metadata

revision = "001"
down_revision = None


def upgrade():
    meta = sa.MetaData()
    sa.Table(
        "participants",
        meta,
        sa.Column("id", sa.Integer, primary_key=True, index=True),
        sa.Column("full_name", sa.String, nullable=False),
        sa.Column("email", sa.String, nullable=False, unique=True, index=True),
        sa.Column("organization", sa.String),
        sa.Column("role", sa.String),
        sa.Column("hashed_password", sa.String, nullable=False),
        sa.Column("is_committee", sa.Boolean),
    )
    sa.Table(
        "applications",
        meta,
        sa.Column("id", sa.Integer, primary_key=True, index=True),
        sa.Column(
            "participant_id",
            sa.Integer,
            sa.ForeignKey("participants.id"),
            nullable=False,
        ),
        sa.Column("topic", sa.String, nullable=False),
        sa.Column(
            "status",
            sa.Enum("NEW", "UNDER_REVIEW", "ACCEPTED", "REJECTED", name="applicationstatus"),
            nullable=False,
        ),
        sa.Column("submitted_at", sa.DateTime),
    )
    sa.Table(
        "fees",
        meta,
        sa.Column("id", sa.Integer, primary_key=True, index=True),
        sa.Column(
            "application_id",
            sa.Integer,
            sa.ForeignKey("applications.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("amount", sa.Float, nullable=False),
        sa.Column("status", sa.Enum("UNPAID", "PAID", name="feestatus"), nullable=False),
        sa.Column("paid_at", sa.DateTime),
    )
    conn = op.get_bind()
    if set(sa.inspect(conn).get_table_names()) & set(meta.tables):
        if compare_metadata(op.get_context(), meta):
            raise RuntimeError("Unexpected legacy schema. Inspect it before migration.")
    else:
        meta.create_all(conn)
