# ---------------------------------------------------------------------------
# ARQUIVO: app/services/fiscal/derivacao/credito_simples.py
# DESCRIÇÃO: De onde sai o pCredSN do CSOSN 101/201 — e quando a nota não sai.
#
# O crédito do Simples é o percentual de ICMS embutido na faixa de faturamento
# da loja (LC 123/2006, art. 23), tipicamente entre 1% e 4%, e quem informa é o
# contador. Até 12/2026 o motor usava a alíquota do ICMS do produto e, sem ela,
# a interna da UF (18%): a loja transferia ao comprador crédito que não existe
# e respondia por ele na fiscalização.
#
# Ordem:
#   1. a alíquota da tributação EFETIVA do produto (`aliquota_icms`), quando
#      preenchida — no Simples esse campo não serve para mais nada, e a
#      marcenaria já o usava assim;
#   2. a da loja (`empresa_fiscal_settings.nfe_aliquota_credito_simples`);
#   3. nenhuma: a nota é barrada. Nunca mais a interna da UF.
#
# Acima de 5% é recusada: a faixa mais alta do Simples que ainda recolhe ICMS
# na guia dá ~3,95% (Anexos I e II, 5ª faixa). Um 18% ali é a alíquota do ICMS
# digitada no campo errado.
#
# O MEI não transfere crédito (Rejeição da SEFAZ): 101/201 é barrado de cara.
# ---------------------------------------------------------------------------

from decimal import Decimal
from typing import Optional

from app.services.fiscal.helpers import CRT_MEI
from app.services.fiscal.tax_engine.exceptions import CSTNaoSuportadoError

CSOSN_QUE_TRANSFERE_CREDITO = frozenset({"101", "201"})
TETO_CREDITO_SIMPLES = Decimal("5")

CAMPO = "aliquota_credito_simples"


def aliquota_da_loja(fiscal_settings) -> Optional[int]:
    """`nfe_aliquota_credito_simples` da loja (centésimos), ou None."""
    return getattr(fiscal_settings, "nfe_aliquota_credito_simples", None) if fiscal_settings else None


def _pct(centesimos: Optional[int]) -> Optional[Decimal]:
    """Centésimos de ponto (256) → percentual (2.56). 0/None = não informado."""
    if not centesimos:
        return None
    return Decimal(centesimos) / Decimal(100)


def _br(valor: Decimal) -> str:
    return f"{valor:.2f}".replace(".", ",")


def aliquota_credito_simples(
    csosn: Optional[str],
    aliquota_produto: Optional[int],
    aliquota_loja: Optional[int],
    *,
    nome: str = "?",
    item: Optional[int] = None,
    crt: Optional[int] = None,
) -> Optional[Decimal]:
    """
    pCredSN do item em percentual, ou None quando o CSOSN não transfere crédito.

    Args:
        csosn: o CSOSN FINAL do item (já depois da derivação interestadual).
        aliquota_produto: `aliquota_icms` da tributação efetiva, em centésimos.
        aliquota_loja: `nfe_aliquota_credito_simples` da loja, em centésimos.
        crt: regime da empresa; com CRT 4 (MEI) o 101/201 é recusado.

    Raises:
        CSTNaoSuportadoError: MEI com 101/201, alíquota ausente ou acima do teto.
    """
    if csosn not in CSOSN_QUE_TRANSFERE_CREDITO:
        return None

    if crt == CRT_MEI:
        raise CSTNaoSuportadoError(
            f"Produto '{nome}' tem CSOSN {csosn} (com permissão de crédito), mas o "
            f"MEI não pode transferir crédito de ICMS. Troque para 102 (ou 202, "
            f"com ST) no produto ou na tributação padrão da loja.",
            campo="csosn", item=item,
        )

    produto = _pct(aliquota_produto)
    aliquota = produto if produto is not None else _pct(aliquota_loja)

    if aliquota is None:
        raise CSTNaoSuportadoError(
            f"Produto '{nome}' tem CSOSN {csosn}: falta a alíquota de crédito do "
            f"Simples (pCredSN) que o contador passou. Informe em Configurações › "
            f"Emissão Estadual (vale para a loja toda) ou na tributação do produto.",
            campo=CAMPO, item=item,
        )

    if aliquota > TETO_CREDITO_SIMPLES:
        origem = "do produto" if produto is not None else "da loja"
        raise CSTNaoSuportadoError(
            f"Produto '{nome}' tem CSOSN {csosn} com crédito de {_br(aliquota)}% "
            f"(alíquota {origem}). O crédito do Simples fica entre 1% e 4%: "
            f"{_br(aliquota)}% parece a alíquota do ICMS no lugar do crédito. "
            f"Confira com o contador.",
            campo=CAMPO, item=item,
        )

    return aliquota
