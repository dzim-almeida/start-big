# ---------------------------------------------------------------------------
# ARQUIVO: test/services/fiscal/test_ibs_cbs_itens.py
# DESCRICAO: CST e cClassTrib do IBS/CBS no item. Contrato do NotaBig: CRT 3
#            manda os dois juntos; CRT 1, 2 e 4 nunca (422). Cadastro vazio
#            ou torto deixa o item como era antes (a Focus aceita sem).
# ---------------------------------------------------------------------------

from types import SimpleNamespace

import pytest

from app.services.fiscal.payload.itens import _campos_ibs_cbs


def _fiscal(cst="000", classificacao="000001"):
    return SimpleNamespace(cst_ibs_cbs=cst, c_class_trib=classificacao)


def test_regime_normal_manda_os_dois():
    assert _campos_ibs_cbs(_fiscal(), 3) == {
        "ibs_cbs_situacao_tributaria": "000",
        "ibs_cbs_classificacao_tributaria": "000001",
    }


@pytest.mark.parametrize("crt", [1, 2, 4, None])
def test_simples_mei_e_sem_crt_nunca_mandam(crt):
    assert _campos_ibs_cbs(_fiscal(), crt) == {}


@pytest.mark.parametrize("cst,classificacao", [
    (None, "000001"),
    ("000", None),
    ("", ""),
    ("00", "000001"),
    ("000", "0001"),
])
def test_cadastro_incompleto_ou_torto_nao_manda_nada(cst, classificacao):
    assert _campos_ibs_cbs(_fiscal(cst, classificacao), 3) == {}


def test_classificacao_com_pontuacao_vai_so_com_digitos():
    assert _campos_ibs_cbs(_fiscal("200", "200.034"), 3)["ibs_cbs_classificacao_tributaria"] == "200034"


def test_sem_tributacao_nao_manda():
    assert _campos_ibs_cbs(None, 3) == {}
