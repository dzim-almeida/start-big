# ---------------------------------------------------------------------------
# ARQUIVO: schemas/cliente/estatisticas.py
# DESCRICAO: Contadores do cadastro de clientes (cards do topo da tela).
# ---------------------------------------------------------------------------

from pydantic import BaseModel, Field


class ClienteStats(BaseModel):
    total: int = Field(..., description="Todos os clientes cadastrados (ativos e inativos)")
    ativos: int = Field(..., description="Clientes ativos")
    pf: int = Field(..., description="Clientes Pessoa Física (ativos e inativos)")
    pj: int = Field(..., description="Clientes Pessoa Jurídica (ativos e inativos)")
