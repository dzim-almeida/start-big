# ---------------------------------------------------------------------------
# ARQUIVO: services/licenca/constantes.py
# DESCRICAO: Licenca - URLs da API StartBig e tempos de espera.
# ---------------------------------------------------------------------------

import httpx

# URL base da API (vem da configuracao, para poder trocar por variavel de ambiente).
from app.services.plataforma_api import URL_BASE_PLATAFORMA


API_AUTO_CADASTRO_URL = f"{URL_BASE_PLATAFORMA}/erp/auto-cadastro"


API_CONECTAR_URL = f"{URL_BASE_PLATAFORMA}/licenca/conectar"


API_HEARTBEAT_URL = f"{URL_BASE_PLATAFORMA}/licenca/heartbeat"


API_VALIDAR_URL = f"{URL_BASE_PLATAFORMA}/licenca/validar"


API_DESCONECTAR_URL = f"{URL_BASE_PLATAFORMA}/licenca/desconectar"


API_CHAVE_PUBLICA_URL = f"{URL_BASE_PLATAFORMA}/licenca/chave-publica"


# Login da conta StartBig (e-mail + senha + HWID): ativa ESTE computador.
# Usado no primeiro acesso e na troca de servidor (services/licenca/transferencia.py).
API_ERP_LOGIN_URL = f"{URL_BASE_PLATAFORMA}/erp/auth/login"


TIMEOUT_SECONDS = 30


CONECTAR_TIMEOUT_SECONDS = 3


HEARTBEAT_TIMEOUT = httpx.Timeout(
    connect=10.0,   # DNS + TCP + TLS (operação mais lenta)
    read=5.0,       # Aguardar resposta do servidor
    write=5.0,      # Enviar payload (pequeno)
    pool=5.0,       # Aguardar conexão do pool
)


DESCONECTAR_TIMEOUT = httpx.Timeout(connect=1.0, read=0.5, write=0.5, pool=0.5)


MAX_RETRIES = 3
