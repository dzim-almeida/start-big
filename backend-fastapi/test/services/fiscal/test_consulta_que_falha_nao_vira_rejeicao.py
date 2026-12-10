"""
Falha na CONSULTA não pode virar rejeição.

Em 10/12/2026 uma NFS-e "Sem retorno" foi reconsultada com o token da Focus
trocado: o 401 virou "erro" e a nota apareceu como REJEITADA, que é reemitível.
É a mesma porta para a nota duplicada de
`test_emissao_incerta_nao_vira_rejeicao.py`, agora pelo lado da consulta.
"""

from types import SimpleNamespace

import httpx
import pytest

from app.db.models.documento_fiscal import DocumentoFiscal
from app.services.fiscal.eventos import consulta_cancelamento as modulo
from app.services.fiscal.http.client_startbig import FiscalClientStartBig


def _responder(monkeypatch, status, **corpo):
    def _get(*_a, **_k):
        return httpx.Response(status, request=httpx.Request("GET", "http://x"), **corpo)
    monkeypatch.setattr(httpx.Client, "get", _get)


def _consultar(monkeypatch, tipo="NFSE", status="INDETERMINADA"):
    doc = DocumentoFiscal(
        id=1, tipo_documento=tipo, origem_tipo="OS", origem_id=1,
        status=status, ref_api="os-1-nfse",
    )
    monkeypatch.setattr(modulo.crud, "get_documento_fiscal", lambda *_a: doc)
    monkeypatch.setattr(modulo.crud, "get_licenca_token", lambda *_a: "token")
    monkeypatch.setattr(
        modulo, "_obter_fiscal_settings", lambda *_a: SimpleNamespace(ambiente_emissao=1),
    )
    monkeypatch.setattr(
        modulo, "get_fiscal_client", lambda *_a: FiscalClientStartBig(ambiente=1, token="token"),
    )
    monkeypatch.setattr(modulo, "espelhar_na_nota_da_venda", lambda *_a: None)
    monkeypatch.setattr(modulo, "_devolver_moveis_se_caiu", lambda *_a: None)
    return modulo.consultar_documento(None, 1, 1)


@pytest.mark.parametrize("tipo", ["NFE", "NFCE", "NFSE"])
@pytest.mark.parametrize("http", [400, 401, 403, 429, 500, 502, 503])
def test_erro_http_mantem_sem_retorno(monkeypatch, http, tipo):
    _responder(monkeypatch, http, json={"statusCode": http, "message": "Access token inválido"})

    doc = _consultar(monkeypatch, tipo)

    assert doc.status == "INDETERMINADA"
    assert "Access token inválido" in doc.mensagem_sefaz
    assert "não emita outra" in doc.mensagem_sefaz


@pytest.mark.parametrize("corpo", [{"text": "<html>Bad Gateway</html>"}, {"json": ["x"]}])
def test_corpo_inesperado_mantem_sem_retorno(monkeypatch, corpo):
    _responder(monkeypatch, 502, **corpo)
    assert _consultar(monkeypatch).status == "INDETERMINADA"


def test_rede_fora_mantem_processando(monkeypatch):
    """O polling da emissão passa por aqui: uma queda no meio não é rejeição."""
    def _explode(*_a, **_k):
        raise httpx.ConnectError("sem rota para o host")
    monkeypatch.setattr(httpx.Client, "get", _explode)

    assert _consultar(monkeypatch, status="PROCESSANDO").status == "PROCESSANDO"


def test_rejeicao_de_verdade_continua_rejeitada(monkeypatch):
    _responder(monkeypatch, 200, json={
        "status": "erro", "status_focus": "erro_autorizacao", "mensagem_sefaz": "E0312 - código inexistente",
    })

    doc = _consultar(monkeypatch)

    assert doc.status == "REJEITADA"
    assert doc.mensagem_sefaz.startswith("E0312")


def test_404_da_emissora_continua_nao_transmitida(monkeypatch):
    _responder(monkeypatch, 404, json={
        "statusCode": 404, "codigo": "NOTA_NAO_ENCONTRADA_NA_EMISSORA", "message": "não encontrada",
    })
    assert _consultar(monkeypatch).status == "NAO_TRANSMITIDA"
