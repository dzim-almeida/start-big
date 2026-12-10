# ---------------------------------------------------------------------------
# ARQUIVO: test/api/v1/test_emissao_destino_da_nota.py
# DESCRIÇÃO: "Enviada ou retirada na loja?" na conferência da NF-e. Sem a
#            pergunta, a venda para outro estado só saía com CFOP 5xxx.
# ---------------------------------------------------------------------------
import pytest

from app.core.enum import State
from app.db.models.empresa import Empresa
from app.db.models.endereco import Endereco
from app.db.models.venda import Venda
from app.db.models.venda_nota_fiscal import VendaNotaFiscal

from test_emissao_ponta_a_ponta import (  # noqa: F401 -- fixtures reutilizadas
    AUTORIZADA,
    REJEITADA_539,
    _licenca_com_nfe,
    _reemitir,
    header_with_token,
    plataforma,
    venda_pronta,
)

RETIRADA, ENVIADA = 1, 9


def _previa(client, header, venda_id, **extra):
    return client.post("/api/v1/fiscal/preview/nfe", json={"venda_id": venda_id, **extra}, headers=header)


def _emitir(client, header, venda_id, **extra):
    return client.post("/api/v1/fiscal/emitir/nfe", json={"venda_id": venda_id, **extra}, headers=header)


def _presenca(db, venda_id):
    db.expire_all()
    nota = db.query(VendaNotaFiscal).filter(VendaNotaFiscal.venda_id == venda_id).first()
    return nota.indicador_presenca if nota else None


@pytest.fixture
def venda_para_fora(venda_pronta, db_session):  # noqa: F811
    """A mesma venda, com o cliente (sem IE) num estado diferente do da loja."""
    venda_id, _ = venda_pronta
    venda = db_session.get(Venda, venda_id)
    uf_loja = db_session.query(Empresa).first().enderecos[0].estado
    fora = State.PIAUI if uf_loja != State.PIAUI else State.CEARA
    db_session.query(Endereco).filter(
        Endereco.id == venda.cliente.endereco[0].id,
    ).update({"estado": fora})
    db_session.commit()
    db_session.expire_all()
    return venda_id


def test_cliente_do_mesmo_estado_nao_tem_pergunta(client, header_with_token, venda_pronta):  # noqa: F811
    r = _previa(client, header_with_token, venda_pronta[0])
    assert r.status_code == 200, r.text
    assert r.json()["destino"] is None


def test_previa_pergunta_e_a_resposta_muda_o_cfop(client, db_session, header_with_token, venda_para_fora):  # noqa: F811
    antes = _previa(client, header_with_token, venda_para_fora).json()
    assert antes["destino"]["enviada"] is False
    assert antes["itens"][0]["cfop"] == "5102"

    r = _previa(client, header_with_token, venda_para_fora, indicador_presenca=ENVIADA)
    assert r.status_code == 200, r.text
    assert r.json()["destino"]["enviada"] is True
    assert r.json()["itens"][0]["cfop"] == "6108"
    assert {o["cfop"] for o in r.json()["grupos_cfop"][0]["opcoes"]} == {"6107", "6108"}

    # Só olhar a prévia não grava nada na venda.
    assert _presenca(db_session, venda_para_fora) != ENVIADA
    assert _previa(client, header_with_token, venda_para_fora).json()["itens"][0]["cfop"] == "5102"


def test_fabricante_envia_com_6107(client, db_session, header_with_token, venda_para_fora, plataforma):  # noqa: F811
    falsa = plataforma(AUTORIZADA(11))
    r = _emitir(
        client, header_with_token, venda_para_fora,
        indicador_presenca=ENVIADA, trocar_cfop={"6108": "6107"},
    )
    assert r.status_code == 200, r.text

    payload = falsa.chamadas[0]["payload"]
    assert payload["items"][0]["cfop"] == "6107"
    assert payload["local_destino"] == 2
    assert payload["presenca_comprador"] == 9
    assert payload["indicador_intermediario"] == 0      # sem ele: Rejeição 434
    assert _presenca(db_session, venda_para_fora) == ENVIADA


def test_reemissao_repete_o_destino(client, header_with_token, venda_para_fora, plataforma):  # noqa: F811
    falsa = plataforma(REJEITADA_539, AUTORIZADA(12))
    rejeitado = _emitir(
        client, header_with_token, venda_para_fora,
        indicador_presenca=ENVIADA, trocar_cfop={"6108": "6107"},
    ).json()
    r = _reemitir(client, header_with_token, rejeitado["documento_id"])
    assert r.status_code == 200, r.text
    assert falsa.chamadas[1]["payload"]["items"][0]["cfop"] == "6107"
    assert falsa.chamadas[1]["payload"]["presenca_comprador"] == 9


def test_retirada_na_loja_continua_interna_e_sem_intermediador(
    client, header_with_token, venda_para_fora, plataforma,  # noqa: F811
):
    falsa = plataforma(AUTORIZADA(11))
    r = _emitir(client, header_with_token, venda_para_fora, indicador_presenca=RETIRADA)
    assert r.status_code == 200, r.text
    payload = falsa.chamadas[0]["payload"]
    assert payload["items"][0]["cfop"] == "5102"
    assert payload["local_destino"] == 1
    assert "indicador_intermediario" not in payload     # com ele: Rejeição 435


def test_valor_fora_das_duas_respostas_e_recusado(client, header_with_token, venda_para_fora):  # noqa: F811
    assert _previa(client, header_with_token, venda_para_fora, indicador_presenca=4).status_code == 422
