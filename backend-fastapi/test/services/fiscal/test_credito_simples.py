# ---------------------------------------------------------------------------
# ARQUIVO: test/services/fiscal/test_credito_simples.py
# DESCRICAO: De onde sai o pCredSN do CSOSN 101/201 (derivacao/credito_simples.py).
# ---------------------------------------------------------------------------

from decimal import Decimal

import pytest

from app.services.fiscal.derivacao.credito_simples import aliquota_credito_simples
from app.services.fiscal.helpers import CRT_MEI, CRT_SIMPLES_NACIONAL
from app.services.fiscal.tax_engine.exceptions import CSTNaoSuportadoError


@pytest.mark.parametrize("csosn", ["102", "202", "500", None])
def test_csosn_sem_credito_nao_pede_nada(csosn):
    assert aliquota_credito_simples(csosn, None, None) is None


def test_produto_com_aliquota_propria_vence_a_da_loja():
    assert aliquota_credito_simples("101", 256, 125) == Decimal("2.56")


def test_sem_aliquota_no_produto_usa_a_da_loja():
    assert aliquota_credito_simples("201", None, 125) == Decimal("1.25")


@pytest.mark.parametrize("produto", [None, 0])
def test_sem_nenhuma_aliquota_barra_em_vez_de_usar_a_interna_da_uf(produto):
    with pytest.raises(CSTNaoSuportadoError) as exc:
        aliquota_credito_simples("101", produto, None, nome="Camisa")
    assert exc.value.campo == "aliquota_credito_simples"
    assert "Camisa" in exc.value.mensagem


def test_aliquota_do_icms_no_lugar_do_credito_e_recusada():
    with pytest.raises(CSTNaoSuportadoError, match="18,00%"):
        aliquota_credito_simples("101", 1800, None)


def test_teto_de_cinco_por_cento_ainda_passa():
    assert aliquota_credito_simples("101", None, 500, crt=CRT_SIMPLES_NACIONAL) == Decimal("5")


@pytest.mark.parametrize("csosn", ["101", "201"])
def test_mei_nao_transfere_credito(csosn):
    with pytest.raises(CSTNaoSuportadoError, match="MEI") as exc:
        aliquota_credito_simples(csosn, 256, 256, crt=CRT_MEI)
    assert exc.value.campo == "csosn"


def test_mei_com_102_segue_normal():
    assert aliquota_credito_simples("102", None, None, crt=CRT_MEI) is None
