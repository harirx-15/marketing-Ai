"""Add SMTP sender account columns to gmail_sender_accounts

Revision ID: b4c81f2a9d11
Revises: a233d5ff000e
Create Date: 2026-11-29 17:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b4c81f2a9d11"
down_revision: Union[str, Sequence[str], None] = "a233d5ff000e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "gmail_sender_accounts",
        sa.Column("auth_method", sa.String(length=20), nullable=False, server_default="smtp"),
    )
    op.add_column(
        "gmail_sender_accounts",
        sa.Column("smtp_host", sa.String(length=120), nullable=False, server_default="smtp.gmail.com"),
    )
    op.add_column(
        "gmail_sender_accounts",
        sa.Column("smtp_port", sa.Integer(), nullable=False, server_default="587"),
    )
    op.add_column(
        "gmail_sender_accounts",
        sa.Column("smtp_username", sa.String(length=220), nullable=False, server_default=""),
    )
    op.add_column(
        "gmail_sender_accounts",
        sa.Column("smtp_encryption", sa.String(length=20), nullable=False, server_default="STARTTLS"),
    )
    op.add_column(
        "gmail_sender_accounts",
        sa.Column("smtp_configured", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "gmail_sender_accounts",
        sa.Column("last_tested_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("gmail_sender_accounts", "last_tested_at")
    op.drop_column("gmail_sender_accounts", "smtp_configured")
    op.drop_column("gmail_sender_accounts", "smtp_encryption")
    op.drop_column("gmail_sender_accounts", "smtp_username")
    op.drop_column("gmail_sender_accounts", "smtp_port")
    op.drop_column("gmail_sender_accounts", "smtp_host")
    op.drop_column("gmail_sender_accounts", "auth_method")
