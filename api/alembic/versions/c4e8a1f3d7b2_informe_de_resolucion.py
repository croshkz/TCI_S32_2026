"""informe de resolucion de incidencias

Revision ID: c4e8a1f3d7b2
Revises: a3c9d2e4b8f1
Create Date: 2026-12-01 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = 'c4e8a1f3d7b2'
down_revision: Union[str, Sequence[str], None] = 'a3c9d2e4b8f1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('incidencia', sa.Column('informe_resolucion', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('incidencia', sa.Column('resuelta_por', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('incidencia', sa.Column('resuelta_en', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=True))
    # Incidencias cerradas antes de que existiera el informe: se completan para cumplir la restricción.
    op.execute(
        "UPDATE incidencia SET informe_resolucion = 'Cerrada antes de que se exigiera informe de resolución.', "
        "resuelta_por = 'sistema', resuelta_en = creada_en WHERE estado = 'RESUELTA'"
    )
    op.create_check_constraint(
        'ck_incidencia_resuelta_con_informe',
        'incidencia',
        "estado <> 'RESUELTA' OR (informe_resolucion IS NOT NULL AND resuelta_por IS NOT NULL "
        "AND resuelta_en IS NOT NULL)",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('ck_incidencia_resuelta_con_informe', 'incidencia', type_='check')
    op.drop_column('incidencia', 'resuelta_en')
    op.drop_column('incidencia', 'resuelta_por')
    op.drop_column('incidencia', 'informe_resolucion')
