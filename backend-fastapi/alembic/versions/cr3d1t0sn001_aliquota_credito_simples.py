"""fiscal: aliquota de credito do Simples (pCredSN) da loja

Revision ID: cr3d1t0sn001
Revises: l4v4v4g4s005
Create Date: 2026-12-04 10:00:00.000000

CONTEXTO: o CSOSN 101/201 levava como pCredSN a aliquota do ICMS do produto
(ou a interna da UF, 18%), transferindo ao comprador credito que nao existe.
O certo e a aliquota da faixa do Simples, que o contador informa. Ver
`services/fiscal/derivacao/credito_simples.py`.

MIGRACAO DE DADOS: NENHUMA. A coluna nasce vazia (NULL). Produto com
`aliquota_icms` propria continua usando-a; so o 101/201 SEM aliquota nenhuma
passa a ser barrado (antes saia com 18%).

SEGURANCA (PR8): a coluna so e criada se AUSENTE; `ALTER TABLE ADD COLUMN`
nativo, sem recriar a tabela.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'cr3d1t0sn001'
down_revision: Union[str, Sequence[str], None] = 'l4v4v4g4s005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABELA = "empresa_fiscal_settings"
COLUNA = "nfe_aliquota_credito_simples"


def _tem_coluna(insp, tabela: str, coluna: str) -> bool:
    return any(c["name"] == coluna for c in insp.get_columns(tabela))


def upgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if insp.has_table(TABELA) and not _tem_coluna(insp, TABELA, COLUNA):
        op.execute(f"ALTER TABLE {TABELA} ADD COLUMN {COLUNA} INTEGER")


def downgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if insp.has_table(TABELA) and _tem_coluna(insp, TABELA, COLUNA):
        with op.batch_alter_table(TABELA) as batch_op:
            batch_op.drop_column(COLUNA)
