"""lista de repuestos por maquina (RN-07)

Revision ID: e7a2c6f9b1d4
Revises: d5f1b2e9a4c3
Create Date: 2026-12-10 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e7a2c6f9b1d4'
down_revision: Union[str, Sequence[str], None] = 'd5f1b2e9a4c3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'maquina_repuesto',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('maquina_id', sa.Integer(), nullable=False),
        sa.Column('repuesto_id', sa.Integer(), nullable=False),
        sa.Column('cantidad', sa.Integer(), nullable=False),
        sa.CheckConstraint('cantidad >= 1', name='ck_maquina_repuesto_cantidad_positiva'),
        sa.ForeignKeyConstraint(['maquina_id'], ['maquina.id']),
        sa.ForeignKeyConstraint(['repuesto_id'], ['repuesto.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('maquina_id', 'repuesto_id', name='uq_maquina_repuesto'),
    )
    op.create_index(op.f('ix_maquina_repuesto_maquina_id'), 'maquina_repuesto', ['maquina_id'], unique=False)
    op.create_index(op.f('ix_maquina_repuesto_repuesto_id'), 'maquina_repuesto', ['repuesto_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_maquina_repuesto_repuesto_id'), table_name='maquina_repuesto')
    op.drop_index(op.f('ix_maquina_repuesto_maquina_id'), table_name='maquina_repuesto')
    op.drop_table('maquina_repuesto')
