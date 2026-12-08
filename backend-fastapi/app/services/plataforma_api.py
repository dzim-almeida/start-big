# ---------------------------------------------------------------------------
# ARQUIVO: services/plataforma_api.py
# DESCRICAO: Chamadas do ERP para a API da plataforma StartBig. Aqui ficam:
#            a URL base, os cabecalhos (com X-ERP-Versao) e o tratamento do
#            426 ERP_DESATUALIZADO. Todo modulo que chama a API usa este arquivo.
# ---------------------------------------------------------------------------

# Biblioteca que faz as requisicoes HTTP (o ERP ja usa ela em todo lugar).
import re
import httpx

# "settings" e a configuracao unica do projeto (lida das variaveis de ambiente).
from app.core.config import settings
# A versao do ERP, guardada num lugar so.
from app.core.versao_erp import VERSAO_DO_ERP


# URL base da API da plataforma. O valor vem de settings.API_PLATAFORMA_URL,
# que le a variavel de ambiente API_PLATAFORMA_URL (ou o padrao de producao).
# Assim da para apontar o ERP para outro servidor (ex.: Render) sem editar codigo.
# rstrip("/") tira uma "/" no final, para nao gerar "//" nas rotas.
URL_BASE_PLATAFORMA = settings.API_PLATAFORMA_URL.rstrip("/")

# Nome do cabecalho HTTP que informa a versao do ERP a API.
CABECALHO_VERSAO = "X-ERP-Versao"

# Expressao regular: aceita so 3 numeros separados por ponto (ex.: 2.14.0).
_FORMATO_VERSAO = re.compile(r"^\d+\.\d+\.\d+$")



def validar_formato_versao(versao: str) -> None:
    """Levanta ValueError se a versao nao for MAIOR.MENOR.CORRECAO (ex.: 2.14.0)."""
    # fullmatch exige que o texto INTEIRO bata (sem "v" na frente nem sufixo).
    if not _FORMATO_VERSAO.fullmatch(versao):
        raise ValueError(f"VERSAO_DO_ERP fora do formato MAIOR.MENOR.CORRECAO: {versao!r}")


# Valida ao importar: se alguem escrever "v2.14.0" ou "2.14.0-beta", o ERP nem sobe.
# Assim o erro aparece logo no inicio, e nao numa loja em producao.
validar_formato_versao(VERSAO_DO_ERP)


def cabecalhos_da_api(token: str | None = None) -> dict[str, str]:
    """
    Monta os cabecalhos de TODA chamada a API da plataforma.

    - Sempre inclui X-ERP-Versao (inclusive em conectar, login e heartbeat).
    - Inclui Authorization so quando recebe um token (None = sem token).
    """
    # Comeca o dicionario ja com o cabecalho da versao do ERP.
    cabecalhos = {CABECALHO_VERSAO: VERSAO_DO_ERP}
    # "is not None" (e nao "if token:") para que uma string vazia continue
    # gerando "Bearer " como o codigo antigo fazia.
    if token is not None:
        # Adiciona o token no formato que a API espera.
        cabecalhos["Authorization"] = f"Bearer {token}"
    # Devolve o dicionario pronto para ser passado em headers=.
    return cabecalhos


# Codigo que a API manda junto com o 426. A decisao e sempre por este campo,
# nunca pelo texto da mensagem (o texto pode mudar).
CODIGO_ERP_DESATUALIZADO = "ERP_DESATUALIZADO"

# Frase usada so se a API nao mandar "message" (nao deveria acontecer).
MENSAGEM_PADRAO_ERP_DESATUALIZADO = "Atualize o StartBIG para continuar."


class ErpDesatualizado(Exception):
    """Levantada quando a API responde 426 com codigo ERP_DESATUALIZADO."""

    def __init__(self, mensagem: str):
        # Chama o construtor da classe pai para a excecao funcionar normalmente.
        super().__init__(mensagem)
        # Guarda a mensagem para o handler mostrar ao usuario.
        self.mensagem = mensagem


def checar_426(response: httpx.Response) -> None:
    """
    Confere a resposta da API e levanta ErpDesatualizado se for o aviso de atualizacao.

    Nao faz nada para respostas normais. Um 426 com outro codigo tambem e ignorado,
    porque nao e o aviso de atualizacao do ERP.
    """
    # Se o status nao for 426, a resposta nao e o aviso: sai sem fazer nada.
    if response.status_code != 426:
        return

    # Tenta ler o corpo como JSON. Se nao for JSON, usa um dicionario vazio.
    try:
        corpo = response.json()
    except ValueError:
        corpo = {}

    # Se o corpo nao for um dicionario, ou o codigo nao for o nosso, nao e o aviso.
    if not isinstance(corpo, dict) or corpo.get("codigo") != CODIGO_ERP_DESATUALIZADO:
        return

    # Pega a mensagem que a API mandou; se nao vier, usa a frase padrao.
    mensagem = corpo.get("message") or MENSAGEM_PADRAO_ERP_DESATUALIZADO
    # Levanta a excecao: quem chamou para e o handler mostra a mensagem.
    raise ErpDesatualizado(mensagem)
