"""create providers and institutions.preferred_provider_id

Revision ID: b8e5f1a3c9d2
Revises: a7d2e9c4b318
Create Date: 2026-11-23 10:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "b8e5f1a3c9d2"
down_revision: Union[str, Sequence[str], None] = "a7d2e9c4b318"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # The enum is stored by member name as VARCHAR, like the other modules. The Virtual provider
    # is implicit and never has a row.
    op.create_table(
        "providers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "type",
            sa.Enum(
                "TWILIO",
                "VONAGE",
                "INFOBIP",
                "TELNYX",
                name="providertype",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("credentials", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "jsonb_typeof(credentials) = 'object'",
            name="ck_providers_credentials_object",
        ),
    )
    # Case-insensitive unique name per institution.
    op.create_index(
        "uq_providers_institution_lower_name",
        "providers",
        ["institution_id", sa.text("lower(name)")],
        unique=True,
    )
    # Serves the list order of the providers page.
    op.create_index(
        "ix_providers_institution_created",
        "providers",
        ["institution_id", "created_at", "id"],
    )

    # The two tables reference each other: the column, index and foreign key on institutions
    # are added only after providers exists.
    op.add_column(
        "institutions",
        sa.Column("preferred_provider_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index(
        "ix_institutions_preferred_provider_id",
        "institutions",
        ["preferred_provider_id"],
    )
    op.create_foreign_key(
        "fk_institutions_preferred_provider",
        "institutions",
        "providers",
        ["preferred_provider_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Reverse order: break the circular reference first, then drop the table.
    op.drop_constraint("fk_institutions_preferred_provider", "institutions", type_="foreignkey")
    op.drop_index("ix_institutions_preferred_provider_id", table_name="institutions")
    op.drop_column("institutions", "preferred_provider_id")

    op.drop_index("ix_providers_institution_created", table_name="providers")
    op.drop_index("uq_providers_institution_lower_name", table_name="providers")
    op.drop_table("providers")
