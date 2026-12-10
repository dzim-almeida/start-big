# ---------------------------------------------------------------------------
# ARQUIVO: services/fiscal/emissoes/destino_nota.py
# DESCRIÇÃO: "Enviada ou retirada na loja?" na conferência da NF-e da venda.
# ---------------------------------------------------------------------------
"""
Cliente de outro estado: quem decide entre CFOP 5xxx e 6xxx é a presença
(`tax_engine/resolver._operacao_presencial`), e sem resposta a venda vale como
presencial. A tela não perguntava, e em 10/12/2026 a marcenaria não conseguia
tirar o 5102 de uma venda CE -> PI.

Sem `indicador_presenca` no pedido, nada aqui muda a nota.
"""
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.db.models.venda import Venda
from app.schemas.vendas import VendaNotaFiscalUpdate
from app.services.fiscal.tax_engine.resolver import _obter_uf_cliente
from app.services.fiscal.tax_engine.types import ResultadoCalculo


def aplicar_presenca(db: Session, venda_id: int, indicador_presenca: Optional[int]) -> None:
    """Grava a resposta na venda, SEM commit: a emissão confirma, a prévia desfaz."""
    if indicador_presenca is None:
        return
    from app.services.venda.nota_fiscal import upsert_dados_fiscais

    upsert_dados_fiscais(db, venda_id, VendaNotaFiscalUpdate(indicador_presenca=indicador_presenca))
    # A venda pode já estar na sessão com a nota antiga (ou sem nota).
    venda = db.get(Venda, venda_id)
    if venda is not None:
        db.expire(venda, ["nota_fiscal"])


def destino_da_previa(venda: Any, endereco_loja: Any, resultado: Optional[ResultadoCalculo]) -> Optional[dict]:
    """A pergunta da tela, só quando o cliente é de outro estado; senão None."""
    uf_cliente = (_obter_uf_cliente(venda) or "").upper()
    estado = getattr(endereco_loja, "estado", None)
    uf_loja = str(getattr(estado, "value", estado) or "").upper()
    if not uf_cliente or not uf_loja or uf_cliente == uf_loja:
        return None
    cfops = [imp.cfop for imp in (resultado.itens if resultado else []) if imp.cfop]
    return {
        "uf_cliente": uf_cliente,
        "uf_loja": uf_loja,
        "enviada": any(cfop.startswith("6") for cfop in cfops),
    }
