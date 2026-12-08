# ---------------------------------------------------------------------------
# ARQUIVO: test/services/test_plataforma_api.py
# DESCRICAO: Prova que (1) o cabecalho X-ERP-Versao sai em toda chamada a API da
#            plataforma, (2) o 426 e tratado pelo CODIGO (nunca pelo texto) e
#            (3) a mensagem mostrada vem da resposta da API.
# ---------------------------------------------------------------------------

import ast
import asyncio
import pathlib
import re

import httpx
import pytest  # type: ignore
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import versao_erp
from app.core.exceptions import setup_exception_handlers
from app.services import plataforma_api
from app.services.plataforma_api import (
    CABECALHO_VERSAO,
    ErpDesatualizado,
    cabecalhos_da_api,
    checar_426,
)

# Guardamos as classes ORIGINAIS do httpx antes de qualquer teste trocá-las.
_CLIENT_ORIGINAL = httpx.Client
_ASYNC_CLIENT_ORIGINAL = httpx.AsyncClient

# Mensagem de teste DIFERENTE da oficial: se ela aparecer no resultado, fica
# provado que o ERP mostra o texto que veio da resposta, e nao um texto fixo.
MENSAGEM_DA_API = "Mensagem vinda da plataforma: atualize ja."


def _resposta_426(codigo: str = "ERP_DESATUALIZADO", mensagem: str = MENSAGEM_DA_API) -> httpx.Response:
    """Monta uma resposta 426 igual a que a plataforma envia."""
    return httpx.Response(
        426,
        json={"statusCode": 426, "path": "/erp/x", "message": mensagem, "codigo": codigo},
    )


@pytest.fixture
def servidor_falso(monkeypatch):
    """
    Troca o httpx por uma versao que NAO usa a internet: toda requisicao cai num
    servidor falso que guarda o que recebeu e responde o que o teste mandar.
    """
    estado = {"requisicoes": [], "resposta": httpx.Response(200, json={})}

    def atender(request: httpx.Request) -> httpx.Response:
        # Guarda a requisicao para o teste conferir os cabecalhos depois.
        estado["requisicoes"].append(request)
        return estado["resposta"]

    transporte = httpx.MockTransport(atender)

    def client_falso(*args, **kwargs):
        return _CLIENT_ORIGINAL(*args, transport=transporte, **kwargs)

    def async_client_falso(*args, **kwargs):
        return _ASYNC_CLIENT_ORIGINAL(*args, transport=transporte, **kwargs)

    monkeypatch.setattr(httpx, "Client", client_falso)
    monkeypatch.setattr(httpx, "AsyncClient", async_client_falso)
    return estado


# ===========================================================================
# 1. O helper de cabecalhos e o formato da versao
# ===========================================================================

def test_cabecalho_da_versao_vai_sem_token():
    cabecalhos = cabecalhos_da_api()
    assert cabecalhos == {CABECALHO_VERSAO: versao_erp.VERSAO_DO_ERP}
    assert "Authorization" not in cabecalhos  # conectar/login/heartbeat nao tem token


def test_cabecalho_da_versao_vai_junto_com_o_token():
    cabecalhos = cabecalhos_da_api("abc123")
    assert cabecalhos[CABECALHO_VERSAO] == versao_erp.VERSAO_DO_ERP
    assert cabecalhos["Authorization"] == "Bearer abc123"


def test_versao_atual_esta_no_formato_maior_menor_correcao():
    assert re.fullmatch(r"\d+\.\d+\.\d+", versao_erp.VERSAO_DO_ERP)


@pytest.mark.parametrize("invalida", ["v2.14.0", "2.14.0-beta", "2.14", "2.14.0.1", "", "2.14.0\n"])
def test_versao_fora_do_formato_e_recusada(invalida):
    with pytest.raises(ValueError):
        plataforma_api.validar_formato_versao(invalida)


def test_versao_valida_e_aceita():
    plataforma_api.validar_formato_versao("2.14.0")


# ===========================================================================
# 2. O 426 e decidido pelo CODIGO, e a mensagem vem da resposta
# ===========================================================================

def test_426_com_codigo_certo_levanta_com_a_mensagem_da_resposta():
    with pytest.raises(ErpDesatualizado) as erro:
        checar_426(_resposta_426())
    assert erro.value.mensagem == MENSAGEM_DA_API


def test_426_com_outro_codigo_nao_e_o_aviso_mesmo_com_o_texto_igual():
    # Texto oficial, mas codigo diferente: NAO pode ser tratado como atualizacao.
    checar_426(_resposta_426(codigo="OUTRO", mensagem="Atualize o StartBIG para continuar."))


def test_426_sem_corpo_json_nao_levanta():
    checar_426(httpx.Response(426, text="Upgrade Required"))


@pytest.mark.parametrize("status", [200, 201, 400, 401, 403, 500])
def test_outros_status_nao_levantam(status):
    checar_426(httpx.Response(status, json={"codigo": "ERP_DESATUALIZADO"}))


def test_handler_responde_426_com_codigo_e_mensagem():
    # Um app minimo, so com os handlers do ERP e uma rota que levanta o aviso.
    app = FastAPI()
    setup_exception_handlers(app)

    @app.get("/teste")
    def rota():
        raise ErpDesatualizado(MENSAGEM_DA_API)

    resposta = TestClient(app).get("/teste")
    assert resposta.status_code == 426
    assert resposta.json()["codigo"] == "ERP_DESATUALIZADO"
    assert resposta.json()["detail"] == MENSAGEM_DA_API


# ===========================================================================
# 3. Chamadas REAIS do ERP: o cabecalho sai e o 426 sobe
# ===========================================================================

def _chamadas_reais():
    """Cada item e uma funcao que dispara UMA chamada real a API, em modulos diferentes."""
    from app.services.fiscal.http.client_startbig import FiscalClientStartBig
    from app.services.licenca import cadastro, renovacao

    def fiscal_com_token():
        FiscalClientStartBig(token="tok-fiscal").consultar_franquia()

    def fiscal_cancelar():
        FiscalClientStartBig(token="tok-fiscal").consultar_config()

    def licenca_chave_publica():
        cadastro._buscar_chave_publica_online()

    def licenca_renovacao():
        renovacao._chamar("GET", "https://qualquer.coisa/licenca/renovacao/planos")

    return {
        "fiscal_franquia": fiscal_com_token,
        "fiscal_config": fiscal_cancelar,
        "licenca_chave_publica": licenca_chave_publica,
        "licenca_renovacao": licenca_renovacao,
    }


@pytest.mark.parametrize("nome", ["fiscal_franquia", "fiscal_config", "licenca_chave_publica", "licenca_renovacao"])
def test_chamada_real_envia_o_cabecalho_de_versao(servidor_falso, nome):
    servidor_falso["resposta"] = httpx.Response(200, json={"publicKey": "k"})
    try:
        _chamadas_reais()[nome]()
    except Exception:
        pass  # o que importa aqui e a requisicao que SAIU, nao o parse da resposta
    assert servidor_falso["requisicoes"], "nenhuma chamada foi feita"
    for requisicao in servidor_falso["requisicoes"]:
        assert requisicao.headers[CABECALHO_VERSAO] == versao_erp.VERSAO_DO_ERP


def test_chamada_fiscal_leva_versao_e_token_juntos(servidor_falso):
    from app.services.fiscal.http.client_startbig import FiscalClientStartBig
    FiscalClientStartBig(token="tok-fiscal").consultar_franquia()
    requisicao = servidor_falso["requisicoes"][0]
    assert requisicao.headers[CABECALHO_VERSAO] == versao_erp.VERSAO_DO_ERP
    assert requisicao.headers["Authorization"] == "Bearer tok-fiscal"


def test_chamada_sem_token_leva_versao_e_nao_leva_authorization(servidor_falso):
    from app.services.licenca import cadastro
    servidor_falso["resposta"] = httpx.Response(200, json={"publicKey": "k"})
    cadastro._buscar_chave_publica_online()
    requisicao = servidor_falso["requisicoes"][0]
    assert requisicao.headers[CABECALHO_VERSAO] == versao_erp.VERSAO_DO_ERP
    assert "authorization" not in requisicao.headers


def test_chamada_da_nuvem_leva_versao_e_token(servidor_falso, monkeypatch):
    from app.services.cloud import _http as nuvem
    monkeypatch.setattr(nuvem, "_get_license_token", lambda db: "tok-nuvem")
    asyncio.run(nuvem._request(None, "GET", "https://qualquer.coisa/erp/backup/status"))
    requisicao = servidor_falso["requisicoes"][0]
    assert requisicao.headers[CABECALHO_VERSAO] == versao_erp.VERSAO_DO_ERP
    assert requisicao.headers["Authorization"] == "Bearer tok-nuvem"


@pytest.mark.parametrize("nome", ["fiscal_franquia", "fiscal_config", "licenca_chave_publica", "licenca_renovacao"])
def test_chamada_real_com_426_levanta_com_a_mensagem_da_resposta(servidor_falso, nome):
    servidor_falso["resposta"] = _resposta_426()
    with pytest.raises(ErpDesatualizado) as erro:
        _chamadas_reais()[nome]()
    assert erro.value.mensagem == MENSAGEM_DA_API


def test_chamada_da_nuvem_com_426_levanta(servidor_falso, monkeypatch):
    from app.services.cloud import _http as nuvem
    monkeypatch.setattr(nuvem, "_get_license_token", lambda db: "tok-nuvem")
    servidor_falso["resposta"] = _resposta_426()
    with pytest.raises(ErpDesatualizado) as erro:
        asyncio.run(nuvem._request(None, "GET", "https://qualquer.coisa/erp/backup/status"))
    assert erro.value.mensagem == MENSAGEM_DA_API


# ===========================================================================
# 4. Trava para o futuro: nenhuma chamada nova a API pode esquecer o cabecalho
# ===========================================================================

# Estas duas leem/enviam para o armazenamento de arquivos (URL assinada que a API
# entrega), nao para a API. Nao levam o cabecalho do ERP de proposito.
_FORA_DA_API = {"cloud/download.py", "cloud/upload.py"}


def test_toda_chamada_http_do_codigo_passa_headers():
    raiz = pathlib.Path(__file__).resolve().parents[2] / "app" / "services"
    sem_headers = []
    for arquivo in raiz.rglob("*.py"):
        relativo = arquivo.relative_to(raiz).as_posix()
        if relativo in _FORA_DA_API:
            continue
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            # Procura "client.get/post/put/request/delete/patch(...)".
            if (
                isinstance(no, ast.Call)
                and isinstance(no.func, ast.Attribute)
                and no.func.attr in {"get", "post", "put", "request", "delete", "patch"}
                and isinstance(no.func.value, ast.Name)
                and no.func.value.id == "client"
            ):
                if "headers" not in {kw.arg for kw in no.keywords}:
                    sem_headers.append(f"{relativo}:{no.lineno}")
    assert not sem_headers, f"Chamadas sem headers=: {sem_headers}"
