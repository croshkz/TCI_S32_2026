"""compras persistidas y vinculo con recepcion

Revision ID: d5f1b2e9a4c3
Revises: c4e8a1f3d7b2
Create Date: 2026-12-05 13:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = 'd5f1b2e9a4c3'
down_revision: Union[str, Sequence[str], None] = 'c4e8a1f3d7b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'compra',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('repuesto_id', sa.Integer(), nullable=False),
        sa.Column('cantidad', sa.Integer(), nullable=False),
        sa.Column('motivo', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('estado', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('solicitada_por', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('creada_en', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.Column('recibida_por', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('recibida_en', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=True),
        sa.CheckConstraint('cantidad >= 1', name='ck_compra_cantidad_positiva'),
        sa.CheckConstraint(
            "estado <> 'RECIBIDA' OR (recibida_por IS NOT NULL AND recibida_en IS NOT NULL)",
            name='ck_compra_recibida_con_cierre',
        ),
        sa.ForeignKeyConstraint(['repuesto_id'], ['repuesto.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_compra_repuesto_id'), 'compra', ['repuesto_id'], unique=False)
    op.add_column('recepcion', sa.Column('compra_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_recepcion_compra_id'), 'recepcion', ['compra_id'], unique=False)
    op.create_foreign_key(
        'fk_recepcion_compra_id', 'recepcion', 'compra', ['compra_id'], ['id']
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('fk_recepcion_compra_id', 'recepcion', type_='foreignkey')
    op.drop_index(op.f('ix_recepcion_compra_id'), table_name='recepcion')
    op.drop_column('recepcion', 'compra_id')
    op.drop_index(op.f('ix_compra_repuesto_id'), table_name='compra')
    op.drop_table('compra')