"""nfse: indicador da operacao (cIndOp) padrao da loja

Revision ID: n5f0s3rv1c04
Revises: cr3d1t0sn001
Create Date: 2026-12-26 12:00:00.000000

CONTEXTO (docs/nfse-cindop-plano.md): com o IBS/CBS no CST 000, a Sefin recusa
a DPS sem o cIndOp (E0860), tambem para o MEI.

MIGRACAO DE DADOS: NENHUMA. A coluna nasce vazia (NULL); vazia, a nota com
CST 000 sai com 050101 (servico feito no estabelecimento).

SEGURANCA (PR8): a coluna so e criada se AUSENTE; `ALTER TABLE ADD COLUMN`
nativo, sem recriar a tabela.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'n5f0s3rv1c04'
down_revision: Union[str, Sequence[str], None] = 'cr3d1t0sn001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABELA = "empresa_fiscal_settings"
COLUNA = "nfse_ibs_cbs_cind_op"


def _tem_coluna(insp, tabela: str, coluna: str) -> bool:
    return any(c["name"] == coluna for c in insp.get_columns(tabela))


def upgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if insp.has_table(TABELA) and not _tem_coluna(insp, TABELA, COLUNA):
        op.execute(f"ALTER TABLE {TABELA} ADD COLUMN {COLUNA} VARCHAR(6)")


def downgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if insp.has_table(TABELA) and _tem_coluna(insp, TABELA, COLUNA):
        with op.batch_alter_table(TABELA) as batch_op:
            batch_op.drop_column(COLUNA)
