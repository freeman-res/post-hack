"""users.role: ENUM -> VARCHAR (как в модели)

Revision ID: b3f0c2a71e55
Revises: 7c1a9e4b2d10
Create Date: 2026-11-29
"""
revision = 'b3f0c2a71e55'
down_revision = '7c1a9e4b2d10'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The sibling revision 7c5263e1fab4 performs this conversion once.
    pass


def downgrade() -> None:
    pass
